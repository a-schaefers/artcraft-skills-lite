<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a figcraft/ -->
<!-- app: FigCraft 0.19.0 (8346287e4) -->
# figcraft-lite recipes

Every plan here ran with FigCraft 0.19.0 exactly as written (`make PLAN OUT.figcraft OUT.png`),
and its pictures were looked at. Copy one, change the words.

## A two-screen phone app (login, then a dashboard), clickable

```
# a two-screen login flow
color primary #4f46e5
color text #101828
color muted #667085
textstyle Heading size=28 weight=bold

screen Login size=iphone padding=24 gap=16 color=text
  spacer 40
  icon lock size=40 color=primary
  text Welcome back style=Heading
  text Sign in to keep your streak going and see what your friends are up to. color=muted
  input you@example.com label=Email icon=mail
  input Password label=Password icon=lock
  row justify=between width=fill
    checkbox Remember me checked=true
    text Forgot password? color=primary weight=semibold size=14
  button Sign in width=fill go=Home
  spacer
  text No account? Sign up align=center width=fill color=muted size=14

screen Home size=iphone fill=#f9fafb gap=20 color=text
  row justify=between width=fill
    column gap=2
      text Good morning size=14 color=muted
      text Ann Lee size=22 weight=bold
    avatar AL
  card gap=12
    text Today's steps size=14 color=muted
    text 8,421 size=32 weight=bold
    bar 0.72
  row gap=12 width=fill
    card
      icon heart color=#e11d48
      text 72 bpm weight=semibold
    card
      icon bolt color=#f59e0b
      text 420 kcal weight=semibold
  chart bar 3,5,4,7,6,8,5 width=345 height=120
  button Back style=outline go=Login icon=arrow-left
```

`figcraft-lite make login.txt login.figcraft login.png` (both screens side by side), or
`login.pdf` (one page per screen). The `go=` lines make a prototype: open login.figcraft in
FigCraft and press play.

## Game UI: a title menu with button variants, and a HUD with an inventory bar

```
color gold #f5c542
color panel #1b2433cc
font Montserrat

variants MenuButton
  variant state=normal fill=#2a3a55 radius=8 padding=14,32 width=280
    text Button color=#ffffff weight=bold size=18 case=upper
  variant state=selected fill=#f5c542 radius=8 padding=14,32 width=280 shadow=glow
    text Button color=#1b2433 weight=bold size=18 case=upper

component Slot fill=#ffffff14 radius=8 width=64 height=64 justify=center stroke=#ffffff33
  icon sword color=#ffffff size=32

screen Title size=hd gradient=#1e3c72,#0b1020 justify=center align=center gap=20 color=#ffffff
  text DUNGEON DASH size=96 weight=black spacing=4 color=gold
  text Press start size=20
  use MenuButton New game state=selected go=Game
  use MenuButton Continue
  use MenuButton Options
  text v1.0 size=14 pin=bottom-right opacity=0.6

screen Game size=hd fill=#0b1020 layout=none color=#ffffff
  column gap=8 pin=top-left margin=24
    row gap=8
      icon heart color=#ff4d6d size=28
      bar 0.65 fill=#ff4d6d width=240 height=14 track=#ffffff22
    row gap=8
      icon bolt color=#4dabff size=28
      bar 40% fill=#4dabff width=240 height=14 track=#ffffff22
  row gap=8 pin=top-right margin=24
    icon coin color=gold size=32
    text 1,250 size=32 weight=bold color=gold
  card fill=panel radius=16 padding=12 pin=bottom shadow=none
    grid cols=6 gap=8
      use Slot
      use Slot
      use Slot
      use Slot
      use Slot
      use Slot
  button Pause style=ghost color=#ffffff icon=pause pin=top go=Title
```

`pin=` puts the HUD pieces in the screen's corners whatever its size; `use Slot` six times
fills the grid. `figcraft-lite export game.figcraft frames/ --scale 1,2` then gives
`Title.png`, `Title@2x.png`, `Game.png`, `Game@2x.png`; `--only Components` saves the parts sheet.

## A desktop landing page, plus a dark-mode screen from the same colour tokens

The picture file sits next to the plan (`image ../figure.png` is relative to the plan file).

```
color primary #0f766e dark=#2dd4bf
color ink #0f172a dark=#f8fafc
color page #ffffff dark=#0b1220
font Inter
screen Landing size=desktop fill=page padding=0 gap=0 color=ink
  row justify=between padding=24,80 width=fill
    row gap=8
      icon map color=primary size=28
      text Trailhead size=22 weight=bold
    row gap=32
      text Features
      text Pricing
      text About
      button Get the app size=14
  row gap=64 padding=64,80 width=fill
    column gap=24 width=fill
      badge New: offline maps
      text Find your next trail in seconds. size=56 weight=bold line=110%
      text Thousands of hand-checked routes, live weather and offline maps for every hike. size=20 color=#475569
      row gap=12
        button Download free icon=download
        button Watch demo style=outline icon=play
    image ../figure.png 480x360 radius=24
  grid cols=3 gap=24 padding=0,80 width=fill
    card
      icon map-pin color=primary
      text Routes near you weight=semibold size=18
      text Sorted by distance and difficulty. color=#475569
    card
      icon clock color=primary
      text Live conditions weight=semibold size=18
      text Weather and trail reports, hourly. color=#475569
    card
      icon download color=primary
      text Offline maps weight=semibold size=18
      text Keep going without signal. color=#475569
screen Landing dark size=desktop fill=page mode=dark color=ink
  text Same page in dark mode size=40 weight=bold
```

Then: `figcraft-lite code web.figcraft Landing landing.html` (HTML and CSS of the page) and
`figcraft-lite tokens web.figcraft tokens.css` (`--primary: #0F766E;` ... and a Dark block).

## Social posts in five sizes from a starter, all texts changed at once

```
template social-posts
set Six Saturdays. text=Ten trails. One summer. all=true
set SUMMER TRAIL SERIES text=NEW FOR 2027 all=true color=#ffd166
set Join the first walk text=Book your spot all=true
```

`figcraft-lite make soc.txt posts.figcraft posts/ --scale 0.5` saves one PNG per size
(Square, Portrait, Story, Link preview, Banner). The layer names come from
`figcraft-lite tree` of a first run with only the `template` line.

## Editing an existing design (.fig, .figcraft, .penpot, .sketch)

Made from the login recipe saved as `login.fig`; the original is never changed:

```
set Welcome back text=Hello again color=#e11d48
set Home/Card fill=#eef2ff
delete Login/Forgot password?
inside Home
  text Added from the edit plan weight=bold
screen Settings size=iphone
  text Settings style=h2
  toggle on
```

`figcraft-lite make edit.txt edited.figcraft edited.png --on login.fig`. `Home/Card` picks the
card on Home (there are three cards: plain `Card` is refused as ambiguous).
