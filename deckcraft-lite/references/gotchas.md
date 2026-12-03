<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a deckcraft/ -->
<!-- app: DeckCraft 0.20.0 (99f845c69) -->
# deckcraft-lite gotchas (met in testing, DeckCraft 0.20.0)

1. **DeckCraft accepts names it doesn't know, silently.** `insert.chart type=bogus` draws a
   clustered column, `table.style style=bogus` is stored as given, `transition.set kind=push
   option=zz` is accepted, and an unknown parameter (`slide.new titel=x`) is ignored. The tool
   checks chart types, table styles, transition and animation options and every `step`
   parameter name before anything runs, so read its message.
2. **Other names do fail, one at a time**: `invalid parameters for \`design.theme\`: no theme
   \`bogus\``, `unknown transition \`bogus\``, `unknown preset \`bogus\``, `unknown icon
   \`rocket\``, `no layout "bogus"`. `deckcraft-cli run` stops at the first and saves nothing;
   the tool reports every one at once.
3. **There is no rocket icon** (70 Lucide icons: `list icons`); `add shape` has 183 presets.
4. **`slide.new body=` on Picture with Caption puts the text in the picture box**, and
   `insert.picture` / `insert.chart` without a box land in the middle, over the title. The tool
   fills each placeholder itself and fits pictures, charts, tables and diagrams into the
   theme's own body box.
5. **Footers and slide numbers only reach slides that exist** (`design.headerFooter`), so the
   tool sets them after the last slide. An `edit` adds slides without them unless the edit plan
   has `footer`/`numbers` lines.
6. **A text box shrinks to its text**, so its text anchor does nothing; the tool places the
   shrunk box itself (quotes, big numbers, meme captions).
7. **A background picture is stretched** to the slide (`design.background picture=`); the tool
   crops it to fill instead (negative `stretch` insets). `add image` / `image` crop with
   `picture.crop` for `fit=cover`.
8. **`format.*` and `animation.add` act on the selection**: `command \`animation.add\` is not
   available right now: nothing selected`, `command \`format.color\` is not available right
   now: select text or a shape`. In `step` lines pass `ids=[$shape]` (or another `$name`).
9. **Slide sizes have their own names**: `design.slideSize preset=16x9` fails with `unknown
   preset \`16x9\``; the tool's `size 16x9|4x3|9x16...` maps them.
10. **An icon's colour is its outline**: `shape.fill` on an icon shows nothing; `add icon ...
    color=` sets the line colour.
11. **No video**: DeckCraft exports .gif (one still frame per slide, no transitions or
    animations), not .mp4/.mov. `.ppt` (old PowerPoint) is not written either.
12. **`file.export all=true` names pictures `stem1.png`, `stem2.png`**; the tool renames them
    `OUT-01.png`, `OUT-02.png` and refuses if any already exists (`--replace` to remake). A
    one-slide deck comes out as plain `stem.png` (no number).
13. **The started app opens with no presentation**: `command \`document.inspect\` is not
    available right now: no presentation open`. `start` creates a new deck (or opens FILE).
14. **With the Flatpak, killing the `flatpak run` PID leaves DeckCraft running** (it is a child of
    bwrap); `quit` kills the whole process group that `start` began (any install), so only that
    app closes.
15. **The control channel has no token** in 0.20.0 (only `--control PORT`, loopback only): there
    is nothing to pass, by env or argv. The tool uses its own port (7965, not the app's 7979)
    and starts the app with `DECKCRAFT_NO_PREFS=1 DECKCRAFT_NO_RECOVERY=1`.
16. **Text that is too long shrinks** (body text autofits), so a crowded slide still "works" but
    reads badly; the tool refuses more than 8 bullets, bullets over 110 characters and titles
    over 70.
17. **`title` under `on N` is a new slide, not a new title** (met in a model trial: the edit
    added a slide). The tool now refuses it right after `on N`: `"title" starts a new title
    slide; to change the title of slide 2 write: on 2 title=...`.
