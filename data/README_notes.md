# Parser notes

- `src/parse_house_ptr.py` reads House periodic transaction report PDFs line by line.
- Owner-less rows are assumed to be "Self" (the filer). This is an inference from the blank owner column, not confirmed against the Clerk's owner codes.
- Capital-gains checkboxes are not in the extracted text; the column is blank.
- Tested on the text of Filing ID 20034133 (tests/fixtures/ptr_20034133.txt): all 5 rows parse correctly. The fixture was copied from the Read tool's output, not from pdfplumber, so the workflow's first run is the real test.
- Parser now reads pdfplumber's output directly (tests/fixtures/ptr_20034133_pdfplumber.txt): all 5 rows correct. pdfplumber pads spaces with NUL characters, which the parser strips.
- Only one real report has been tested; the other 523 may have different layouts.
