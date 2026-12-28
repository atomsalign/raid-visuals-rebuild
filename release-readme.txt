RAID VISUALS REBUILD - WoW 1.12.1, for servers with custom content

1. Unzip this folder into your 1.12.1 game folder (next to WoW.exe, not inside Data).
2. Close the game.
3. Run "Rebuild raid visuals.exe". It replaces Data\patch-O.mpq.

Run it again after every server update that adds content, and after you add,
update or remove an HD mod.

Your old patch-O is saved in the "Raid visuals backup" folder. To undo, run
"Rebuild with your old patch (undo).bat".

YOUR CHOICES. Run one of them. The last one you run counts.

                                                 Raid      Chicken   HD
                                                 visuals   mounts    fixes
Rebuild raid visuals.exe                         yes       no        yes
Rebuild with chicken mounts and raid visuals.bat yes       yes       yes
Rebuild with chicken mounts only.bat             no        yes       yes
Rebuild with HD fixes only.bat                   no        no        yes

Rebuild with your old patch (undo).bat    puts your previous patch-O back

Choose the mounts in chicken-mounts.txt.

Do not share your patch-O.mpq, it only fits your own game files. Share the zip.

Lines starting with "!" are warnings. Everything it finds is written to
rebuild-log.txt, including the names of restored spells.

To look without changing anything, run it from a command prompt with --check.

Raid visuals 1.4.18 by MarcelineVQ: https://github.com/MarcelineVQ/twow-raid-visuals
Archive handling by StormLib (Ladislav Zezula).
