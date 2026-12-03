<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a designcraft/ -->
<!-- app: DesignCraft 0.22.0 (1cb148f92) -->
# designcraft-lite plan: every word

A plan is lines, one thing per line, run top to bottom. Each line starts with a word; settings are
`key=value` at the end (no quotes needed in the words before them). `#` starts a comment, blank
lines and `- ` bullets are ignored. `check PLAN` reports every mistake at once, with line numbers.

Lengths: write a unit, `mm` `cm` `in` `pt` `px` or `%` (of the page, or of the column area for
`w=`/`h=` inside columns). A bare number is the page size's own unit (mm for A sizes, in for
letter/legal/tabloid, px for screen sizes). Font sizes, leading and stroke weights are points.
Colours: a `color` name, `#rrggbb`, `black`, `white` (paper), `none`, `registration`.

## Document and pages

| Line | What it does |
|---|---|
| `page SIZE [landscape]` | first line: the document. SIZE from `sizes`, or `85x55mm`, `1080x1350px`, `8.5x11in` |
| settings | `bleed=3mm` `margins=12mm` (or four: `margins=15mm,20mm,12mm,18mm` top,bottom,inside,outside; inside = left on single pages) `columns=3` `gutter=5mm` `facing=true` `pages=N` `parent=` |
| `page` | later: the next page (a bare `page` before any content stays on page 1) |
| `page N [parent=B\|none]` | go to page N, adding pages if needed |
| `parent [A\|B]` | the lines after it go on that parent page and show on every page using it. `at=top`/`at=bottom` sit in the top/bottom margin; `at=bottom-outside` is the outer corner on facing pages |

Facing pages: page 1 is a right page alone; 2-3, 4-5 are spreads. Columns come from `columns=`.

## Colours and styles

| Line | What it does |
|---|---|
| `color NAME #rrggbb` or `color NAME C,M,Y,K` | a swatch (CMYK in percent). `spot=true` for a spot colour |
| `style NAME settings` | change a ready-made style or make a new one: `font=` `weight=` `size=` `leading=` `color=` `align=` `caps=true` `tracking=` `before=` `after=` `indent=` `tab=right` `leader=.` `based=STYLE` |

Ready-made styles (`styles`): title, headline, subhead, kicker, body, quote, caption, small, folio,
menu (tab to the right edge with dot leaders), button. Their sizes scale with the page. A style
name can start a line: `headline Our Story` is `text Our Story style=headline`.

`weight=` regular medium semibold bold black light thin extrabold italic bold-italic
semibold-italic medium-italic light-italic (the font must have it: `fonts`).
`align=` left center right justify justify-all.

## Content (each makes one frame on the current page)

| Line | What it does |
|---|---|
| `text WORDS` | a text frame sized to its words. `\n` paragraph, `\t` tab, `{page}` page number, `{pages}` the page count (written in as a number), `**bold**`, `*italic*` |
| `story FILE` | long text from .txt .md .docx .rtf. `flow=true` adds pages until all of it is placed; `name=a` lets `more a` go on with it |
| `more NAME` | continue the text of `name=NAME` in a new frame (threaded) |
| `image FILE` | a picture, at its own shape unless `h=` is given. `fit=fill` (default, crops) `fit` (whole picture) `stretch` `center` `frame`; `focus=top\|center\|bottom-right...` where to keep when cropping |
| `box` | a rectangle: `fill=` `stroke=` `weight=` `corner=3mm` `shape=ellipse` `opacity=0.8` |
| `background COLOR\|FILE` | fills the page to the bleed, behind everything |
| `rule` | a line across the column: `color=` `weight=` |
| `qr TEXT_OR_URL` | a QR code: `size=25mm` `color=` |
| `gap 10mm` | space before the next stacked line |
| `menu`, `title`, `headline`... | a text line in that style |

Text settings: `style=` `font=` `weight=` `size=` (`size=fit` = as big as fits the width)
`leading=` `color=` `align=` `caps=true` `tracking=` `before=` `after=` `indent=` `columns=2`
`inset=` `valign=top|middle|bottom|justify` `tab=` `leader=` `fill=` (box behind the text).

Frame settings for every content line: `name=` `fill=` `stroke=` `weight=` `corner=` `opacity=`
`rotate=` `shadow=true`.

## Where a frame goes

- No position: frames stack down the margin area (or their column), each `gap=` below the last
  (default a small gap).
- `at=` top-left top top-right left center right bottom-left bottom bottom-right, inside the margins;
  `top-outside` `bottom-outside` `top-inside` `bottom-inside` (facing pages); `margins` = the whole
  margin area; `page` = the trim; `full` = the page plus bleed.
- `bleed=true`: the frame reaches out to the page edges it touches (photos, bands).
- `x= y= w= h=` (also `width=`/`height=`): exact, from the page's top-left corner.
- `col=2`, `col=1-2`: the page's columns. With `at=full` or `at=page` a column becomes a
  panel to the middle of the gutter (tri-folds).

## Editing and output

| Line | What it does |
|---|---|
| `replace OLD with NEW` | every match in the document (for `edit`) |
| `output` | `dpi=300` (PNG/JPG) `quality=90` (JPG) `marks=true` (crop marks, PDF) `bleed=false` `standard=x4\|x1a\|a2b` (PDF/X) `pages=1-2` `spreads=true` |
| `step ID key=value` or `step ID {json}` | any DesignCraft command (`commands WORD`, `params ID`). `$name` is the id of a `name=` frame, `$name.story` its story. Steps that write files (save/export, links.copyTo, script.run...) and close/new/open steps are refused: OUT's ending decides the file |

OUT endings: `.pdf` (with bleed, if the page has one), `.png` `.jpg` (one file per page:
OUT-1.png, OUT-2.png...; one page writes OUT itself), `.designcraft`, `.idml`, `.pptx`, `.html`, `.epub`.
