# Parser notes

- `src/parse_house_ptr.py` reads House periodic transaction report PDFs.
- Known limit: rows with no owner code (blank = the filer, probably "Self") keep the previous row's notes in the asset name. Needs line-level extraction to fix.
- Capital-gains checkboxes are not in the extracted text; the column is blank.
- Tested on Filing ID 20034133 (tests/fixtures/ptr_20034133.txt): 4 of 5 rows correct.
