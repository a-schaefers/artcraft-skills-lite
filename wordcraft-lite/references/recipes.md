<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a wordcraft/ -->
<!-- app: WordCraft 0.19.1 (5d658dc03) -->
# Recipes

Every plan here ran with WordCraft 0.19.1 and was checked with `wordcraft-lite read` and a
page picture. Save the plan to a file and run `wordcraft-lite make OUT.docx PLAN`.

## Cover letter (Letter paper)

```
font Liberation Serif size=11
margins 1in
p **Ann Lee**\n12 Harbour Road\nBristol BS1 4AA\nann@example.com
date
p Mr Tom Price\nHiring Manager, Northwind Ltd\n1 Market Street\nLondon EC1 2BB space-before=12
p Dear Mr Price, space-before=12
p I am writing to apply for the post of Office Manager advertised on your website. align=justify
p In my five years at Southbay Supplies I ran a team of six and cut ordering costs by 18%. align=justify
p I would welcome the chance to talk. Thank you for your time.
p Yours sincerely, space-before=12
p Ann Lee space-before=36
```

`date` writes today's date. `space-before=36` leaves room to sign.

## CV with dates on the right

```
margins 0.8in
title Sam Okafor align=center
p Data Analyst · sam@example.com · 07700 900123 align=center
h1 Experience
p **Senior Analyst**, Brightline Bank\t*2021 – present* tab=right
bullet Built the monthly risk dashboard used by 40 managers
bullet Cut report run time from 3 hours to 20 minutes
p **Analyst**, Coastal Insurance\t*2016 – 2021* tab=right
bullet Priced 12 new policy lines
h1 Skills
p SQL, Python, Power BI, forecasting
```

`\t` plus `tab=right` puts the dates against the right margin.

## Resume from WordCraft's own template

```
template resume
replace Alex Rivera with=Sam Okafor
replace Illustrator · alex@example.com · portfolio.example.com with=Data Analyst · sam@example.com · 07700 900123
replace Lead Illustrator, Harbor Books with=Senior Analyst, Brightline Bank
replace Freelance Illustrator with=Analyst, Coastal Insurance
replace BFA Illustration, Coastal College of Art with=BSc Statistics, University of Leeds
replace Ink, gouache, digital painting, book layout, lettering with=SQL, Python, Power BI, forecasting
```

Run `wordcraft-lite make /tmp/t.docx "template resume"` and `read` it first to see the text
you can replace.

## Essay (double spaced, first-line indents, name and page in the header)

```
font Liberation Serif size=12
spacing 2
style Normal space-after=0 first-line=0.5in
header Okafor {page} align=right
p Sam Okafor\nProfessor Hale\nEnglish 101\n2 December 2026 first-line=0
p The River in Winter align=center first-line=0
p When the river freezes, the town changes. The ferry stops, the market moves indoors, and the children walk across the water to school as if it had always been a road.
p Second paragraph of the essay.
```

## Invoice (A4)

```
paper A4
title INVOICE
p **Bright Ideas Ltd**\n4 Mill Lane, York YO1 7AB\t**Invoice no.** 2026-041\n\t**Date** 2 December 2026 tab=right
p **Bill to:**\nNorthwind Ltd\n1 Market Street, London space-before=12
row Item | Qty | Unit price | Amount style=Grid Table 4 – Blue
row Logo design | 1 | £600.00 | £600.00
row Business cards (500) | 2 | £45.00 | £90.00
row **Total** | | | **£690.00**
p Payment within 30 days to sort code 12-34-56, account 12345678. space-before=12
footer Bright Ideas Ltd · Company no. 01234567 align=center
```

Cells are plain text: the `**` markers are dropped, not shown as bold (here the table style
bolds the first column). Bold a cell afterwards with `format £690.00 bold=true`.

## Report with contents, footnote, lists, table and picture (A4)

```
# a short report
paper A4
margins 2.5cm
font Liberation Serif size=11 headings=Liberation Sans
footer Page {page} of {pages} align=center
header Acme Ltd — Quarterly Report align=right
properties title=Quarterly Report author=Ann Lee
title Quarterly Report
subtitle Third quarter, 2026
toc levels=2
h1 Summary
p Sales grew **12%** this quarter, led by *online orders*. See [our site](https://example.com).
footnote Figures are unaudited.
h2 Highlights
bullet New warehouse opened
bullet Two new suppliers
bullet Faster shipping level=2
number Hire staff
number Train staff
number Review in spring
h1 Numbers
row Region | Q2 | Q3
row North | 120 | 140
row South | 90 | 101
caption Sales by region
image figure.png width=40%
caption Our mascot
quote Small steps, every day.
pagebreak
h1 Next steps
p We will expand to the west.\nThe plan starts in January. align=justify
```

The `toc` page numbers and the footer's page fields are filled in when the tool saves.

## Report from Markdown notes

```
paper A4
header Team notes align=right
pagenumbers align=center
title Planning Notes
insert notes.md
```

Or without a plan: `wordcraft-lite convert notes.md notes.docx`, then
`wordcraft-lite convert notes.docx notes.pdf`.

## Screenplay

```
scene INT. KITCHEN - NIGHT
action Rain hammers the window. MAYA (30s) stirs a pot that has long gone cold.
character Maya
paren quietly
dialogue You said you'd be back by nine.
character Leo
dialogue I know. I'm sorry.
transition CUT TO:
scene EXT. STREET - CONTINUOUS
action Leo stands under a broken umbrella.
```

## Lists: nesting, restarting, letters

```
p Intro
number one
number two
number three level=2
number four
number again one restart=true
number again two
bullet b1
bullet b2 level=2
number after bullets
p middle
number fresh list
number letters kind=lowerLetter
p end align=center
p plain after center
```

`read` shows `1. 2. a. 3.`, then `1. 2.` again after `restart=true`, and `a)` for letters.

## A template with {{placeholders}}, then filled in with tracked changes

`wordcraft-lite make offer-template.docx tpl.plan`:

```
header {{company}} — Offer letter
title Offer of Employment
p Dear {{name}},
p We are pleased to offer you the role of {{role}} at {{company}}, starting {{start}}.
h1 Terms
p The salary is {{salary}} per year.
p Please reply by Friday.
```

`wordcraft-lite edit offer-template.docx offer-ann.docx fill.plan`:

```
fill name=Ann Lee role=Office Manager company=Northwind Ltd start=1 March 2027 salary=£38,000
author Claude
track on
replace Friday with=Monday 10 February
p The offer includes 25 days of holiday. after=The salary is
format Offer of Employment color=navy
comment Confirm the start date with HR on=1 March 2027
delete Please reply paragraph=true
h1 Signature
signature name=Tom Price title=Director
```

The `fill` comes before `track on`, so it is not marked; the later lines are tracked
changes by Claude, with one comment.

## Mail merge: one letter per row

`people.csv`:

```
name,role,company,start,salary
Ann Lee,Office Manager,Northwind,1 March,£38k
Bo Chen,Designer,Northwind,3 April,£41k
Cy Diaz,Driver,Northwind,9 May,£29k
```

`wordcraft-lite edit offer-template.docx offers.docx "merge people.csv"` prints
`saved offers.docx (3 copies, 1 page(s) each, ...)`: each copy on its own page, the header's
`{{company}}` filled too. A placeholder with no column of that name stops it before anything
runs.
