"""Extract Stage 3 STE learning outcomes by page position. Candidates only: a person checks them against print."""
import json, re, sys
import pdfplumber

PAGES = range(21, 27)  # 0-based page indices of the six strand tables (printed pages 20 to 25)
COMP = r"(?:AC|AL|CL|C|DL|M|W|SG|FG|CT|FD|S)"
TAIL = re.compile(rf"\s((?:{COMP})(?:,\s?(?:{COMP}))*)\s*$")

def lines_in_column(page, stage_word):
    allw = page.extract_words()
    heads = [w for i, w in enumerate(allw[:-1]) if w["text"] == stage_word and allw[i+1]["text"] in ("3", "4")]
    x3 = next(w["x0"] for i, w in enumerate(allw[:-1]) if w["text"] == stage_word and allw[i+1]["text"] == "3")
    x4 = next(w["x0"] for i, w in enumerate(allw[:-1]) if w["text"] == stage_word and allw[i+1]["text"] == "4")
    # the italic lead-in line ends with "to:" / "ann:"; outcomes start below it
    lead = max(w["top"] for w in allw if w["text"] in ("to:", "ann:") and w["top"] < 300)
    foot = min([w["top"] for w in allw if w["text"] == "=" and w["top"] > 300] + [page.height])
    words = [w for w in allw if x3 - 6 <= w["x0"] < x4 - 6 and lead + 4 < w["top"] < foot - 4]
    rows = {}
    for w in words:
        key = round(w["top"] / 3)
        rows.setdefault(key, []).append(w)
    out = []
    for k in sorted(rows):
        ws = sorted(rows[k], key=lambda w: w["x0"])
        out.append((ws[0]["top"], " ".join(w["text"] for w in ws)))
    return out

def outcomes(path, header_skip, stage_word):
    res = []
    with pdfplumber.open(path) as pdf:
        for idx in PAGES:
            page = pdf.pages[idx]
            title = page.extract_text().splitlines()[0]
            strand = title.split(":", 1)[1].strip()
            buf = ""
            for top, ln in lines_in_column(page, stage_word):
                if any(ln.startswith(h) for h in header_skip):
                    continue
                buf = (buf + ln) if buf.endswith(("/", "-")) else (buf + " " + ln).strip()
                m = TAIL.search(buf)
                if m:
                    res.append({"strand": strand, "text": buf[:m.start()].strip(),
                                "competencies": [c.strip() for c in m.group(1).split(",")],
                                "printed_page": int(page.extract_text().strip().split()[-1])})
                    buf = ""
            if buf:
                res.append({"strand": strand, "text": buf, "competencies": [], "printed_page": None, "UNTERMINATED": True})
    return res

# usage: python tools/extract_ste_stage3.py <english.pdf> <irish.pdf> <out.json>
en = outcomes(sys.argv[1], [], "Stage")
ga = outcomes(sys.argv[2], [], "Céim")
print(len(en), len(ga))
for a, b in zip(en, ga):
    print(a["strand"], "|", a["competencies"], b["competencies"], a["printed_page"], b["printed_page"])
    print("  EN:", a["text"]); print("  GA:", b["text"])
json.dump({"en": en, "ga": ga}, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
