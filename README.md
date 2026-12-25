# Raid visuals rebuild

Raid visuals rebuild keeps the [raid visuals mod](https://github.com/MarcelineVQ/twow-raid-visuals) by MarcelineVQ (`patch-O.mpq`) working after your server adds new content. Built for the 1.12.1 client, for servers with custom content.

## What it does

- The problem: `patch-O.mpq` contains full copies of nine game tables. The client reads those copies instead of the server's own. New mounts turn invisible. New spells and toys go missing.
- The fix: the tool reads the current tables from your game folder, adds the raid visuals and writes a new `patch-O.mpq`. You keep the visuals and get the new content back.

## How to use it

This is a Windows program, not an addon. Git Addons Manager does not run it.

1. Update your game client. The tool only restores content from your own game files.
2. Download `Raid-visuals-rebuild.zip` from the [latest release](../../releases/latest).
3. Unzip it into your game folder, next to `WoW.exe`, not inside `Data`.
4. Close the game and run `Rebuild raid visuals.exe`.
5. Run it again after each server update with new content.

To undo it, copy your old patch from the `Raid visuals backup` folder back to `Data` as `patch-O.mpq`.

## Commands

| Command | What it does |
|---|---|
| `"Rebuild raid visuals.exe" --check` | Show what the tool would do, without changing anything |

## Good to know

- Windows sometimes shows a warning, because the program is unsigned. GitHub Actions builds each release from this source. Each release links to its VirusTotal results.
- The program contains no networking code. It only works with files on your PC.
- The tool is lightly tested. Did something go wrong? Open an issue and attach `rebuild-log.txt`.
- Extra HD entries in your current `patch-O` stay. Keep your usual `patch-O` in place when you run the tool.
- Other HD patches sometimes hide new content the same way. The tool reports it and does not fix it.
- Share this tool, not your finished `patch-O.mpq`. The finished file goes out of date and contains tables from your client.

## Building

On Linux or WSL (Ubuntu 24.04):

```bash
sudo apt install git cmake g++ g++-mingw-w64-x86-64 python3-yaml zip
./build.sh
```

The script downloads fixed versions of the mod and StormLib, and puts the zip in `dist/`. For a newer version of the mod, change `MOD` in `build.sh` and the mod version in `src/rebuild.cpp`. The version number of the tool is in `src/rebuild.cpp` and `src/app.rc`.

## Credits

- Raid visuals, models and edits: [MarcelineVQ](https://github.com/MarcelineVQ/twow-raid-visuals) and contributors
- MPQ archives: [StormLib](https://github.com/ladislav-zezula/StormLib) by Ladislav Zezula
- Written with AI help. The tool's own code has an MIT License, see [LICENSE](LICENSE). The license does not cover the raid visuals mod.
- An unofficial fan project, not affiliated with Blizzard Entertainment or any server.
