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
- Bald characters: an HD mod turns characters bald if it lacks their hairstyle or hair color. The tool adds the missing hair colors. A missing hairstyle borrows another HD style of the same race and gender, because the HD model has no shape for it.
- Missing skins and faces: an HD mod sometimes has the pictures of a skin or face, but forgets it in its list. The tool adds those to the list. A face without an HD picture borrows another HD face.
- Your mods: working HD creatures and items stay as they are. The tool only replaces `patch-O.mpq` and saves your old one.

## Extra raid visuals

The tool includes the raid visuals mod as it is, and adds visuals the mod lacks. These come from this project.

| Boss | Spell | What you see | Tested in a raid |
|---|---|---|---|
| Grizikil, Karazhan 10 | Rain of Fire | A fire ring around the 20 yard range | Yes |
| Onyxia | Deep Breath | A strip with arrows on the floor, in the direction she faces, while she flies | Not yet |
| Firemaw, Ebonroc, Flamegor | Wing Buffet | A purple cone of 20 yards, with arrows for the knockback | Not yet |
| Battleguard Sartura | Whirlwind | A red circle of 10 yards with spinning blades, as long as she spins | Not yet |
| Ouro | Sweep | A purple circle of 30 yards, with arrows for the knockback | Not yet |
| Ouro | Sand Blast | A yellow quarter circle of 40 yards in front of him | Not yet |
| Eye of C'Thun | Dark Glare | An orange wedge where the beam starts, 3 seconds before. Then arrows on the side it turns to | Not yet |

| Onyxia: Deep Breath |
|---|
| ![A strip with an orange outline and arrows](images/onyxia-breath-strip.jpg) |

| Firemaw, Ebonroc and Flamegor: Wing Buffet |
|---|
| ![A purple cone with arrows away from the caster](images/drakes-wing-buffet.jpg) |

| Battleguard Sartura: Whirlwind | Ouro: Sweep | Eye of C'Thun: Dark Glare |
|---|---|---|
| ![A red circle with eight curved blades](images/sartura-whirlwind.jpg) | ![A purple circle with arrows in all directions](images/ouro-sweep.jpg) | ![An orange wedge with a bright line and arrows on the left side](images/cthun-dark-glare.jpg) |

The pictures show tests on a player. Nobody tested the new zones on a boss yet, and the sizes come from the game files and open-source server code. No zone does not mean you are safe.

- Colors: red and orange hurt, purple throws you back, yellow stuns.
- Onyxia is experimental. The strip starts 17 seconds after takeoff and follows her during phase 2. Leave it when the emote or your boss addon warns for Deep Breath. On the paths between southeast and northwest, some fire lands up to 7 yards outside it.
- Dark Glare is experimental. The arrows point the way the beam moves over the floor. The beam reaches further than the wedge.
- Do you use VanillaHelpers? Then you get sharper pictures.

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

The folder has a file for each choice. Run one of them:

| File | Raid visuals | Chicken mounts | Fixes for HD mods |
|---|---|---|---|
| `Rebuild raid visuals.exe` | Yes | No | Yes |
| `Rebuild with chicken mounts and raid visuals.bat` | Yes | Yes | Yes |
| `Rebuild with chicken mounts only.bat` | No | Yes | Yes |
| `Rebuild with HD fixes only.bat` | No | No | Yes |

The last one you run counts, because each of them makes a new `patch-O.mpq`. You have no HD mods? Then there is nothing to fix, and the tool skips that part. `Rebuild with your old patch (undo).bat` puts your previous `patch-O.mpq` back.

Do you use Project Reforged? Use its `patch-C.mpq`, even if it replaces the one from your server. Do this before you run the tool.

Run it again:

- after each server update with new content
- after you add, update or remove an HD mod
- after you add, remove or switch off VanillaHelpers

To undo it, run `Rebuild with your old patch (undo).bat`. Run it again to go back another step. Your old patches are in the `Raid visuals backup` folder.

## Commands

| Command | What it does |
|---|---|
| `"Rebuild raid visuals.exe" --check` | Show what the tool would do, without changing anything |
| `"Rebuild raid visuals.exe" --chickens` | Turn the mounts in `chicken-mounts.txt` into chickens |
| `"Rebuild raid visuals.exe" --no-visuals` | Leave out the raid visuals |
| `"Rebuild raid visuals.exe" --undo` | Put your previous `patch-O` back |

## Chicken mounts

Some newer mounts look out of place to some players. Do you prefer chickens? Run one of the two chicken .bat files. They change how these mounts look on your screen, for every player who rides one.

- You choose the mounts. Open `chicken-mounts.txt` in Notepad. The mounts are in groups, and you turn a group on or off with one word.
- On at the start: dragons and serpents, machines, and mounts that glow or burn. Off: animals and mounts that fit the old game.
- Run the .bat again after you change the list.
- To get the mounts back, run `Rebuild raid visuals.exe` or `Rebuild with HD fixes only.bat`. They never add chickens.

Did you use a separate chicken patch? Remove it first. It replaces the whole creature list and hides newer content. If it took the place of the `patch-C.mpq` from Project Reforged, put that one back.

## Good to know

- The tool checks the version of your `WoW.exe` first. With a client older or newer than 1.12, it stops and changes nothing.
- Do not share your `patch-O.mpq`. It only fits your own game files. Without your HD mods, other players see checkered cubes. Share the zip.
- `rebuild-log.txt` lists everything the tool added, repaired or skipped. Lines with `!` need your attention.
- Do you use HD mods? Please share your `rebuild-log.txt` in an issue or on Discord. It does not contain the path of your game folder.
- A repaired creature gets its original look, not an HD look.
- HD character mods bring their own list of hair, skin and faces. The tool adds missing hair, and adds skins and faces if the mod has the pictures. It only reports the rest, such as some beards, because the HD models do not always have them.
- Two hairstyles sometimes look the same with an HD mod. One of them borrows the shape of the other.
- A mod with a letter after O loads after `patch-O` and wins. `patch-S` with HD sounds overrides 3 raid sounds this way. The tool reports it.
- With VanillaHelpers, always start the game through your launcher, such as `VanillaFixes.exe`. The normal game only supports pictures up to 512 pixels, and the sharper ones have 1024.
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
- Chicken mounts: the idea and the first five mounts are from Digits
- MPQ archives: [StormLib](https://github.com/ladislav-zezula/StormLib) by Ladislav Zezula
- Written with AI help. The tool's own code has an MIT License, see [LICENSE](LICENSE). The license does not cover the raid visuals mod.
- An unofficial fan project, not affiliated with or endorsed by Blizzard Entertainment, Microsoft, Project Reforged or any server. World of Warcraft is a trademark of Blizzard Entertainment.
