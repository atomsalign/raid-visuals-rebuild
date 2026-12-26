# Raid visuals rebuild

Raid visuals rebuild brings back mounts, creatures, items and spells hidden by your visual mods. It rebuilds `patch-O.mpq`, the [raid visuals mod](https://github.com/MarcelineVQ/twow-raid-visuals) by MarcelineVQ, from your own game files. Your raid visuals and HD mods keep working. Built for the 1.12.1 client, for servers with custom content.

## The problem

Your server adds content to lists in the game files. Visual mods bring their own copies of those lists. Your game reads the copy and ignores the newer list from your server.

- New mounts turn invisible.
- New spells, toys and items go missing.
- Some creatures turn white, because an HD mod points to a skin file you do not have.

## What it does

- Raid visuals: takes the current lists from your server and adds the raid visuals to them.
- Hidden creatures and items: finds what your HD mod lacks and adds it, under the original number.
- White creatures: checks the model and skin files of each creature. When the HD version is broken and the server version is complete, you get the server version.
- Footprints: six new mount and companion models leave a large blank shape in snow. The tool gives them paw or claw prints, until your server fixes them.
- Your mods: working HD creatures and items stay as they are. The tool only replaces `patch-O.mpq` and saves your old one.

## Extra raid visuals

The tool includes the raid visuals mod as it is, and adds visuals the mod lacks. These come from this project.

| Boss | Spell | What you see | Tested in a raid |
|---|---|---|---|
| Grizikil, Karazhan 10 | Rain of Fire | A fire ring around the 20 yard range | Not yet |

Is a ring missing, in the wrong place or the wrong size? [Open an issue](../../issues/new) with a screenshot. Do you miss a ring for another boss? Add the name of the boss and the spell.

## Example

One install with a full HD pack and the raid visuals, version 1.0.2:

| What | Result |
|---|---|
| Creatures added | 20, including two raven mounts |
| Creature models added | 7 |
| Items added | 4 |
| Broken creatures repaired | 12, including three drakes, a gryphon and two ogres |
| HD creatures left as they were | 13,410 |
| HD items left as they were | 45,251 |

You do not use HD mods? The tool still restores what the raid visuals hide.

## How to use it

This is a Windows program, not an addon. Git Addons Manager does not run it.

1. Update your game client. The tool only restores content from your own game files.
2. Download `Raid-visuals-rebuild.zip` from the [latest release](../../releases/latest).
3. Unzip it into your game folder, next to `WoW.exe`, not inside `Data`. Replace the old files if you used an earlier version.
4. Close the game and run `Rebuild raid visuals.exe`.

Do you use WoW Reforged? Use its `patch-C.mpq`, even if it replaces the one from your server. Do this before you run the tool.

Run it again:

- after each server update with new content
- after you add, update or remove an HD mod

To undo it, copy your old patch from the `Raid visuals backup` folder back to `Data` as `patch-O.mpq`.

## Commands

| Command | What it does |
|---|---|
| `"Rebuild raid visuals.exe" --check` | Show what the tool would do, without changing anything |

## Good to know

- `rebuild-log.txt` lists everything the tool added, repaired or skipped. Lines with `!` need your attention.
- Do you use HD mods? Please share your `rebuild-log.txt` in an issue or on Discord. It does not contain the path of your game folder.
- A repaired creature gets its original look, not an HD look.
- HD character mods bring their own list of hair, skin and faces. The tool reports missing options and leaves the list alone, because the HD models do not always have them.
- A mod with a letter after O loads after `patch-O` and wins. `patch-S` with HD sounds overrides 3 raid sounds this way. The tool reports it.
- Keep your usual `patch-O` in place when you run the tool. It keeps the extra HD models and sounds in it.
- Windows sometimes shows a warning, because the program is unsigned. GitHub Actions builds each release from this source. The release notes link to the VirusTotal result for the .exe.
- The program contains no networking code. It only works with files on your PC.
- Share this tool, not your finished `patch-O.mpq`. The finished file goes out of date and contains lists from your client.

## Building

On Linux or WSL (Ubuntu 24.04):

```bash
sudo apt install git cmake g++ g++-mingw-w64-x86-64 python3-yaml zip
./build.sh
```

The script downloads fixed versions of the mod and StormLib, and puts the zip in `dist/`. For a newer version of the mod, change `MOD` in `build.sh` and the mod version in `src/rebuild.cpp`. The version number of the tool is in `src/rebuild.cpp` and `src/app.rc`. Extra raid visuals are in `extra/`, release notes in `release-notes/`.

## Credits

- Raid visuals, models and edits: [MarcelineVQ](https://github.com/MarcelineVQ/twow-raid-visuals) and contributors
- MPQ archives: [StormLib](https://github.com/ladislav-zezula/StormLib) by Ladislav Zezula
- Written with AI help. The tool's own code has an MIT License, see [LICENSE](LICENSE). The license does not cover the raid visuals mod.
- An unofficial fan project, not affiliated with or endorsed by Blizzard Entertainment, Microsoft, WoW Reforged or any server. World of Warcraft is a trademark of Blizzard Entertainment.
