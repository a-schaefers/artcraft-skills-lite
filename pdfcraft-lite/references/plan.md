<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a pdfcraft/ -->
<!-- app: PdfCraft 0.23.2 (6ab40c5f0) -->
# pdfcraft-lite plan words

A plan is lines, done top to bottom; `#` starts a comment. Settings are `key=value` at the
end of a line (the last one may hold spaces: `format=Page {page} of {pages}`; quote earlier
ones). `pdfcraft-lite check PLAN` reports every mistake without running: unknown words and
settings (with did-you-mean), page numbers past the end (the page count is followed line by
line), positions off the page, form field names and choices, words that are not in the
document's text, missing passwords.

Pages: `1-3,7`, `4-last`, `odd`, `even`. Positions: `where=top-left|top|top-right|left|center|
right|bottom-left|bottom|bottom-right` (36-point margins) or `at=X,Y`, points from the page's
top-left (72 points = 1 inch; Letter 612x792, A4 595x842). `rect=`/`area=` are X0,Y0,X1,Y1.

## Files

| Line | Does |
|---|---|
| `open FILE [pages=] [password=PW] [fit=a4\|letter] [dpi=N]` | the first file: a PDF, a picture (png jpg tif gif bmp) or a .txt. Pictures are one page each, at their own size unless `fit=` (shrinks the page to fit that paper) or `dpi=` |
| `add FILE [pages=] [at=N] [password=PW] [fit=] [dpi=]` | more pages at the end, or starting at page N. `insert FILE at=N` is the same |
| `blank [count=1] [at=N] [size=a4\|letter\|legal\|a3\|a5\|WxH]` | empty pages; as the first line it starts a new PDF |

Word and Excel files need LibreOffice, which the Flatpak doesn't have (another install of PdfCraft
may use the computer's LibreOffice; untested).

## Pages

| Line | Does |
|---|---|
| `keep 3,1,2,4-last` | only these pages, in this order (extract, reorder) |
| `delete 2,5-6` | remove pages |
| `move 5 to=1` | page 5 becomes page 1 (`move 4-5 to=2` moves both) |
| `rotate 90\|180\|270\|left\|right [pages=]` | quarter turns (90 = clockwise) |
| `reverse [pages=]` | back to front |
| `duplicate 2 [at=N]` | copy pages (after the last of them, or to N) |
| `crop POINTS [pages=]`, `crop left= top= right= bottom=` | cut margins off |
| `split every=N` / `before=3,7` / `bookmarks=true` / `size=MB` | save OUT-1.pdf, OUT-2.pdf... (done when saving; every part name is checked first; a `password` line protects each part, checked before saving; a protected IN needs `unlock` then `password` lines) |

## Marks

| Line | Does |
|---|---|
| `watermark TEXT [opacity=0.3] [size=] [color=] [angle=45] [behind=true] [pages=]` | diagonal text; `watermark image=FILE [scale=0.5]` a picture |
| `header TEXT [where=left\|center\|right] [size=10] [color=] [font=helvetica\|times\|courier] [pages=]` | text at the top of each page; tokens `{page}` `{pages}` `{date}` |
| `footer TEXT ...` | the same at the bottom |
| `numbers [where=bottom] [format="Page {page} of {pages}"] [start=1] [size=] [pages=]` | page numbers; where: top-left, top, top-right, bottom-left, bottom, bottom-right |
| `bates PREFIX [start=1] [digits=6] [where=bottom-right]` | ACME-000001... |
| `background #rrggbb [opacity=] [pages=]` / `background image=FILE` | behind the content |
| `stamp NAME [page=1] [where=\|at=]` | approved, draft, confidential, final, void, sign here... (`names`) |
| `stamp image=FILE page=N [where=\|at=] [width=150]` | a picture stamp |
| `labels 1-4 style=lower-roman [prefix=] [start=]` | page labels (i, ii, iii) shown by viewers |

Numbers, footers with `{page}` and Bates are drawn when their line runs: put them below
the lines that add, delete or move pages (the tool warns).

## On a page

| Line | Does |
|---|---|
| `text WORDS page=N [where=\|at=] [size=12] [color=] [font=] [bold=true] [italic=true] [width=] [align=]` | real page text (`\n` starts a new line); Western European letters only |
| `image FILE page=N [where=\|at=] [width=200]` | a picture, its height from its shape |
| `replace OLD with=NEW [case=true] [whole=true]` | edits the page's own text, keeping its font |
| `bookmark TITLE page=N` | an outline entry |

## Comments and forms

| Line | Does |
|---|---|
| `highlight TEXT [color=yellow] [style=highlight\|underline\|strikeout\|squiggly] [pages=] [note=]` | every match, on every page |
| `note TEXT page=N [where=\|at=] [color=]` | a sticky note |
| `fill FIELD = VALUE` | one form field (names and choices: `info FILE`); check boxes `= yes/no` |
| `field NAME type=text\|checkbox\|combo\|list\|radio\|date\|signature page=N rect=X0,Y0,X1,Y1 [options=a\|b\|c]` | a new form field |
| `flatten [forms\|comments]` | bake fields and comments into the page |

## Signing, privacy, security

| Line | Does |
|---|---|
| `sign NAME page=N [where=\|at=]` | a handwriting-font signature, baked into the page on save |
| `sign image=FILE page=N [where=\|at=]` | a signature picture (PNG/JPG) |
| `digital id=FILE.p12 password=PW [field=NAME \| page=N where=] [reason=] [location=] [certify=true]` | a digital signature, done last (make an ID: `pdfcraft-lite newid NAME OUT.p12 PASSWORD`, or `--password-file FILE` in place of PASSWORD) |
| `redact TEXT [case=true] [whole=true] [page=N \| pages=2,5]` | every match (or only those on page N / those pages) removed for good, black box drawn; bookmark titles, comments, text fields and metadata that hold it get `[redacted]` in its place; the saved file is audited (page text, bookmarks, comments, fields, metadata, attachments) and anything left is a WARNING |
| `redact pattern=email\|phone\|ssn\|credit-card\|date\|iban` / `redact regex=RE` | by pattern (`regex` is Rust syntax) |
| `redact page=N area=X0,Y0,X1,Y1`, `redact page=4`, `redact pages=4,6` | an area, whole pages; `overlay=TEXT`, `color=` for the box |
| `sanitize [metadata,comments,form-fields,attachments,...]` | remove hidden information (all kinds when none named) |
| `ocr [pages=] [force=true] [dpi=300] [clean=true]` | English text over scanned pages, so they can be searched and redacted |
| `password OPEN [owner=PW] [printing=none\|low\|high] [copy=false] [changes=none\|...]` | encrypt (AES-256); restrictions need `owner=` |
| `unlock` | remove the password (open the file with `password=PW`) |

## Document and saving

| Line | Does |
|---|---|
| `title`, `author`, `subject`, `keywords TEXT` | metadata |
| `pdfa [2b\|3b]` | declare PDF/A; the save reports what still breaks it |
| `compress [quality=60] [ppi=150] [target=2MB] [mobile=true]` | a smaller PDF (pictures downsampled); a .pdf OUT only, and not with `split` (compress in one job, split in the next) |
| `dpi N`, `quality N` | for .png/.jpg/.tif output (`quality`: .jpg); refused for other endings |
| `step TOOL key=value` | any PdfCraft tool (`commands WORD`, `params TOOL`); `doc=` is filled in; lists as `pages=1,3-5` or `[1,3]` |

Not allowed as steps: tools that save or open files (doc_save, doc_split, doc_optimize,
doc_export_*, sign_document, ocr_dictionary, accessibility_review_html, `ocr_recognize out=`...),
any step whose name, description or path settings say it writes a file, and command_run /
command_batch (they run other tools unchecked): OUT's ending and the plan words do that. A file a
step reads (`step page_insert_file path=extra.pdf`) is an input: no output may replace it.
`step doc_protect open_password=PW ...` counts as a password line (split parts get it, OUT is read
back with it). Passwords are used exactly as written (`password=1.50` stays 1.50) and never shown in
messages.
