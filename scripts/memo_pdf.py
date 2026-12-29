"""Build report/alco_memo.pdf from report/alco_memo.md: pandoc (markdown -> HTML), then headless Chrome (A4).

Usage: python scripts/memo_pdf.py report/alco_memo.md report/alco_memo.pdf
Needs pandoc, Chrome or Chromium 131+ (set CHROME if it is not found) and `pip install pypdf`.
Layout: report/memo_print.css.
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from pypdf import PdfReader, PdfWriter

TITLE = "IRRBB position and proposed SGD structural hedge"
AUTHOR = "Huwa Jia Wei"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def chrome() -> str:
    names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
    found = os.environ.get("CHROME") or next((p for p in map(shutil.which, names) if p), None)
    if not found and pathlib.Path(MAC_CHROME).exists():
        found = MAC_CHROME
    if not found:
        raise SystemExit("Chrome or Chromium not found. Set CHROME to its path.")
    return found


def to_html(text: str) -> str:
    return subprocess.run(["pandoc", "-f", "markdown", "-t", "html", "--mathml"],
                          input=text, capture_output=True, text=True, check=True).stdout


def build_html(src: pathlib.Path) -> str:
    lines = src.read_text(encoding="utf-8").split("\n")
    head = "\n".join(lines[:4])
    if not lines[0].startswith("**To:**") or not lines[3].startswith("**Subject:**"):
        raise SystemExit("memo must open with the To / Prepared by / Valuation date / Subject lines")
    revised = re.search(r"\*\*Revised:\*\* (\d{1,2} \w+ \d{4})", head)[1]
    valued = re.search(r"\*\*Valuation date:\*\* (\d{1,2} \w+ \d{4})", head)[1]
    css = (src.parent / "memo_print.css").read_text(encoding="utf-8").replace("REVISED", revised)
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{TITLE}</title>
<base href="{src.parent.resolve().as_uri()}/"><style>{css}</style></head><body>
<h1>{TITLE}</h1>
<p class="sub">To: Asset &amp; Liability Committee. Prepared by {AUTHOR}. Valued {valued}.
Decision required.</p>
{to_html(chr(10).join(lines[5:]))}</body></html>"""


def main(src: str, out: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        page, raw = pathlib.Path(tmp, "memo.html"), pathlib.Path(tmp, "memo.pdf")
        page.write_text(build_html(pathlib.Path(src)), encoding="utf-8")
        subprocess.run([chrome(), "--headless=new", "--disable-gpu", f"--user-data-dir={tmp}/profile",
                        "--no-pdf-header-footer", f"--print-to-pdf={raw}", page.as_uri()],
                       check=True, capture_output=True, timeout=120)
        w = PdfWriter(clone_from=PdfReader(raw))
        w.add_metadata({"/Title": TITLE, "/Author": AUTHOR, "/Subject": "ALCO memo on an illustrative bank"})
        w.write(out)
        print(f"{out}: {len(w.pages)} pages")


if __name__ == "__main__":
    main(*sys.argv[1:3])
