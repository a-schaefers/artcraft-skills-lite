<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a pdfcraft/ -->
<!-- app: PdfCraft 0.23.2 (1955e5635) -->
# pdfcraft-lite recipes (each one ran on PdfCraft 0.23.2)

Merge, number, title (`make merged.pdf PLAN`):
```
open contract.pdf
add appendix.pdf
bookmark Appendix page=4
numbers
title Contract with appendix
```

Merge parts of files, clean up, redact, mark (`make out.pdf PLAN`):
```
open contract.pdf
add appendix.pdf pages=1-2
delete 2
rotate 90 pages=3
redact pattern=email
redact Ann Example
numbers where=bottom-right
watermark DRAFT
```

Photos into one PDF, each page fitted to A4:
```
open photo1.png fit=a4
add photo2.png fit=a4
title Holiday photos
```

One page as a picture (`edit contract.pdf page.png PLAN`; a single page saves as OUT itself):
```
keep 1
dpi 100
```
Every page as JPG (`edit contract.pdf pages.jpg PLAN` saves pages-1.jpg, pages-2.jpg...):
```
dpi 72
quality 80
```

One PDF per page (`edit contract.pdf part.pdf "split every=1"` saves part-1.pdf, part-2.pdf...).

Fill a form and flatten it (field names from `info form.pdf`):
```
fill name = Ann Example
fill email = ann@example.com
fill agree = yes
fill country = UK
flatten
```

Sign and date the last page:
```
sign Ann Example page=3 where=bottom-right
text Signed on 2026-12-02 page=3 where=bottom-left size=10
```

Digital signature in the form's signature field (ID from `newid "Ann Example" ann.p12 pw123456`):
```
fill name = Ann Example
digital id=ann.p12 password=pw123456 field=sig reason=I agree
```

Make a scan searchable, then smaller (a 150 ppi scan: 22 KB -> 10 KB):
```
ocr
compress ppi=72 quality=40
```
`compress target=10KB` alone took the same scan to 6 KB.

Redact on a scan (OCR first; OCR read the email as `ann @example.com`, so pattern=email found
nothing there, the name was found and boxed):
```
open scan.png fit=letter
ocr
redact Ann Example
redact pattern=phone
```

Password with restrictions; then remove it again (`edit locked.pdf open.pdf "unlock" --password boss5678`):
```
password open1234 owner=boss5678 printing=none copy=false
```

Review marks:
```
highlight Quarterly Report
highlight 12,000 dollars style=underline color=red
note Check this number page=2 where=top-right
stamp approved page=1 where=top-right
```

Letterhead and footer (a logo goes over whatever is already there: check with `sheet`/`look`):
```
image logo.png page=1 where=top-left width=80
text ACME Corp, 1 Main Street page=1 where=top-right size=10
footer Confidential where=left
numbers where=bottom-right format="{page}/{pages}"
```

Legal: `bates ACME- start=1001` (ACME-001001...). Archive: `pdfa` (reports what still
breaks PDF/A). Hidden data: `sanitize metadata,comments`. To text or Markdown:
`edit contract.pdf contract.md "keep 1-2"` (`.txt`, `.docx`, `.html` the same way).

A new PDF from nothing:
```
blank count=2 size=a4
text Hello world page=1 where=center size=30
numbers format="{page} / {pages}"
```
