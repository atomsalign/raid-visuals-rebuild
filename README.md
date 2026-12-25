# Raid visuals rebuild

Keeps the [Twow Raid Visuals](https://github.com/MarcelineVQ/twow-raid-visuals) mod (`patch-O.mpq`) working with new server content. For the WoW 1.12.1 client on Turtle-based servers.

## The problem

`patch-O.mpq` contains complete copies of nine game tables. The client uses those copies instead of the server's own, so anything the server added later is hidden: new mounts turn invisible, and new spells and toys go missing.

## What this does

The tool reads the current tables from your own game folder, applies the raid visuals on top and writes a new `patch-O.mpq`. You keep the visuals and get the new content back.

## How to use it

1. Update your game client first. The tool can only restore content that is in your game files.
2. Download `Raid-visuals-rebuild.zip` from the [latest release](../../releases/latest) and unzip it into your game folder, next to `WoW.exe` (not inside `Data`).
3. Close the game and run `Rebuild raid visuals.exe`.
4. Run it again after each server update that adds content.

To undo it, copy your old patch from the `Raid visuals backup` folder back to `Data` as `patch-O.mpq`.

## Good to know

- **Windows may warn you**, because the program is unsigned. Releases are built from this source by GitHub Actions, or you can build it yourself.
- **No internet access:** the program contains no networking code. It only works with files on your PC.
- **Virus scans:** each release links to its VirusTotal results.
- **HD patches:** extra HD entries in your current `patch-O` are kept, so run the tool with your usual `patch-O` in place. Other HD patches can hide new content in the same way. The tool reports that but does not fix it.
- **It is lightly tested.** If something goes wrong, open an issue and attach `rebuild-log.txt`.
- **It does not include game tables.** Please share this tool rather than your finished `patch-O.mpq`, which goes out of date and contains tables from your client.

To see what it would do without changing anything, run it from a command prompt with `--check`.

## Building

On Linux or WSL (Ubuntu 24.04):

```bash
sudo apt install git cmake g++ g++-mingw-w64-x86-64 python3-yaml zip
./build.sh
```

This downloads fixed versions of the raid visuals mod and StormLib, and puts the zip in `dist/`. To move to a newer version of the mod, change `MOD` in `build.sh` and the mod version in `src/rebuild.cpp`. The tool's own version number is in `src/rebuild.cpp` and `src/app.rc`.

## Credits

- Raid visuals, models and edits: [MarcelineVQ](https://github.com/MarcelineVQ/twow-raid-visuals) and contributors
- MPQ archives: [StormLib](https://github.com/ladislav-zezula/StormLib) by Ladislav Zezula

The tool's own code is under the MIT licence, which does not cover the raid visuals mod. It was written with AI help. This is an unofficial fan project, not affiliated with Blizzard Entertainment or any server.
