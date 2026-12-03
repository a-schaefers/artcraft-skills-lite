<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a figcraft/ -->
<!-- app: FigCraft 0.19.0 (929ccc1e7) -->
# figcraft-lite plan: every word

Tested with FigCraft 0.19.0. One thing per line; indent (2 spaces, tabs count as 4) the lines
that go inside a box. `#` starts a comment line. Settings are `key=value` at the end of the
line; the last one may hold spaces (`label=Your email`). Colours: `#rgb`, `#rrggbb`,
`#rrggbbaa` (see-through), `white`, `black`, `none`, or a name from a `color` line.

Order the tool uses, whatever order you write: `template`, `font`, `color`, `textstyle`, then
components (in a "Components" frame below the screens), then screens left to right (100 px
apart) and the other lines, then the `go=` links.

## Screens and boxes (they hold indented lines)

| Word | What it makes | Defaults |
|---|---|---|
| `screen NAME size=` | a top-level frame (exported as one picture/page) | column, padding 24, gap 16, fill #ffffff, clips |
| `row` | children left to right | gap 12, align center, hugs; with justify=between/center/end it takes the parent's width |
| `column` | children top to bottom | gap 12; takes the parent's width inside a column |
| `grid cols=N [rows=N]` | a grid, filled row by row | gap 12, cols 2 |
| `card` | a white rounded box with a shadow, a column | padding 16, gap 8, radius 16, shadow md; takes the width it is given |
| `frame [WxH]` | a box without auto layout: children use `at=X,Y` or `pin=` | needs a size |
| `component NAME` | a main component (top level only) | row, gap 8, hugs |
| `variants NAME` | a component set; under it `variant PROP=VALUE ...` lines, each a component with its own indented lines | |
| `inside LAYER` | adds the indented lines into a frame of the `--on` document | |

`size=`: `phone`/`iphone` 393x852, `iphone-pro-max`, `iphone-se`, `android` 412x917,
`tablet`/`ipad` 834x1194, `ipad-landscape`, `laptop` 1280x832, `desktop` 1440x1024, `web`
1440x900, `hd`/`1080p`/`tv`/`slide` 1920x1080, `720p`, `4k`, `watch`, `a4`, `letter`,
`instagram` 1080x1350, `instagram-square`/`square` 1080x1080, `story`/`reel`/`tiktok`
1080x1920, `facebook`/`og` 1200x630, `x`/`twitter` 1200x675, `linkedin` 1200x1200,
`linkedin-banner` 1584x396, `youtube`/`youtube-thumbnail` 1280x720, `banner` 1500x500,
`app-icon` 1024x1024, `icon` 512x512, any FigCraft preset (`iphone-17-pro`, `macbook-air`,
`dribbble-shot`...: `figcraft-lite sizes`), or `WxH`.

Box settings: `layout=row|column|grid|none`, `padding=N` / `V,H` / `T,R,B,L`, `gap=N`,
`justify=start|center|end|between|around|evenly` (along the flow), `align=start|center|end|baseline`
(across it), `wrap=true` (rows wrap onto more lines), `cols=` `rows=` (grid), `color=` and
`font=` (inherited by every text inside), `mode=dark|light` (screens and boxes: which
value of the `color ... dark=` lines they show).

## Things (no indented lines under them)

| Word | Settings besides the shared ones |
|---|---|
| `text WORDS` | `size=16` `weight=100-900\|thin\|light\|regular\|medium\|semibold\|bold\|extrabold\|black` `color=` `font=` `align=left\|center\|right\|justify` `line=` (px or `120%`) `spacing=` (px or `2%`) `case=upper\|lower\|title` `style=` `underline=true` `strike=true` `lines=N` (cut off with …). `\n` in WORDS breaks the line. Text over 30 characters in a column wraps to its width by itself; otherwise `width=fill` wraps it. |
| `button LABEL` | `style=solid\|outline\|ghost` `fill=` (default: the `primary` colour, else #3366ff) `color=` `icon=NAME` `size=16` `weight=` `padding=` `gap=` |
| `input PLACEHOLDER` | `label=` `value=` (typed text instead of the grey placeholder) `icon=` `size=` |
| `checkbox LABEL` | `checked=true` `color=` |
| `toggle on\|off` | `color=` |
| `badge TEXT` | `fill=` `color=` `size=12` (a pill) |
| `avatar AB` or `avatar FILE.png` | `size=40` `fill=` `color=` (a circle with initials, or the picture) |
| `icon NAME` | `size=24` `color=`; 66 line icons (`figcraft-lite icons`: home, search, user, menu, close, check, plus, heart, star, bell, settings, arrows and chevrons, cart, mail, lock, play, pause, camera, calendar, clock, trash, edit, share, download, upload, filter, grid, list, info, alert, eye, image, map, map-pin, chat, send, globe, bookmark, logout, refresh, phone, sword, shield, coin, trophy, gamepad, potion, bolt, skull, key, gift, flag, volume, music, battery, wifi, dot...), or any emoji (`icon 🔥`, up to size=127) |
| `image FILE [WxH]` | `fit=fill\|fit\|crop\|tile` `radius=`; `image WxH` alone is a grey placeholder with a picture icon (wireframes) |
| `bar VALUE` | 0-1 or `70%`; `fill=` `track=` `height=8` `width=` (health, mana, progress) |
| `chart bar\|line V1,V2,...` | `width=320` `height=160` `fill=` `gap=8` (bars stand on the bottom edge) |
| `divider` | `color=` `thick=1` (across a column, or up a row) |
| `spacer [N]` | N px, or with no N the free space (pushes the next lines to the end) |
| `rect WxH`, `ellipse WxH`, `circle D`, `star D points=5 inner=0.4`, `polygon D sides=6`, `line LENGTH`, `path SVG-DATA` | `fill=` `stroke=` `thick=` |
| `use COMPONENT [TEXT]` | a copy of a component; TEXT replaces its first text; `PROP=VALUE` picks a variant (`state=hover`); `text=` |

## Shared settings (any box or thing)

`name=` (for `set`, `$NAME` and `--only`), `fill=`, `gradient=#top,#bottom[,#more]`,
`stroke=#hex` `thick=1`, `radius=N` or `TL,TR,BR,BL`, `opacity=0-1` or `50%`,
`shadow=sm|md|lg|glow|none`, `blur=N`, `backdrop=N` (frosted glass behind), `width=N|fill|hug`,
`height=N|fill|hug`, `at=X,Y` (from the parent's top left; leaves the auto layout),
`pin=top-left|top|top-right|left|center|right|bottom-left|bottom|bottom-right` with
`margin=16` (sticks to that edge of the screen, or of a frame with a set size), `rotate=DEG`,
`hidden=true`, `clip=true|false`, `go=SCREEN|back|https://...` with
`transition=dissolve|instant|smart|slide-left|push-left|move-left` (and -right/-top/-bottom).
Any FigCraft layer property also works by its own name (`letterSpacing=`, `blend=multiply`,
`cornerSmoothing=0.6`, `strokeAlign=outside`...: `figcraft-lite params node.set`).

`width=fill` needs a parent whose width is set (a screen, a number, or a fill inside one); in
a hugging row it would collapse to nothing, so the tool only fills by itself where it can.

## Design system lines (top of the plan)

- `color NAME #hex [dark=#hex]`: a colour variable in the "Colors" collection (Light/Dark modes
  when any line has dark=). Use it as `fill=NAME`, `color=NAME`, `stroke=NAME`.
  `figcraft-lite tokens DOC out.css` writes them as CSS custom properties.
- `textstyle NAME size= weight= font= line= spacing=`: a text style; `text ... style=NAME`.
  Quick styles without a line: `display` 56, `h1` 40, `h2` 32, `title` 28, `h3` 24, `h4` 20,
  `subtitle` 18, `body` 16, `label` 14, `small` 14, `button` 16, `caption` 12.
- `font FAMILY`: every text's font (`figcraft-lite fonts WORD`). Default Inter.
- `template NAME` (first line only): start from a FigCraft starter (`figcraft-lite templates`:
  mobile-app, landing-page, dashboard, design-system, wireframe-kit, social-posts, slides,
  icon-set), then change it with `set`/`delete`/`inside`.

## Editing (with `--on DOC` or a template)

- `set LAYER key=value ...`: LAYER is a layer name (from `tree`; a text layer is named after
  its first line), `Screen/Name`, or `Name#2` for the second of that name. `all=true` changes
  every layer of that name (the same headline on five post sizes). A text takes `text=`
  `color=` `size=` `weight=` `font=` `align=` `style=`...; a box takes `fill=` `radius=`
  `hidden=true` `text=` (its first text)... and `go=`.
- `delete LAYER`.
- `inside LAYER` with indented lines: new things inside an existing frame.
- New `screen` lines go to the right of the document's frames. Pictures then show every frame.

## Raw commands

`step ID key=value ...` or `step ID {json}`: any FigCraft command (`figcraft-lite commands
WORD`, `figcraft-lite params ID`), checked by name and parameter names. `$NAME` (or
`[$A,$B]`) stands for a layer named with `name=`, a screen, or a layer of the `--on`
document. Save/export/open/collab steps are refused: OUT decides what is saved. So is any step
that would write a file itself (`data.fill dir=`, `component.playground path=`, `variable.export`):
leave that setting out. In the open app, `do file.save` is refused too: use `save OUT`.
