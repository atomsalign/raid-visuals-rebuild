# Raid visuals rebuild

Raid visuals rebuild shows you where boss spells hit, with its own designs for nearly every danger zone up to AQ40. Nine of them move, and six of those show you how much time is left. It also brings back mounts, creatures, items and spells hidden by your visual mods.

The tool is for the 1.12.1 client, on servers with custom content. It builds a new `patch-O.mpq` from your own game files, and your HD mods keep working. You see every visual before you use it, and turn off the ones you do not want. The base is the [raid visuals mod](https://github.com/MarcelineVQ/twow-raid-visuals) by MarcelineVQ.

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

The base is version 1.4.18 of the raid visuals mod by MarcelineVQ. Up to AQ40 this version looks different from hers, because nearly every zone there has a new design:

- New zones: ten boss spells her mod has no zone for.
- Moving zones: six explosions fill up or grow until they go off. Three other zones turn.
- New designs: the zones show what the spell is, such as fire, ice or poison. Her mod still decides when and where the others appear.
- Fitted sizes: some HD models make a zone on a boss larger or smaller than the original model does. The tool reads your models and fits those zones.
- From her mod: the rest, such as spell icons, models and most rings in the later raids.

### Moving zones

![Nine moving zones: a burning edge that fills up, a sun that grows, a purple rune circle that turns, a clock with twenty blocks, sand that sinks into a hole, spinning red slashes, and three circles with a growing wave of fire](images/moving-zones.gif)

| Boss | Spell | What you see |
|---|---|---|
| Baron Geddon, MC | Living Bomb | A spark runs around the edge. When the circle is full, after 8 seconds, the player explodes |
| Baron Geddon, MC | Armageddon | The sun grows and beats faster. It fills the circle after 8 seconds |
| Thaurissan, MC | Rune of Power | The runes and squares turn, and waves of light flow outwards |
| Vaelastrasz, BWL | Burning Adrenaline | One block for each of the 20 seconds. The circle flashes red in the last 5 |
| Kurinnaxx, AQ20 | Sand Trap | Sand turns and sinks into a dark hole |
| Battleguard Sartura, AQ40 | Whirlwind | The slashes spin around her |
| Anubisaths, AQ20 and AQ40 | Explosion | A wave of fire grows. It reaches the edge after about 6 seconds, and then he explodes |
| Twin Emperors, AQ40 | Exploding bugs | The same wave, in about 3 seconds |
| Incindis, MC | Fire Nova | The same wave, in about 4.5 seconds |

The outer edge of these zones stays in place, so you always see where it is safe.

### Designs per raid

![Blackwing Lair and Ruins of Ahn'Qiraj: a cone with arrows, and a circle with lightning and arrows pointing outwards](images/raid-bwl-aq20.jpg)

![Temple of Ahn'Qiraj: three turquoise zones, a poison pool, a circle of ice, and two views of a beam](images/raid-aq40.jpg)

![Onyxia: a long strip with a golden edge, dragon scales along the sides and ten arrows in the middle](images/raid-onyxia.jpg)

![Shared and other raids: a ring of fire with arrows, and a red cross](images/raid-shared.jpg)

### New zones

| Boss | Spell | Range | When it shows |
|---|---|---|---|
| Baron Geddon | Armageddon | 20 yards | The 8 seconds before he explodes |
| Vaelastrasz | Burning Adrenaline | 10 yards | Around each player who has it |
| Firemaw, Ebonroc, Flamegor | Wing Buffet | 20 yards in front | While they cast |
| Kurinnaxx | Sand Trap | 8 yards | Until the trap goes off |
| Battleguard Sartura | Whirlwind | 10 yards | As long as she spins |
| Ouro | Sweep | 30 yards | While he casts |
| Ouro | Sand Blast | 40 yards in front | While he casts |
| Eye of C'Thun | Dark Glare | The first 60 yards of the beam | 3 seconds before, and while it turns |
| Onyxia | Deep Breath | 38 yards to each side of her path | While she flies, from 17 seconds after takeoff |
| Grizikil, Karazhan 10 | Rain of Fire | 20 yards | As long as it burns |

### What to know in a raid

- Short arrows without a tail mean: walk out. You see them on the ring of fire, Burning Adrenaline, Blizzard, the poison, Lightning Cloud, the Sand Trap and the three explosions with a wave. Solid white arrows mean: it goes off in a moment.
- Arrows with a tail show where something moves: you after a knockback, a Sand Blast, or the beam of C'Thun.
- Ouro is turquoise, because the color of sand was hard to see on the floor of his room.
- The red cross flashes when a Rain of Fire or Blizzard lands. Walk out.
- The arrows of every round zone with short arrows start at the same distance from the middle.
- Onyxia: the scales show you are close to the edge, and the arrows show which way she faces. They do not show when she breathes. The strip hangs on Onyxia herself, because the game has no spell for it to use. It swings when she picks a new target. Leave the strip when the emote or your boss addon warns for Deep Breath. On the paths between southeast and northwest, some fire lands up to 7 yards outside it.
- The strip of Onyxia lies over everything, also over players, because the floor of her cave goes up and down. So it is see-through. Bu tested it in her cave, and it works there. Does it distract you? Turn it off under "See and choose".
- The zones were tested on a player, not on each boss. This includes the moving ones. The sizes come from the game files and open-source server code, so your server sometimes differs.
- Incindis has a smaller circle for Fire Nova than in the mod. It shows the 15 yards of the damage. The slow reaches 20 yards.
- Kurinnaxx: the zone replaces the moving sand of the trap. It is not a timer.
- A timer starts when the zone appears on your screen. Do you walk up from far away halfway through? Then it runs behind.
- The seconds of the Anubisaths, the exploding bugs and Fire Nova come from the game files. Your server sometimes uses other times.
- Dark Glare: the arrows point the way the beam moves over the floor. The beam reaches further than the zone.
- Do you use VanillaHelpers? Then you get the pictures in double sharpness, also for the moving zones.
- No zone does not mean you are safe.

#### Known issue: zones on players differ per race

Living Bomb and Burning Adrenaline hang on a player, and the model of each race changes their size. The timers stay correct.

| Race | Living Bomb, real range 20 yards |
|---|---|
| Gnomes | About 12 yards. Too small, so keep running after you leave the circle |
| Tauren | 25 to 27 yards, or about 32 for men with an HD model |
| Troll men | About 27 yards |
| Night elf men with an HD model | About 23 yards |
| Other races | About 20 yards |

The tool has an experimental switch for this: "Same size on every race". It is off at the start.

- It corrects one number in your own model of each race: the size of the point at the feet.
- It resizes everything the game shows there, so also auras and buffs, and also on enemies in PvP.
- Characters keep their size and their hitbox. Only the point at the feet is different in the model files.
- Nobody tested it in a raid or in PvP yet. Does something look wrong? Turn it off and patch again.

Is a zone missing, in the wrong place or the wrong size? [Open an issue](../../issues/new) with a screenshot. Do you miss one for another boss? Add the name of the boss and the spell.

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
5. Press the large button. The tool patches your game and shows you the result.

![The window of the tool: two switches for danger zones and chicken mounts, and a turtle in a circle of fire](images/window.png)

After this, start your game the way you always do. There is also a "Play" button. Open the tool after a game update: it tells you if you need to patch again. The .bat files of earlier versions are no longer needed, so remove them.

### What you choose

![The page with all visuals: a large ring of fire with a red cross on the left, and a list of bosses with switches on the right](images/all-visuals.png)

| Choice | What it does |
|---|---|
| Danger zones | All raid visuals on or off. "See and choose" shows each one, with its own switch |
| Moving zones | Off: the nine moving zones stand still |
| Same size on every race | Experimental, see the known issue above |
| Chicken mounts | Turns the mounts you choose into chickens, see below |
| The arrow next to "Play" | Which program starts the game: `VanillaFixes.exe`, `WoW_tweaked.exe`, `WoW.exe` or your own choice |

The fixes for HD mods are always in the patch. Do you turn both switches off? Then "Take them out" makes a patch with only those fixes.

### Updates

- The tool asks GitHub for new visuals when it starts, and again before it patches.
- New visuals come in with one click. They bring their own names, texts and switches along, so the program stays the same.
- Without internet, it patches with the visuals you have.
- A new version of the program itself is a download by hand. The tool tells you when there is one.

### Undo

"Undo last patch" puts your previous `patch-O.mpq` back. The `Raid visuals backup` folder keeps two files at most: your last patch, and the first one from before this tool.

### Test mode

Click the turtle five times. You put danger zones on four spells of your own class, so you see them anywhere. In the game, point at a spell to read which zone it shows. Patch again before you raid.

Do you use Project Reforged? Use its `patch-C.mpq`, even if it replaces the one from your server. Do this before you run the tool.

Patch again:

- after each server update with new content
- after you add, update or remove an HD mod
- after you add, remove or switch off VanillaHelpers

## Commands

| Command | What it does |
|---|---|
| `"Rebuild raid visuals.exe" --check` | Show what the tool would do, without changing anything |
| `"Rebuild raid visuals.exe" --chickens` | Turn the mounts in `chicken-mounts.txt` into chickens |
| `"Rebuild raid visuals.exe" --no-visuals` | Leave out the raid visuals |
| `"Rebuild raid visuals.exe" --still` | Zones without movement |
| `"Rebuild raid visuals.exe" --same-size` | The same size on every race (experimental) |
| `"Rebuild raid visuals.exe" --undo` | Put your previous `patch-O` back |

## Chicken mounts

Some newer mounts look out of place to some players. Do you prefer chickens? Turn on Chicken mounts. This changes how these mounts look on your screen, for every player who rides one.

- You choose the mounts with switches, for a whole group or one at a time. The list is also in `chicken-mounts.txt`, for Notepad.
- On at the start: dragons and serpents, machines, and mounts that glow or burn. Off: animals and mounts that fit the old game.
- Patch again after you change the list.
- To get the mounts back, turn off Chicken mounts and patch again.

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
- With VanillaHelpers, always start the game through a program such as `VanillaFixes.exe`. The normal game only supports pictures up to 512 pixels, and the sharper ones have 1024.
- Keep your usual `patch-O` in place when you run the tool. It keeps the extra HD models and sounds in it.
- Windows sometimes shows a warning, because the program is unsigned. GitHub Actions builds each release from this source. The release notes link to the VirusTotal result for the .exe.
- The tool contacts GitHub only, to look for new visuals and test files. It checks the SHA-256 of each download and never downloads a program. It sends nothing about you or your game files.
- Your choices are in `settings.txt`, next to the program. Remove the file to start over.
- The window is in English and Simplified Chinese. A native reader still has to check the Chinese texts.
- In test mode, the druid spells were tested in the game. The spells of the other classes come from the game files.
- Share this tool, not your finished `patch-O.mpq`. The finished file goes out of date and contains lists from your client.

## Building

On Linux or WSL (Ubuntu 24.04):

```bash
sudo apt install git cmake g++ g++-mingw-w64-x86-64 python3-pip zip
pip install --break-system-packages -r extra/tools/requirements.txt
./build.sh
```

The script downloads fixed versions of the mod and StormLib, draws the pictures of the danger zones with `extra/tools/`, and puts the zip in `dist/`. For a newer version of the mod, change `MOD` in `build.sh` and the mod version in `src/rebuild.cpp`. The version number of the tool is in `src/engine.h` and `src/app.rc`. The list of visuals is in `src/visuals.txt`, the drawings of the window come from `extra/window/`, and `extra/make_test_file.sh` makes a test file. Extra raid visuals are in `extra/`, release notes in `release-notes/`.

## Credits

- Raid visuals, models and edits: [MarcelineVQ](https://github.com/MarcelineVQ/twow-raid-visuals) and contributors
- Chicken mounts: the idea and the first five mounts are from Digits
- Arrows: the idea is from Valsha, who also gave feedback on the designs
- Testing: Bu recorded the Onyxia fight twice, which showed the wrong size and later the right one
- MPQ archives: [StormLib](https://github.com/ladislav-zezula/StormLib) by Ladislav Zezula
- Fonts of the window: Marcellus by Astigmatic, and Alegreya Sans by Huerta Tipografica with other numbers, both with the SIL Open Font License
- Written with AI help. The tool's own code has an MIT License, see [LICENSE](LICENSE). The license does not cover the raid visuals mod.
- An unofficial fan project, not affiliated with or endorsed by Blizzard Entertainment, Microsoft, Project Reforged or any server. World of Warcraft is a trademark of Blizzard Entertainment.
