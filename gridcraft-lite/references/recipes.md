<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a gridcraft/ -->
<!-- app: GridCraft 0.20.0 (fc9fd456b) -->
# gridcraft-lite recipes (each one ran on GridCraft 0.20.0)

Monthly budget with a pie chart (`make budget.xlsx`; the same plan with `budget.png` saves the chart):
```
sheet Budget
row Item, Category, Amount, Share
row Rent, Housing, 1200
row Food, Living, 450.50
cell A4 Total
cell C4 =SUM(C2:C3)
formula D2:D3 =C2/$C$4
header A1:D1
format C2:C4 currency
format D2:D3 percent decimals=1
width A:D auto
freeze A2
chart A1:A3,C1:C3 type=pie title=Where the money goes
expect C4 1650.5
```

Invoice, printed to one A4 page (`make invoice.pdf`, or `.xlsx`):
```
sheet Invoice
cell A1 INVOICE
merge A1:D1
style A1 size=18 bold=true align=center
at A3
row Bill to, Acme Ltd
row Date, 2026-12-01
row Due, =B4+30
format B4:B5 date
at A7
row Item, Hours, Rate, Amount
row Design, 10, 80, =B8*C8
row Build, 24.5, 95, =B9*C9
row Test, 6, 70, =B10*C10
total D7:D10 label=Subtotal
cell C12 VAT 20%
cell D12 =ROUND(D11*0.2,2)
cell C13 Total
cell D13 =D11+D12
header A7:D7
border A7:D10 all
border C13:D13 double-bottom
style C13:D13 bold=true
format C8:D13 currency
width A:D auto
page portrait paper=A4 fit=page
expect D11 3547.5
expect D13 4257
```

Task tracker with a status dropdown, overdue rows in red and progress bars:
```
sheet Tasks
row Task, Owner, Status, Due, Done %
row Write brief, Ann, Done, 2026-12-01, 100%
row Build model, Bob, Doing, 2026-12-10, 40%
row Test, Cy, Todo, 2026-12-20, 0%
header A1:E1
format D2:D50 date
format E2:E50 percent
dropdown C2:C50 Todo,Doing,Done
validate E2:E50 decimal min=0 max=1 message=Enter 0% to 100%
highlight C2:C50 =Done fill=lightgreen color=darkgreen
highlight D2:D50 formula =AND($D2<TODAY(),$C2<>"Done") fill=lightred
databar E2:E50 color=#70AD47
width A:E auto
freeze A2
filter A1:E4
cell G1 Open tasks
cell H1 =COUNTIF(C2:C50,"<>Done")-COUNTBLANK(C2:C50)
expect H1 2
```

Sales table, an Excel table with totals, a filter, and a pivot with its chart:
```
sheet Sales
row Date, Region, Rep, Units, Price, Revenue
row 2026-01-05, East, Ann, 10, 25, =D2*E2
row 2026-01-09, West, Bob, 4, 25, =D3*E3
row 2026-02-02, East, Cy, 7, 30, =D4*E4
row 2026-02-15, West, Ann, 12, 30, =D5*E5
row 2026-03-01, North, Di, 3, 40, =D6*E6
header A1:F1
format A2:A6 date
format E2:F6 currency decimals=0
table A1:F6 name=SalesTable style=medium9 totals=true
filter A1:F6 D>5
pivot A1:F6 rows=Region values=Revenue func=sum chart=column title=Revenue by region
sheet Pivot
cell A1 Revenue by region
style A1 bold=true size=14
page landscape fit=width
expect Sales!F2 250
```

Game unit balance table with lookups on a second sheet:
```
sheet Units
row Unit, Class, HP, Attack, Defense, Speed, Cost, Power, Power per gold
row Knight, Melee, 120, 18, 14, 4, 150
row Archer, Ranged, 70, 22, 6, 6, 120
row Mage, Ranged, 60, 30, 4, 5, 180
row Scout, Melee, 80, 10, 8, 9, 90
row Golem, Melee, 220, 14, 20, 2, 260
formula H2:H6 =ROUND(C2*0.2+D2*2+E2*1.5+F2*3,1)
formula I2:I6 =ROUND(H2/G2,3)
header A1:I1
colorscale I2:I6
highlight H2:H6 top 1 fill=lightgreen bold=true
width A:I auto
freeze B2
dropdown B2:B20 Melee,Ranged,Support
validate C2:G20 whole min=1 max=999 message=Stats are whole numbers 1-999
sheet Lookup
row Unit, Attack
row Mage, =XLOOKUP(A2,Units!A2:A6,Units!D2:D6,"?")
row Golem, =VLOOKUP(A3,Units!A2:G6,4,FALSE)
row Best value, =INDEX(Units!A2:A6,MATCH(MAX(Units!I2:I6),Units!I2:I6,0))
expect Lookup!B2 30
expect Lookup!B3 14
chart Units!A1:A6,Units!H1:H6 type=column title=Power
```

Cleaning a messy CSV (spaces, case, duplicates, a column to split), saved as CSV:
```
gridcraft-lite read messy.csv
gridcraft-lite edit messy.csv clean.csv "trim
proper B2:B5
dedupe A1:D5
split D2:D4 by=- into=E2
sort A1:F4 by=C desc"
```

Adding rows to an existing tracker (rows go under the data already there):
```
gridcraft-lite edit q.xlsx q2.xlsx "sheet Data
row Bob, 4
row Cy, 5"
```

Conversions and pictures of an existing workbook:
```
gridcraft-lite convert sales.xlsx sales.json             # rows of the active sheet as records (row 1 = keys)
gridcraft-lite convert sales.xlsx summary.csv --sheet Pivot
gridcraft-lite convert sales.xlsx sales.pdf              # every sheet
gridcraft-lite picture sales.xlsx chart.png              # the first sheet with a chart; --chart N
```
