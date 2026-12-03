<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a craft-anything/ -->
<!-- app: Craft Anything 0.6.1 (48a9c5a60) -->
# craft-anything-lite recipes (each ran on Craft Anything 0.6.1)

They ran on generated test files; the paths here are examples. `deep` is there because every
one reads inside the user's own files (rule 1 and 3 of SKILL.md).

What is this file? (prints only, saves nothing):
```
craft-anything-lite make "deep
triage ~/Downloads/thing.bin
inspect" -
```

Get my textures and sounds back out of my game's Godot pack (OUT is a folder):
```
deep
list ~/Games/MyGame/MyGame.pck find=png
extract only=.png into=textures
extract ~/Games/MyGame/MyGame.pck only=.wav into=sounds
```
`craft-anything-lite make plan.txt ~/Games/MyGame-assets`, then `craft-anything-lite look
~/Games/MyGame-assets` lists each file with its picture size or sound length.

All files of an asset zip, one folder:
```
deep
extract ~/art/pack.zip
```

Which engine does my installed game use, and what packs does it ship?
```
deep
engine ~/Games/MyGame
triage ~/Games/MyGame/MyGame.x86_64
list
```

A report on my own program (save as .md or .html):
```
deep
question What is in my build and how is it hardened?
overview ~/dev/mygame/build/mygame
imports
sections
strings find=version
function main
find Game Over
```

What changed between two builds:
```
deep
question What changed from 1.2 to 1.3?
diff ~/builds/1.2/mygame ~/builds/1.3/mygame
strings ~/builds/1.3/mygame find=build
finding 1.3 changes score() and the greeting text confidence=derived
```

Two versions of an asset pack, a save file, a level file, a texture:
```
deep
diff ~/art/pack-v1.zip ~/art/pack-v2.zip
diff ~/saves/before.db ~/saves/after.db
diff ~/levels/one-old.json ~/levels/one.json
diff ~/art/old/red.png ~/art/new/red.png
```

A save file's tables and rows:
```
deep
sqlite ~/.local/share/mygame/save.db
sqlite table=players limit=20
```

My website's built files (pages, scripts, the addresses it calls):
```
deep
site ~/sites/mygame/public
list
```

Other kinds through `inspect` (compiled Python, plist, AI weights, network capture):
```
deep
inspect ~/dev/tool/__pycache__/mod.cpython-314.pyc
inspect ~/dev/mac/Info.plist
inspect ~/models/tiny.safetensors
inspect ~/captures/game-traffic.pcap
```

What my own command-line program prints (asks the user first; needs allow-run):
```
allow-run
run ~/dev/mygame/build/mygame args=--fps
```

A raw tool whose output goes inside OUT (a folder):
```
deep
step core_packed_files_unpack path=~/Games/MyGame/MyGame.pck contains=.wav output_directory=sounds-only
```
