<!-- upstream: midasmatterhorn/artcraft-skills@3d9d6302cac836ad379337ae9ba7afe9cbdac01a pdfcraft/ -->
<!-- app: PdfCraft 0.23.2 (1955e5635) -->
# pdfcraft-lite gotchas (met in testing, PdfCraft 0.23.2)

1. **Scans have no text.** `redact`, `highlight` and `replace` find nothing on a picture
   page, and the redaction audit still says clean while the picture shows the words. Put an
   `ocr` line above them (the tool warns when picture pages meet such a line).
2. **OCR splits some words**: an email came out `ann @example.com`, so `redact
   pattern=email` matched nothing on the scan. Redact the exact words too, and check with
   `text OUT`. OCR is English only with the Flatpak (`ocrs`; Tesseract isn't in it; other installs untested).
3. **A redaction that matches nothing is an error** in PdfCraft: `nothing matched, so nothing
   was marked`. The tool checks the words against the document's text before running.
4. **Highlights are per page** in PdfCraft (`"Quarterly" was not found on page 2`); the
   `highlight` word finds the pages first and marks every match on them.
5. **Word/Excel/PowerPoint need LibreOffice**, which the Flatpak lacks (another install may use the
   computer's, untested): `opening Word, Excel and PowerPoint files needs LibreOffice, which isn't
   installed (get it free from libreoffice.org)`.
6. **Pictures come in at 72 dpi**: a 1275-pixel scan became a 1275-point (17.7 inch) page.
   Use `fit=a4`/`fit=letter` (or `dpi=`) on the open/add line.
7. **Page numbers are drawn when their line runs.** A footer `Page 1 of 3` stayed `of 3`
   after pages were added later. Put `numbers`, `bates` and `{page}` footers below the page
   changes (the tool warns).
8. **PDF/A from simple PDFs is declared, not compliant**: `The font Helvetica isn't
   embedded` can't be fixed by PdfCraft. The save line says so.
9. **A digital ID's password needs 8+ characters**: `the password must have at least 8 characters`.
10. **Typed signatures take no size**: `font_size is only for type text or date`. They fit in
    150x32 points.
11. **Copy-protected PDFs hide their text**: `the document's security settings don't allow
    copying text and images; open it with the owner password to make this change`. Use
    `text FILE --password OWNER`.
12. **A PDF opened with its password stays encrypted** when saved; add `unlock` to remove it.
    `unlock` needs the password on the open line (or `--password` for edit).
13. **`pdfcraft-cli run --script -` doesn't read stdin** (`-: No such file or directory`), and a
    static script can't use ids made on the way, so the tool drives `pdfcraft-cli mcp` instead.
14. **The live window can't run PdfCraft's tools**: its control channel has only `ui.*`
    methods (menus, open, screenshot). `show PLAN` therefore does the plan headless and opens
    the result in the window. A screenshot right after opening a file timed out: `no frame
    was presented within 8 s`.
15. **`compress` only shrinks pictures above the ppi it aims at**: a 72 ppi scan stayed the
    same size (`compress found nothing to make smaller`); a 150 ppi one went 22 KB -> 10 KB.
16. **PdfCraft replaces existing outputs** (never its inputs); the tool refuses an existing OUT
    unless `--replace`. Several outputs (pages as pictures, split) are OUT-1, OUT-2...: every name
    is checked before the first is saved (a left-over part-2.pdf once let part-1.pdf through, then
    blocked the retry), and none may be an input, even with `--replace` (`edit doc-1.pdf doc.pdf
    "split every=1"` once overwrote doc-1.pdf; so did a picture OUT named like `watermark image=`).
17. **The open and owner passwords must differ**: PdfCraft refused `password hunter22
    owner=hunter22` (`the open password and the permissions password must be different`);
    the tool now says so before running. Pick a second password and tell the user both.
18. **PdfCraft's split writes the parts without the password**, from a `password` line and from
    a protected IN alike: the parts opened with no password. The tool protects each part again and
    checks it won't open without the password before saving; a protected IN with no `unlock` +
    `password` lines is refused (its owner restrictions can't be copied).
19. **Redaction leaves bookmark titles, comments and attachments alone**: after `redact Ann
    Example` the page and the document title were clean, but the bookmark `Ann Example notes`, a
    note's text and an attachment named `Ann Example.txt` still held the name (PdfCraft's
    `still_holding`), and the audit said clean. The tool now puts `[redacted]` in bookmark titles,
    comments, text fields and metadata, and the audit WARNS about what can't change (attachment
    names: add `sanitize attachments`).
20. **Some PdfCraft tools write files their descriptions hide**: `step ocr_dictionary path=...
    add=[...]` wrote a dictionary file and `step command_run id=export.text params={...}` wrote a
    .txt, both from an edit job. Such steps are refused now; OUT is the only file a job writes.
