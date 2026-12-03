<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a designcraft/ -->
<!-- app: DesignCraft 0.22.0 (1cb148f92) -->
# Recipes (each ran with DesignCraft 0.22.0)

Swap in your own words, colours and pictures. `photo.jpg` stands for the user's picture.

## A5 event flyer, print PDF with bleed

`designcraft-lite make ~/flyer.pdf flyer.txt`

```
page A5 bleed=3mm margins=12mm
color brand #e4572e
color ink #1d2a3a
style title color=brand align=center
image photo.jpg at=top h=45% bleed=true
text Summer Fair style=title size=fit
text Saturday 14 June\n10am – 4pm style=subhead align=center color=ink
text Games, **live music**, cakes and a *dog show*. Bring the whole family and a picnic blanket. style=body align=center
text Village Green, Little Hampton style=subhead color=white align=center fill=brand at=bottom h=18mm bleed=true valign=middle
```

## Magazine pages: facing, 3 columns, page numbers, a story that adds pages

`designcraft-lite make ~/review.pdf mag.txt` (said: `the story flowed onto 3 new page(s)`)

```
page A4 facing=true columns=3 margins=15mm bleed=3mm
color plum #5b2a86
style headline color=plum
parent
text {page} style=folio at=bottom-outside w=20mm align=right
text THE QUIET REVIEW · SPRING style=kicker at=top
page
text Feature style=kicker
headline The Quiet Art of Layout
text Grids, type and colour: how great pages are made. style=subhead
image photo.jpg col=1-2 h=60mm
text The dusk, drawn in code. style=caption col=1-2
story article.txt name=feature flow=true
```

## Restaurant menu with dotted leaders (PNG preview)

`designcraft-lite make ~/menu.png menu.txt`

```
page A4 margins=20mm
color wine #7a1f2b
background #fbf6ee
title Trattoria Lucia align=center color=wine
text Pizza & Pasta · Est. 1987 style=kicker align=center
rule color=wine weight=1.5
headline Pizza
menu Margherita\t9.50\nDiavola\t11.00\nQuattro Formaggi\t12.50
headline Pasta gap=8mm
menu Spaghetti Carbonara\t12.00\nPenne all'Arrabbiata\t10.50\nLasagne\t13.00
text All pizzas can be made gluten free. Ask us about allergens. style=caption at=bottom align=center
```

## Two-sided business card with a QR code

`designcraft-lite make ~/card.pdf card.txt`

```
page business-card bleed=2mm margins=5mm pages=2
color teal #0f766e
text Ann Example style=headline color=teal
text Head Baker style=small
gap 3mm
text ann@example.com\n+44 7700 900123\nexample.com style=small at=bottom
qr https://example.com size=14mm at=bottom-right
page 2
background teal
text ANN'S BAKERY style=title color=white align=center at=center size=fit
```

## Instagram sale post

`designcraft-lite make ~/sale.png insta.txt` (1080x1080 px)

```
page instagram
background #111827
image photo.jpg at=top h=55% bleed=true
text 50% OFF style=title color=#facc15 size=fit align=center
text This weekend only · all summer stock style=subhead color=white align=center
text shop.example.com style=small color=#9ca3af at=bottom align=center
```

## Tri-fold brochure (3 panels a side)

`designcraft-lite make ~/brochure.pdf tri.txt`

```
page trifold bleed=3mm margins=10mm pages=2
color sea #0e7490
text Welcome style=headline col=1
text We are a small team of guides running walks on the coast since 2004. style=body col=1
image photo.jpg col=2 h=50%
text Walks every day style=subhead col=2
box col=3 at=full fill=sea
text Coast Walks style=title color=white col=3 at=center align=center size=fit
page 2
text Book now style=headline col=2 align=center
qr https://example.com/book size=40mm col=2
```

## Change a word in a saved document, save as PDF

```
designcraft-lite make ~/flyer.designcraft flyer.txt
designcraft-lite edit ~/flyer.designcraft ~/flyer-sunday.pdf "replace Saturday 14 June with Sunday 15 June"
```
says `note: line 1: replaced 1 time(s)`. Convert only: `designcraft-lite edit IN.idml OUT.pdf ""`.

## A raw command: a drop cap (select the frame first)

```
page A6
text Hello there, a drop cap paragraph with enough words to wrap over several lines in the frame. name=a
step selection.set ids=["$a"]
step type.para {"attrs":{"dropCapLines":3,"dropCapChars":1}}
```
