#!/bin/bash
# Builds dist/Raid-visuals-rebuild.zip on Linux (or WSL).
# Needs: git cmake g++ g++-mingw-w64-x86-64 zip, python3 and the packages in extra/tools/requirements.txt
set -euo pipefail
cd "$(dirname "$0")"
MOD=862af96                                          # raid visuals 1.4.18 by MarcelineVQ
STORM=d60b7e6d3501474f4d92c7b9c752a37e78385f67       # StormLib
mkdir -p work dist
[ -d work/mod ]   || git clone -q https://github.com/MarcelineVQ/twow-raid-visuals work/mod
[ -d work/storm ] || git clone -q https://github.com/ladislav-zezula/StormLib work/storm
git -C work/mod checkout -q "$MOD"
git -C work/storm checkout -q -f "$STORM"
# StormLib can read archives over HTTP. This tool never needs that, so switch to
# the library's own "not supported" branch and leave the internet code out.
sed -i '/^static bool BaseHttp_Open/,/^static void BaseHttp_Init/s/#ifdef STORMLIB_WINDOWS/#ifdef STORMLIB_HTTP/' work/storm/src/FileStream.cpp
CXXWIN=x86_64-w64-mingw32-g++-posix
F="-DCMAKE_BUILD_TYPE=Release -DSTORM_USE_BUNDLED_LIBRARIES=ON"
cmake -S work/storm -B work/linux $F >/dev/null
cmake --build work/linux -j"$(nproc)" >/dev/null
cmake -S work/storm -B work/win $F -DCMAKE_SYSTEM_NAME=Windows \
  -DCMAKE_C_COMPILER=x86_64-w64-mingw32-gcc-posix -DCMAKE_CXX_COMPILER=$CXXWIN >/dev/null
cmake --build work/win -j"$(nproc)" >/dev/null
P="work/Raid visuals rebuild"; rm -rf "$P"; mkdir -p "$P"
python3 src/compile_edits.py work/mod work/edits.txt extra/patches
# Draws the pictures and models of the zones. It takes about four minutes, so only when a drawing tool changed.
KEY=$(cat extra/tools/* | sha256sum); PIC=work/pictures
if [ "$(cat work/pictures.key 2>/dev/null)" != "$KEY" ]; then
  rm -rf "$PIC" work/pictures.key; mkdir -p "$PIC/Spells" "$PIC/Spells1024"
  export PYTHONDONTWRITEBYTECODE=1
  python3 extra/tools/make_rings.py "$PIC/Spells" work/mod/includes/Spells
  python3 extra/tools/make_zones.py "$PIC/Spells"
  python3 extra/tools/make_breath.py "$PIC/Spells"
  python3 extra/tools/make_moving.py "$PIC/Spells"
  echo "$KEY" > work/pictures.key
fi
rm -rf work/includes; cp -r work/mod/includes work/includes; cp -r "$PIC/." work/includes/
# The small pictures are inside the sharp ones, so the program takes them from there
for f in work/includes/Spells1024/*.blp; do rm -f "work/includes/Spells/$(basename "$f")"; done
g++ -std=c++17 -O2 -Iwork/storm/src src/mkassets.cpp work/linux/libstorm.a -o work/mkassets
sed -n 's/.*VERSION="\(.*\)".*/\1/p' src/engine.h > work/includes/version.txt
cp src/visuals.txt work/includes/visuals.txt
work/mkassets "$P/raid-visuals-assets.mpq" work/includes work/edits.txt
x86_64-w64-mingw32-windres -I src src/app.rc -O coff -o work/app.o
$CXXWIN -std=c++17 -O2 -s -static -mwindows -Iwork/storm/src src/rebuild.cpp src/window.cpp src/update.cpp work/app.o work/win/libStormLib.a -lgdiplus -ldwmapi -lole32 -luuid -lshell32 -lwinhttp -lbcrypt -o "$P/Rebuild raid visuals.exe"
sed 's/$/\r/' release-readme.txt > "$P/README.txt"
sed 's/$/\r/' extra/chicken-mounts.txt > "$P/chicken-mounts.txt"
mkdir -p "$P/licenses"; cp LICENSE "$P/licenses/Raid visuals rebuild.txt"; cp work/storm/LICENSE "$P/licenses/StormLib.txt"
cp src/window/fonts/Marcellus-OFL.txt "$P/licenses/Marcellus font.txt"; cp src/window/fonts/AlegreyaSans-OFL.txt "$P/licenses/Alegreya Sans font.txt"
if x86_64-w64-mingw32-objdump -p "$P/Rebuild raid visuals.exe" | grep -iE 'DLL Name: *(wininet|ws2_32|urlmon)'; then
  echo "The program links more internet code than src/update.cpp needs, stopping." >&2; exit 1
fi
rm -f dist/*; (cd work && zip -qr ../dist/Raid-visuals-rebuild.zip "Raid visuals rebuild")
# The program gets this file by itself. The number belongs to FILE_NAME in src/update.cpp
cp "$P/raid-visuals-assets.mpq" dist/raid-visuals-assets-1.mpq
(cd dist && sha256sum Raid-visuals-rebuild.zip raid-visuals-assets-1.mpq | tee SHA256.txt)
