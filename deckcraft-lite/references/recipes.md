<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a deckcraft/ -->
<!-- app: DeckCraft 0.20.0 (92c3ac174) -->
# deckcraft-lite recipes (each one ran on DeckCraft 0.20.0)

Picture names are examples: use the user's real files (the runs used a 400x300 PNG).

## Pitch deck (startup) -> .pptx, then the same plan -> .pdf

```
theme Ember
transition fade
footer Acme Rockets
numbers

title Acme Rockets sub=Series A pitch, 2026
notes Hi, I'm Ann. Thanks for coming.

slide The problem
- Launches cost $10M each
- Rockets fly once
  - even the small ones
notes Most of the cost is the rocket we throw away.
animate bullets fly option=b

big 10x label=cheaper per launch

columns Before and after
left Today
- $10M a launch
- Months of waiting
right With Acme
- $1M a launch
- Weekly flights

image rocket.png caption=Our first rocket, 3 m tall title=Meet Rocky

chart column Revenue ($M)
labels 2024, 2025, 2026
series Revenue 1, 3, 9

table The plan
row Quarter | Goal | Owner
row Q1 | First flight | Ann
row Q2 | Ten flights | Bo

diagram cycle How we fly
- Launch
- Land
- Refuel
- Repeat

quote The cheapest rocket is the one you fly twice. by=Ann Example

slide Thank you
- ann@example.com
add icon zap at=right
```

`deckcraft-lite make ~/pitch.pptx pitch.txt`, then `deckcraft-lite make ~/pitch.pdf pitch.txt`.

## Class / lecture slides, handouts PDF (3 slides a page with lines for notes)

```
theme Meadow
footer Biology 101 - Week 3
numbers
pdf handouts per=3

title Photosynthesis sub=Biology 101, week 3
slide Today
- What plants need
- Where it happens
- The two stages
notes Ask who watered a plant this week.
columns Light vs dark reactions
left Light reactions
- In the thylakoids
- Make ATP and NADPH
right Calvin cycle
- In the stroma
- Makes sugar from CO2
animate left fade
animate right fade
diagram process The whole process
- Light in
- Water split
- Sugar made
quote Nothing in biology makes sense except in the light of evolution. by=Theodosius Dobzhansky
slide Check yourself numbered=true
- Where do the light reactions happen?
- What does the Calvin cycle make?
```

## Game design pitch (dark theme, diagrams for the loop and roadmap)

```
theme Nocturne fonts=Friendly
transition push option=l

title Moss Knight sub=A cozy action game - pitch
section The game sub=What you do for 20 hours
diagram cycle Core loop
- Explore the grove
- Fight the rot
- Grow new moss
- Upgrade your armor
diagram timeline Roadmap
- Prototype - Jan
- Vertical slice - Apr
- Early access - Sep
diagram funnel Audience
- Cozy players
- Action fans
- Our players
slide Why it sells numbered=true
- Cozy games keep growing
- Few have real combat
- Streamable boss fights
animate everything fade
table Budget style=dark1-accent1
row Item | Cost
row Team, 12 months | $600k
row Art and music | $150k
chart pie Where the money goes
labels Team, Art, Marketing
series Share 60, 25, 15
blank
add text Thank you! at=center size=60 bold=true
add shape star5 at=top-right fill=#FFC53D
add icon heart at=bottom-left color=#FF6B9A
```

## Product launch

```
theme Slate colors=Ocean
transition morph

title Introducing Pulse sub=The watch that coaches you
image watch.jpg
big 7 days label=battery life
chart line Pre-orders (thousands) values=true
labels Mon, Tue, Wed, Thu, Fri
series 2026 2, 5, 9, 14, 22
series 2025 1, 2, 3, 5, 6
slide Pricing
- Pulse - $199
- Pulse Pro - $299
add shape roundRect at=right text=Ships May 1 fill=#0EA5E9 color=#FFFFFF size=32
animate shape zoom
section Available today sub=pulse.example.com
```

## Meme / joke deck, one picture per slide -> PNGs (meme-01.png, meme-02.png ...)

```
theme Nocturne
meme cat.jpg top=WHEN THE BUILD PASSES bottom=ON THE FIRST TRY
quote The cheapest rocket is the one you fly twice. by=Ann Example
big 10x label=cheaper per launch
image cat.jpg
```

`deckcraft-lite make ~/memes/meme.png memes.txt`; add `png scale=1` for 960x540 pictures.
An animated GIF of the same deck: `deckcraft-lite make ~/memes.gif memes.txt` (add
`gif seconds=3`).

## Fix an existing deck (edit IN OUT PLAN)

First read it: `deckcraft-lite outline talk.pptx`. Then:

```
on 2 title=The real problem
- Launches cost $10M
- Rockets fly once
notes New notes for slide two.
animate title zoom
delete 3
replace Acme with=Zenith
slide Questions?
- ask away
transition push option=u
```

`deckcraft-lite edit talk.pptx talk-v2.pptx fix.txt` (check it first with
`deckcraft-lite check fix.txt talk.pptx`). Slide numbers in `on`/`delete` are the deck's as
opened.

## Slides from a pasted outline

Turn each heading into `slide HEADING`, each point into `- point`, keep sub-points indented
two spaces, and put long explanations in `notes`. More than 8 points: split the slide.
