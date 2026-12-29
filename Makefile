# One command: `make all` -> tests, then model run (tables + figures).
# `make pdf` rebuilds the memo PDF (needs pandoc, Chrome and `pip install pypdf`).
PY ?= python3
export PYTHONPATH := src

.PHONY: all test run pdf pdf-chromium clean

all: test run

test:
	$(PY) -m pytest -q

run:
	$(PY) -m irrbb.run

# Memo PDF: pandoc (markdown -> HTML) then headless Chrome, laid out by report/memo_print.css.
pdf:
	$(PY) scripts/memo_pdf.py report/alco_memo.md report/alco_memo.pdf

# Older plain layout: pandoc then Playwright's Chromium (needs Node.js).
pdf-chromium:
	pandoc report/alco_memo.md -s --mathml --metadata title="ALCO memo" -c memo.css -o report/alco_memo.html
	node scripts/html_to_pdf.js report/alco_memo.html report/alco_memo.pdf

clean:
	rm -rf outputs/*.csv outputs/*.md outputs/*.json report/figures/*.png report/alco_memo.html
