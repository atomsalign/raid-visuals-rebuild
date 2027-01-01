# Raid visuals rebuild

See where boss spells hit, and how long you have to get out. Raid visuals rebuild puts danger zones on the ground, and brings back the mounts, creatures, items and spells your visual mods hide.

It is a Windows program for the 1.12.1 client, on servers with custom content. It builds a new `patch-O.mpq` from your own game files, based on the [raid visuals mod](https://github.com/MarcelineVQ/twow-raid-visuals) by MarcelineVQ. Your HD mods keep working.

## The problem

Your server adds content to lists in the game files. Visual mods bring their own copies of those lists. Your game reads the copy and ignores the newer list from your server.

- New mounts turn invisible.
- New spells, toys and items go missing.
- Some creatures turn white, because an HD mod points to a skin file you do not have.

## What it does

- Danger zones: adds the raid visuals to the current lists from your server, so nothing new disappears.
- Hidden creatures and items: finds what your HD mod lacks and adds it.
- White creatures: gives you the server version when the HD version is broken.
- Hair, skins and faces: fills the gaps in HD character mods. A missing hairstyle or face borrows another HD one.
- Login screens: repairs the dwarf and goblin backgrounds of Project Reforged, which turn into colored noise on low Texture Detail.
- Footprints: gives six new mounts and companions paw or claw prints, instead of a large blank shape in snow.
- Your mods: working HD creatures and items stay as they are. The tool only replaces `patch-O.mpq` and saves your old one.

## Danger zones

Each zone shows what it is. Fire burns, ice has shards and poison is a pool. You see every zone in the tool first, and turn off the ones you do not want.

### Moving zones

Fifteen of these zones are timers. The outer edge never moves, so you always see where to stand.

![Nine moving zones: three circles with a growing wave of fire, a burning edge that fills up, a sun that grows, a purple rune circle that turns, a clock with twenty blocks, sand that sinks into a hole, and spinning red slashes](images/moving-zones.gif)

![Six moving zones in Naxxramas: yellow locusts in a circle, a green wave with bubbles, a pink wave, a snowflake with arrows to the middle, a white cross between five crystals, and a purple eye that opens](images/naxxramas.gif)

![Two more moving zones: meteors that leave glowing craters, and scarabs that crawl around a green circle](images/fire-and-plague.gif)

![Six zones in Timbermaw Hold: claw marks in a circle, dark mud with green boils that stands still, a cone with a carved band, violet thorns with a red heart, and ground that splits, glows and bursts into fire in three or two directions](images/timbermaw.gif)

| Boss | Spell | Range | What you see |
|---|---|---|---|
| Incindis, MC | Fire Nova | 15 yards | A wave of fire reaches the edge in about 4.5 seconds |
| Baron Geddon, MC | Living Bomb | 18 yards | A spark runs around the edge. The player explodes when the circle is full, after 8 seconds |
| Baron Geddon, MC | Armageddon | 20 yards | The sun fills the circle in 8 seconds |
| Thaurissan, MC | Rune of Power | 8 yards | Runes and squares turn. No timer |
| Gehennas, Blackwing Warlocks, Faerlina and Selenaxx | Rain of Fire | 10 yards | Meteors leave glowing craters. The whole circle hurts. No timer |
| Vaelastrasz, BWL | Burning Adrenaline | 10 yards | One block for each of the 20 seconds. The last 5 flash red |
| Kurinnaxx, AQ20 | Sand Trap | 8 yards | Sand sinks into a dark hole. No timer |
| Anubisaths, AQ20 and AQ40 | Explosion | 20 yards | The wave of fire, in about 6 seconds |
| Anubisaths, AQ20 and AQ40 | Plague | 5 yards | Scarabs crawl around the edge for 40 seconds. They light up every 3 seconds, when it hurts |
| Battleguard Sartura, AQ40 | Whirlwind | 10 yards | Slashes spin around her. No timer |
| Twin Emperors, AQ40 | Exploding bugs | 15 yards | The wave of fire, in about 3 seconds |
| Anub'Rekhan, Naxxramas | Locust Swarm | 30 yards | Locusts fly around him. No timer |
| Grobbulus, Naxxramas | Mutating Injection | 20 yards | A green wave, in 10 seconds |
| Sapphiron, Naxxramas | Ice block | A place to hide | A snowflake under the frozen player, with arrows to the middle. No timer |
| Kel'Thuzad, Naxxramas | Detonate Mana | 10 yards | A pink wave, in 5 seconds |
| Kel'Thuzad, Naxxramas | Frost Blast | Heal this player | Five crystals around a cross. One goes dark with each of the five hits |
| Kel'Thuzad, Naxxramas | Shadow Fissure | 5 yards | An eye opens and cracks reach the edge in 3 seconds. Then it explodes |
| Kodiak, Timbermaw Hold | Fearful Roar | 10 yards | Claw marks run to the edge in 4 seconds |
| Loktanag, Timbermaw Hold | Infected Secretion | 10 yards | Dark mud with roots and green boils, for 30 seconds. No timer. It does not move, because more of them lie in his room |
| Partath, Timbermaw Hold | Leeching Strike | 10 yards in front | A carved band runs forward in 3.5 seconds |
| Trioch, Timbermaw Hold | Flame Spew, two versions | 40 yards drawn, the flames go further | The ground splits, glows hotter for 4 seconds and bursts into fire. Stand in the free part: behind him, or at his sides |
| Peroth'arn, Timbermaw Hold | Flames of Purgation | 8 yards | Thorns grow to the edge in 8 seconds |

### Other zones

![Onyxia: a long strip with a golden edge, dragon scales along the sides and ten arrows in the middle](images/raid-onyxia.jpg)

**The strip of Onyxia is a workaround.** Every other zone belongs to a boss spell, so it shows at the right moment. Deep Breath has no spell for a zone to use, so the strip hangs on Onyxia herself while she flies. It shows which way she faces, not when she breathes, and it swings when she picks a new target. Does it distract you? Turn it off under "See and choose".

![Blackwing Lair and Ruins of Ahn'Qiraj: a cone with arrows, and a circle with lightning and arrows pointing outwards](images/raid-bwl-aq20.jpg)

![Temple of Ahn'Qiraj: three turquoise zones, a poison pool, a circle of ice, and two views of a beam](images/raid-aq40.jpg)

![Shared and other raids: a ring of fire with arrows, and a red cross](images/raid-shared.jpg)

Karazhan and the other bosses of Timbermaw Hold use the same rings of fire, ice and poison, and plain rings for curses and arcane spells. All of them are in the list, with a switch each.

### How to read them

- Hollow arrows in a circle: walk out.
- The same arrows in solid white: it explodes in a moment.
- White arrows to the middle: hide here. Only the ice block of Sapphiron has them.
- White arrows across a line: the other side is safe. Only Trioch has them.
- A white cross: heal this player.
- Arrows with a tail: the direction of the attack. Sweep and Wing Buffet throw you this way, Sand Blast goes this way, and the beam of C'Thun turns this way.
- The large arrows of Onyxia: the way she faces. They do not show the way out.
- Red cross: a Rain of Fire or Blizzard lands on this spot, or this bug of the Twin Emperors explodes.
- No zone does not mean you are safe.

### What to know in a raid

- Naxxramas, Karazhan 40 and Timbermaw Hold: nobody of this project raids there yet, so these zones are not tested on the bosses. Do you? Please share a screenshot or a video.
- Trioch: the zones follow the flames of the game itself. Your server decides who gets hit, so stay away from the lines.
- Kodiak, Partath and Trioch: a zone grows with the boss. Their sizes, and the width of Partath's cone, come from an open server database. Nobody checked them in the fight.
- Corruption of Medivh, Seed of Corruption and Dream Fever: no data gives their range. Our circles of 10 yards are an estimate.
- Sapphiron: stand behind the ice block, seen from him. The zone does not know which side that is. Wait until the last player is frozen, because each ice bolt hits everyone within 10 yards of its target.
- The other zones were tested on a player, not on each boss. Sizes and seconds come from the game files and open-source server code, so your server sometimes differs.
- A timer starts when the zone appears on your screen. Do you walk up from far away halfway through? Then it runs behind.
- Incindis: the circle shows the damage. The slow reaches 20 yards.
- C'Thun: the zone shows the first 60 yards of Dark Glare. The beam reaches further.
- Onyxia: the strip appears 17 seconds after takeoff. Leave it when the emote or your boss addon warns for Deep Breath. On the paths between southeast and northwest, some fire lands up to 7 yards outside it.

#### Known issue: zones on players differ per race

Living Bomb, Burning Adrenaline, Plague, Mutating Injection, Detonate Mana and Flames of Purgation hang on a player, and the model of each race changes their size. The timers stay correct. The explosion of Living Bomb reaches 18 yards.

| Race | Size of the Living Bomb circle |
|---|---|
| Gnomes | About 12 yards. Too small, so keep running after you leave the circle |
| Tauren | 25 to 27 yards, or about 32 for men with an HD model |
| Troll men | About 27 yards |
| Night elf men with an HD model | About 23 yards |
| Other races | About 20 yards |

"Same size on every race" corrects this. The switch is experimental and off at the start.

- It also resizes auras and buffs at the feet, also on enemies in PvP.
- Characters keep their size and their hitbox.
- Nobody tested it in a raid or in PvP yet. Does something look wrong? Turn it off and patch again.

Is a zone missing, in the wrong place or the wrong size? [Open an issue](../../issues/new) with the boss, the spell and a screenshot.

## Chicken mounts

Do you prefer chickens over the newer mounts? Turn on Chicken mounts. Only you see them, on every player who rides such a mount.

- Choose them per group or one at a time, in the window or in `chicken-mounts.txt`.
- On at the start: dragons and serpents, machines, and mounts that glow or burn. Off: animals and mounts that fit the old game.
- Patch again after you change the list, or after you turn the chickens off.
- Did you use a separate chicken patch? Remove it first, because it hides newer content. If it took the place of the `patch-C.mpq` from Project Reforged, put that one back.

## Example

One install with a full HD pack, patched with version 1.4.0:

| What | Result |
|---|---|
| Creatures added | 20 |
| Creature models added | 7 |
| Items added | 4 |
| Broken creatures repaired | 12, including three drakes |
| Missing hairstyles filled in | 89 |
| Skins, faces and underwear added | 313 |

You do not use HD mods? The tool still restores what the raid visuals hide.

## How to use it

1. Update your game client.
2. Do you use Project Reforged? Put its `patch-C.mpq` in `Data`, even if it replaces the one from your server.
3. Download `Raid-visuals-rebuild.zip` from the [latest release](../../releases/latest).
4. Unzip it into your game folder, next to `WoW.exe`, not inside `Data`. Replace the old files if you used an earlier version.
5. Close the game and run `Rebuild raid visuals.exe`.
6. Press the large button.

![The window of the tool: two switches for danger zones and chicken mounts, and a turtle in a circle of fire](images/window.png)

After this, start your game the way you always do, or with "Play".

Patch again:

- after each server update with new content
- after you add, update or remove an HD mod
- after you add, remove or switch off VanillaHelpers

The tool tells you when your game files changed.

### What you choose

![The page with all visuals: a large purple eye in a circle on the left, and a list of bosses with switches on the right](images/all-visuals.png)

| Choice | What it does |
|---|---|
| Danger zones | All raid visuals on or off. "See and choose" has a switch for each one |
| Moving zones | Off: the moving zones stand still |
| Same size on every race | Experimental, see the known issue above |
| Chicken mounts | Turns the mounts you choose into chickens |
| The arrow next to "Play" | Which program starts the game |

The fixes for HD mods are always in the patch, also with both main switches off.

### Updates

- The tool asks GitHub for new visuals when it starts, and again before it patches. One click brings them in, and the program stays the same.
- Without internet, it patches with the visuals you have.
- A new version of the program is a download by hand. The tool tells you when new visuals need one, and the release notes name the other fixes.

### Undo

"Undo last patch" puts your previous `patch-O.mpq` back. The `Raid visuals backup` folder keeps two files at most: your last patch, and the first one from before this tool.

### Test mode

Click the turtle five times and put danger zones on four spells of your own class. Now you see them anywhere. The tooltip of the spell tells you which zone it shows. Patch again before you raid.

The druid spells were tested in the game. The spells of the other classes come from the game files.

## Commands

| Command | What it does |
|---|---|
| `"Rebuild raid visuals.exe" --check` | Show what the tool would do, without changing anything |
| `"Rebuild raid visuals.exe" --chickens` | Turn the mounts in `chicken-mounts.txt` into chickens |
| `"Rebuild raid visuals.exe" --no-visuals` | Leave out the raid visuals |
| `"Rebuild raid visuals.exe" --still` | Zones without movement |
| `"Rebuild raid visuals.exe" --same-size` | The same size on every race (experimental) |
| `"Rebuild raid visuals.exe" --undo` | Put your previous `patch-O` back |

## Good to know

- This is not an addon, so Git Addons Manager does not run it.
- With a client older or newer than 1.12, the tool stops and changes nothing.
- Share the zip, not your `patch-O.mpq`. It only fits your own game files, and other players see checkered cubes.
- Keep your usual `patch-O` in place when you run the tool. It keeps the extra HD models and sounds in it.
- A mod with a letter after O loads later and wins. `patch-S` with HD sounds overrides 3 raid sounds this way.
- With VanillaHelpers you get the zones in double sharpness. Always start the game through a program such as `VanillaFixes.exe` then.
- Do your HD textures look blurry? Set Texture Detail to high in the video options. On low, the game skips the sharpest version of each picture.
- A repaired creature gets its original look, not an HD look.
- Some beards stay missing with an HD mod, and two hairstyles sometimes look the same.
- `rebuild-log.txt` lists everything the tool added, repaired or skipped. Lines with `!` need your attention. Do you use HD mods? Please share it in an issue or on Discord. It does not contain the path of your game folder.
- Two games on your computer? Give each one its own copy of the tool. It patches the game it is in.
- Your choices are in `settings.txt`. Remove the file to start over.
- Windows sometimes shows a warning, because the program is unsigned. GitHub builds each release from this source, and the release notes link to the VirusTotal result.
- The tool contacts GitHub only. It checks each download, never downloads a program, and sends nothing about you or your game files.
- The window is in English and Simplified Chinese. A native reader still has to check the Chinese texts.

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
