#!/usr/bin/env python3
"""Append judgment suggestions (rule ids MAN-01, BRD-07 and so on) to a design review workbook and refresh its Summary.

Usage:
    python append_suggestions.py "<report>.xlsx" suggestions.json

suggestions.json is a list of objects with these keys:
    file, page, widget, category, rule, priority (High/Medium/Low), found, change, guideline, path (optional)
`category` is one of the report's categories, or "Brand" for brand findings (kept out of the main score).
Existing rows are never changed or removed; the Summary counts and scores are recomputed from the Suggestions sheet.
"""
import json, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assess_lvdash as A
from openpyxl import load_workbook
from openpyxl.styles import Alignment, PatternFill

SEV_FILL = {"High": "F8D7C4", "Medium": "FFF2CC", "Low": "EAF7FB"}
NEEDED = ("file", "page", "widget", "category", "rule", "priority", "found", "change", "guideline")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    xlsx, src = sys.argv[1], sys.argv[2]
    new = json.loads(Path(src).read_text(encoding="utf-8"))
    if not isinstance(new, list):
        sys.exit("suggestions.json must be a list")
    for i, r in enumerate(new):
        missing = [k for k in NEEDED if not isinstance(r.get(k), str) or not r[k].strip()]
        if missing or r["priority"] not in A.SEV_ORDER:
            sys.exit(f"Suggestion {i + 1}: missing {missing or ''} or priority is not High/Medium/Low")
    wb = load_workbook(xlsx)
    ws = wb["Suggestions"]
    known = {c.value for c in wb["Summary"]["A"][1:]}
    unknown = sorted({r["file"] for r in new} - known)
    if unknown:
        print("Warning: not a file in the Summary sheet (written exactly as it appears there?), so its counts are not updated: " + "; ".join(unknown))
    for r in new:
        A.put(ws, [r["file"], r["page"], r["widget"], r["category"], r["rule"], r["priority"], r["found"], r["change"], r["guideline"],
                   r.get("path", ""), "To consider"])
        for c in ws[ws.max_row]:
            c.alignment = Alignment(vertical="top", wrap_text=True)
        ws.cell(ws.max_row, 6).fill = PatternFill("solid", fgColor=SEV_FILL[r["priority"]])
    ws.auto_filter.ref = ws.dimensions
    per = defaultdict(list)
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0]:
            per[row[0]].append(dict(category=row[3], severity=row[5]))
    sm = wb["Summary"]
    head = [c.value for c in sm[1]]
    col = {h: i + 1 for i, h in enumerate(head)}
    for row in range(2, sm.max_row + 1):
        f = sm.cell(row, 1).value
        st = A.summary_stats(per.get(f, []))
        sm.cell(row, col["Score (0-100)"], st["score"])
        for k, h in (("high", "High"), ("medium", "Medium"), ("low", "Low"), ("total", "Total suggestions")):
            sm.cell(row, col[h], st[k])
        for c, n in zip(A.CATEGORIES, st["cats"]):
            sm.cell(row, col[c], n)
        if "Brand score (0-100)" in col:
            used = st["brand_total"] or isinstance(sm.cell(row, col["Brand score (0-100)"]).value, (int, float))
            sm.cell(row, col["Brand score (0-100)"], st["brand_score"] if used else "Not checked")
            sm.cell(row, col["Brand suggestions"], st["brand_total"] if used else "Not checked")
    wb.save(xlsx)
    print(f"Added {len(new)} suggestion(s) to {xlsx} and refreshed the Summary.")


if __name__ == "__main__":
    main()
