<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a craft-anything/ -->
<!-- app: Craft Anything 0.6.1 (c57d3bb70) -->
# craft-anything-lite plan words

A plan is lines, run top to bottom in one Craft Anything process; `#` starts a comment.
Settings are `key=value` at the end of a line. FILE left out = the last file named on a line
above. `craft-anything-lite check PLAN` reports every mistake without running.

| Line | Does | Craft Anything tool |
|---|---|---|
| `deep` | own line: Deep mode for this run (reads inside files). Needed by every file word below except `run`, `question`, `finding`. Only for files the user owns or may inspect | `--deep` |
| `allow-run` | own line: lets `run` (and run-type steps) start a program. Only the user's own program, after asking | `--allow-run` |
| `triage FILE` | what it is: format, processor, OS, compiler/engine hints, libraries, size, sha256; for pictures, sounds and models the tool adds size, length, metadata (Craft Anything calls them "not recognised") | core_target_triage |
| `inspect FILE` | the reader for its kind: program overview, SQLite, Godot pack, zip, folder, .wasm, .pyc, AI weights (gguf/safetensors), pcap, plist, text, .apk, .jar; else triage plus the tool's own facts | by kind |
| `list FILE\|FOLDER [find=TEXT] [limit=N]` | what is inside: zip/apk/jar/asar/folder, Godot .pck, programs with files packed in (PyInstaller, .NET, Bun), Unity files and bundles, Unreal .pak/.utoc | core_archive_show, core_packed_files_list, game_* |
| `extract FILE [only=TEXT] [into=SUBFOLDER]` | takes the files out into OUT (a folder), keeping the archive's folders (`into=textures` with an archive whose files are all in textures/ gives OUT/textures/red.png, not textures/textures). `only` keeps names containing TEXT. One extract line writes into OUT itself, several into OUT/<archive name> unless `into=`. `into=` is a folder name inside OUT (textures, zip/textures), never a path such as /x, ../x or ~/x. An Unreal .pak needs `only=PATH` | core_archive_extract, core_packed_files_unpack, game_pak_extract |
| `engine FOLDER` | which engine/runtime an installed game or app uses (Godot, Unity, Unreal, Electron, Python...), and its packs (a file means its folder) | app_folder_explain, game_archives_list |
| `overview PROGRAM` | format, compiler, libraries, counts, hardening (NX, PIE, RELRO, canary, stripped) | core_overview_show |
| `sections PROGRAM` | sections with rights and entropy (7.5+ = packed or compressed?) | native_sections_list |
| `imports PROGRAM [find=]` / `exports PROGRAM [find=]` | functions it takes from libraries / offers | native_library_calls_list, native_offered_symbols_list |
| `strings FILE [find=TEXT] [limit=N] [min=LEN]` | readable text; in programs with the functions that use it; other files: the tool's own scan (find= uses Craft Anything's byte search) | native_strings_*, native_bytes_find |
| `functions PROGRAM [find=] [limit=]` | functions found (names, addresses, sizes) | native_functions_list/search |
| `function NAME` | pseudo-C and assembly of one function (name or 0x address) of the last program named | native_function_study |
| `find TEXT` | in a program: the strings, function names and imports matching TEXT and the code using them; other files: where the bytes are | core_feature_find, native_bytes_find |
| `sqlite FILE [table=NAME] [limit=N]` | tables, columns, row counts and the first rows of each (limit, 5 by default); `table=` only that table (100 rows by default) | db_sqlite_show |
| `text FILE [from=LINE] [lines=N]` | a text file's lines (200 by default) | core_text_read |
| `site FOLDER` | a website's built files (or a zip): pages, modules, exports, the addresses it fetches | js_app_map |
| `diff OLD NEW` | archives/folders: files added/removed/changed; programs: functions paired and changed; SQLite: tables, columns, row counts; Godot packs: files; text: a unified diff; PNG: the share of pixels that differ and where (the tool); else identical or not | core_archives_compare, app_builds_line_up, ... |
| `run PROGRAM [args=...] [seconds=10]` | runs it in a terminal: what it prints, exit code (needs allow-run) | runtime_walkthrough_record |
| `question TEXT` | the report's question (brief) | core_brief_write |
| `finding TEXT [confidence=observed\|derived\|inferred]` | your conclusion, citing the evidence of the lines since the previous finding. With finding lines, they are the report's findings; without, each line's summary is one | core_finding_record |
| `step TOOL key=value` / `step TOOL {json}` | any tool (`commands WORD`, `params TOOL`); dashes or underscores. Names, param names, choices and types are checked; relative paths are made absolute. An output param (`output`, `output_directory`, `folder`, or one the tool says it writes at, such as `ui_tree`) is a name inside OUT (default `line-N`), so OUT must be a folder; a file any other param names is an input, never OUT. `core_archive_extract` is left out: use `extract` | the tool |

Words a model reaches for are accepted too: info/what (triage), contents/ls (list),
unpack/unzip (extract), libraries (imports), summary/hardening (overview),
decompile/pseudocode (function), search/grep (find), db/database (sqlite), read/cat (text),
compare (diff), brief (question), note (finding).

Not allowed in a plan (refused with the reason): rebuild_*, setup_*, ai_model*, assets_*,
build_*, project_*, engines_install, settings_set, plugins_*, core_report_*/core_evidence_export
(OUT decides), and tools that need a browser, a device or an outside engine (web_* live pages,
adb_*, frida_*, gdb, rizin). `commands` marks them with x.

Untested here (no test files): Unity and Unreal listing/extraction, .apk/.jar readers.
