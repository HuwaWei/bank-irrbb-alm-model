"""Build report/alco_memo.pdf from report/alco_memo.md: pandoc (markdown -> HTML) then WeasyPrint (A4).

Usage: python scripts/memo_pdf.py report/alco_memo.md report/alco_memo.pdf
Needs pandoc and `pip install weasyprint`. Layout: report/memo_print.css.
"""
import pathlib
import re
import subprocess
import sys

import weasyprint

TITLE_1 = "IRRBB position and proposed SGD structural hedge"
TITLE_2 = "Hedge alternatives and execution risks"
PAGE_2_FROM = "### 5. Alternatives considered"


def to_html(text: str) -> str:
    return subprocess.run(["pandoc", "-f", "markdown", "-t", "html", "--mathml"],
                          input=text, capture_output=True, text=True, check=True).stdout


def main(src: str, out: str) -> None:
    src_p = pathlib.Path(src)
    lines = src_p.read_text().split("\n")
    head = "\n".join(lines[:4])
    if not lines[0].startswith("**To:**") or not lines[3].startswith("**Subject:**"):
        raise SystemExit("memo must open with the To / Prepared by / Valuation date / Subject lines")
    revised = re.search(r"\*\*Revised:\*\* (\d{1,2}) (\w+) (\d{4})", head)
    valued = re.search(r"\*\*Valuation date:\*\* (\d{1,2}) (\w+) (\d{4})", head)
    rev = f"HUWA JIA WEI   /   {revised[1]} {revised[2][:3].upper()} {revised[3]} REVISION"
    sub = (f"{valued[1]} {valued[2][:3]} {valued[3]} &nbsp;&nbsp;•&nbsp;&nbsp; Asset &amp; Liability Committee"
           " &nbsp;&nbsp;•&nbsp;&nbsp; Illustrative Singapore banking group")
    body = "\n".join(lines[5:])
    cut = body.index(PAGE_2_FROM)
    html = f"""<html><head><meta charset='utf-8'></head><body>
<div class='rev'>{rev}</div>
<div class='hl'>INTEREST RATE RISK &nbsp;&nbsp;/&nbsp;&nbsp; ALCO DECISION</div>
<div class='title'>{TITLE_1}</div><div class='sub'>{sub}</div>
{to_html(body[:cut])}
<div class='p2'><div class='title'>{TITLE_2}</div><div class='sub'>{sub}</div></div>
{to_html(body[cut:])}</body></html>"""
    css = weasyprint.CSS(str(src_p.parent / "memo_print.css"))
    doc = weasyprint.HTML(string=html, base_url=str(src_p.parent)).render(stylesheets=[css])
    doc.write_pdf(out)
    print(f"{out}: {len(doc.pages)} pages")


if __name__ == "__main__":
    main(*sys.argv[1:3])
