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
g++ -std=c++17 -O2 -Iwork/storm/src src/mkassets.cpp work/linux/libstorm.a -o work/mkassets
work/mkassets "$P/raid-visuals-assets.mpq" work/includes work/edits.txt
x86_64-w64-mingw32-windres -I src src/app.rc -O coff -o work/app.o
$CXXWIN -std=c++17 -O2 -s -static -Iwork/storm/src src/rebuild.cpp work/app.o work/win/libStormLib.a -o "$P/Rebuild raid visuals.exe"
sed 's/$/\r/' release-readme.txt > "$P/README.txt"
button() { # name, options, then the lines it shows
  local f="$P/$1.bat" o="$2"; shift 2
  { printf '@echo off\ncd /d "%%~dp0"\n'; for l in "$@"; do echo "echo $l"; done; printf 'echo.\n"Rebuild raid visuals.exe" %s\n' "$o"; } | sed 's/$/\r/' > "$f"; }
button "Rebuild with chicken mounts and raid visuals" "--chickens" "RAID VISUALS + CHICKEN MOUNTS" "Raid visuals: yes. Chicken mounts: yes, the ones in chicken-mounts.txt. Fixes for HD mods: yes."
button "Rebuild with chicken mounts only" "--chickens --no-visuals" "CHICKEN MOUNTS ONLY" "Raid visuals: no. Chicken mounts: yes, the ones in chicken-mounts.txt. Fixes for HD mods: yes."
button "Rebuild with HD fixes only" "--no-visuals" "HD FIXES ONLY" "Raid visuals: no. Chicken mounts: no. Fixes for HD mods: yes."
button "Rebuild with your old patch (undo)" "--undo" "UNDO LAST CHANGE" "This puts your previous patch-O back. Run it again to go back another step."
sed 's/$/\r/' extra/chicken-mounts.txt > "$P/chicken-mounts.txt"
mkdir -p "$P/licenses"; cp LICENSE "$P/licenses/Raid visuals rebuild.txt"; cp work/storm/LICENSE "$P/licenses/StormLib.txt"
if x86_64-w64-mingw32-objdump -p "$P/Rebuild raid visuals.exe" | grep -iE 'DLL Name: *(wininet|winhttp|ws2_32|urlmon)'; then
  echo "The program links internet code, stopping." >&2; exit 1
fi
rm -f dist/*; (cd work && zip -qr ../dist/Raid-visuals-rebuild.zip "Raid visuals rebuild")
(cd dist && sha256sum Raid-visuals-rebuild.zip | tee SHA256.txt)
