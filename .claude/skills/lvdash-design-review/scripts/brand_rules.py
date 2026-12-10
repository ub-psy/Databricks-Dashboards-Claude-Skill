#!/usr/bin/env python3
"""Brand rules for the lvdash skills: status, text extraction, review, approval and checks.

Brand documents (PDF, DOCX, Markdown, text, HTML) go in an optional `branding/` folder. Claude reads them once and
writes a readable draft, `branding/brand-rules.draft.md`, in a fixed Markdown template (references/branding.md). A
person reads, edits and approves that Markdown. Approving it builds `brand-rules.json` from it; only that approved file
is ever used to check dashboards, so the same dashboard and the same approved rules give the same report.

Commands:
    status [folder]          which state the branding folder is in, and the next step (default folder: branding)
    text [folder] [-o file]  the documents as plain text, with page markers, for reading and extraction
    validate file            check a rules file (.md or .json) against the template and schema (exit 1 on errors)
    stamp draft.md           record the documents' hash in the draft so it can be matched to them
    approve file.md [--by NAME]  validate, build brand-rules.json, keep the approved Markdown as brand-rules.md
    render file.json [-o f]  write a rules JSON file as Markdown (to convert an older draft)
    diff old new             what changed between two rules files, .md or .json (review a re-extraction)

Standard library only.
"""
import argparse, colorsys, datetime, getpass, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

SCHEMA_VERSION = 1
RULES_NAME, RULES_MD, DRAFT_MD = "brand-rules.json", "brand-rules.md", "brand-rules.draft.md"
OWN_FILES = {RULES_NAME, RULES_MD, DRAFT_MD}   # the rules files are not brand documents
DOC_EXT = {".pdf", ".docx", ".md", ".markdown", ".txt", ".html", ".htm"}
ROLES = {"primary", "secondary", "neutral", "accent", "positive", "negative", "warning"}
APPLIES = {"dashboard", "page", "image"}
TOP_ORDER = ["schema_version", "brand_name", "approval", "sources", "sources_sha256", "tolerance", "contrast", "colors",
             "unresolved_colors", "color_meanings", "dataviz", "fonts", "title_case", "title_case_source", "terms",
             "voice", "manual", "notes"]
GENERIC_FONTS = {"sans-serif", "serif", "monospace", "system-ui", "inherit", "initial", "unset", "cursive", "fantasy",
                 "-apple-system", "blinkmacsystemfont", "ui-sans-serif"}
DEFAULT_TOLERANCE = {"hue_degrees": 8, "saturation_points": 25, "lightness_points": 25}
HEX6 = re.compile(r"^#[0-9A-Fa-f]{6}$")


# ---------- colors ----------
def hex_norm(h):
    """'#abc' or '#aabbcc' -> '#AABBCC'; None when it is not a hex color."""
    if not isinstance(h, str):
        return None
    h = h.strip()
    if re.fullmatch(r"#[0-9A-Fa-f]{3}", h):
        h = "#" + "".join(c * 2 for c in h[1:])
    return h.upper() if HEX6.match(h) else None


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def hls(h):
    hh, l, s = colorsys.rgb_to_hls(*rgb(h))
    return hh * 360, l, s


def luminance(h):
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = map(f, rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b="#FFFFFF"):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def distance(a, b):
    return sum((x - y) ** 2 for x, y in zip(rgb(a), rgb(b))) ** 0.5


def hue_gap(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


# ---------- documents and state ----------
def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_documents(folder):
    """(documents, skipped): supported brand documents with their hashes, and files that cannot be read."""
    docs, skipped = [], []
    for p in sorted(Path(folder).rglob("*")):
        if not p.is_file() or p.name.startswith(".") or p.name in OWN_FILES:
            continue
        rel = p.relative_to(folder).as_posix()
        if p.suffix.lower() in DOC_EXT:
            docs.append({"file": rel, "sha256": sha256_file(p)})
        else:
            skipped.append(rel)
    return docs, skipped


def combined_hash(docs):
    h = hashlib.sha256()
    for d in sorted(docs, key=lambda d: d["file"]):
        h.update(f"{d['file']}:{d['sha256']}\n".encode())
    return h.hexdigest()


def content_hash(rules):
    """Hash of everything a person approves: the rules, not the approval record or the document hashes."""
    body = {k: v for k, v in rules.items() if k not in ("approval", "sources", "sources_sha256")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def load_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8-sig")), None
    except (OSError, ValueError) as e:
        return None, f"{Path(p).name}: {e}"


def write_rules(rules, path):
    ordered = {k: rules[k] for k in TOP_ORDER if k in rules}
    ordered.update({k: v for k, v in rules.items() if k not in ordered})
    Path(path).write_text(json.dumps(ordered, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------- the Markdown template ----------
MARKER = re.compile(r"^<!--\s*lvdash-brand-rules\s+v(\d+)(?:\s+sources_sha256=([0-9a-f]{64}))?\s*-->$")
TABLES = {
    "Settings": ["Setting", "Value"],
    "Colors": ["Name", "Hex", "Role", "Pantone", "CMYK", "Source"],
    "Colors without a usable hex": ["Name", "Reason", "Source"],
    "Color meanings": ["Meaning", "Hex", "Applies to", "Source"],
    "Avoid color pairs": ["Foreground", "Background", "Note", "Source"],
    "Fonts/Approved": ["Name", "Family", "Use", "Source"],
    "Fonts/Forbidden": ["Name", "Reason", "Source"],
    "Terms": ["Kind", "Text", "Use instead", "Source"],
    "Voice": ["Rule", "Source"],
    "Manual checks": ["Topic", "Check", "Applies to", "Source"],
}
LISTS = {"Chart colors", "Notes"}
SECTIONS = ["Settings", "Colors", "Colors without a usable hex", "Color meanings", "Avoid color pairs", "Chart colors", "Fonts",
            "Terms", "Voice", "Manual checks", "Notes"]
SETTINGS = [  # label, path in the rules, kind
    ("Tint tolerance: hue (degrees)", ("tolerance", "hue_degrees"), "num"),
    ("Tint tolerance: saturation (points)", ("tolerance", "saturation_points"), "num"),
    ("Tint tolerance: lightness (points)", ("tolerance", "lightness_points"), "num"),
    ("Tint tolerance: where it applies", ("tolerance", "policy"), "str"),
    ("Tint tolerance: assumed, not from the documents", ("tolerance", "assumed"), "yesno"),
    ("Minimum contrast: chart marks (ratio)", ("contrast", "min_graphic_ratio"), "num"),
    ("Minimum contrast: text (ratio)", ("contrast", "min_text_ratio"), "num"),
    ("Title case", ("title_case",), "case"),
    ("Title case: source", ("title_case_source",), "str"),
    ("Chart color notes", ("dataviz", "notes"), "str"),
]


def _cells(line):
    row = line.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]


def _setting_value(kind, raw):
    if kind == "num":
        try:
            v = float(raw)
        except ValueError:
            raise ValueError(f"{raw!r} is not a number")
        return v if "." in raw else int(v)
    if kind == "yesno":
        if raw.lower() in ("yes", "true"):
            return True
        if raw.lower() in ("no", "false", ""):
            return False
        raise ValueError(f"{raw!r} must be yes or no")
    if kind == "case":
        if raw.lower() in ("title", "sentence"):
            return raw.lower()
        if raw.lower() in ("none", ""):
            return None
        raise ValueError(f"{raw!r} must be title, sentence or none")
    return raw


def parse_md(text):
    """(rules, errors) from the Markdown template. Strict: anything it cannot place is an error with a line number,
    never silently skipped. Blank lines, blockquotes (> ...), HTML comments and `_None_` are ignored."""
    errors, rows, lists = [], {k: [] for k in TABLES}, {k: [] for k in LISTS}
    rules = {"schema_version": SCHEMA_VERSION, "brand_name": "", "approval": {"status": "draft"}, "sources": [], "sources_sha256": "",
             "tolerance": {**DEFAULT_TOLERANCE, "assumed": False}, "contrast": {"min_text_ratio": 4.5, "min_graphic_ratio": 3.0, "avoid_pairs": []},
             "title_case": None}
    title, seen, cur, header, sep, in_fonts = False, set(), None, False, False, False
    for n, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s == "_None_" or s.startswith(">"):
            continue
        if s.startswith("<!--"):
            m = MARKER.match(s)
            if m:
                if m.group(1) != str(SCHEMA_VERSION):
                    errors.append(f"line {n}: template version v{m.group(1)} is not supported (this tool reads v{SCHEMA_VERSION})")
                rules["sources_sha256"] = m.group(2) or ""
            elif not s.endswith("-->"):
                errors.append(f"line {n}: multi-line HTML comments are not supported")
            continue
        if s.startswith("#"):
            m = re.match(r"^(#{1,3})\s+(.*?)\s*$", s)
            header = sep = False
            if not m:
                errors.append(f"line {n}: a heading needs a space after the #: {s[:60]!r}")
                cur = None
                continue
            level, name = len(m.group(1)), m.group(2)
            if level == 1:
                t = re.match(r"^Brand rules:\s*(.+)$", name)
                if not t or title:
                    errors.append(f"line {n}: the title must appear once, as '# Brand rules: <brand name>'")
                else:
                    title, rules["brand_name"] = True, t.group(1).strip()
                cur = None
            elif level == 2 and name in SECTIONS:
                if name in seen:
                    errors.append(f"line {n}: section '{name}' appears twice")
                seen.add(name)
                in_fonts = name == "Fonts"
                cur = None if in_fonts else name
            elif level == 3 and in_fonts and name in ("Approved", "Forbidden"):
                cur = "Fonts/" + name
            else:
                errors.append(f"line {n}: unknown heading '{s}'. Sections are: " + ", ".join(SECTIONS))
                cur = None
            continue
        if cur is None:
            errors.append(f"line {n}: text outside any section: {s[:60]!r}")
        elif cur in TABLES:
            if not s.startswith("|"):
                errors.append(f"line {n}: expected a table row in '{cur}', found: {s[:60]!r}")
                continue
            cells = _cells(s)
            if not header:
                want = TABLES[cur]
                if [c.lower() for c in cells] != [c.lower() for c in want]:
                    errors.append(f"line {n}: the '{cur}' table needs the columns: " + " | ".join(want))
                header = True
            elif not sep:
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    errors.append(f"line {n}: the row under the table header must be a separator such as |---|---|")
                sep = True
            elif len(cells) != len(TABLES[cur]):
                errors.append(f"line {n}: {len(cells)} cell(s) but '{cur}' has {len(TABLES[cur])} columns (write a literal | as \\|)")
            else:
                rows[cur].append((n, cells))
        else:
            m = re.match(r"^(?:[-*]|\d+\.)\s+(.*)$", s)
            if m:
                lists[cur].append((n, m.group(1).strip()))
            else:
                errors.append(f"line {n}: expected a list item (- ...) in '{cur}', found: {s[:60]!r}")
    if not title:
        errors.append("line 1: the title '# Brand rules: <brand name>' is missing")

    labels = {lab: (path, kind) for lab, path, kind in SETTINGS}
    for n, (lab, val) in rows["Settings"]:
        if lab not in labels:
            errors.append(f"line {n}: unknown setting '{lab}'")
            continue
        path, kind = labels[lab]
        try:
            v = _setting_value(kind, val)
        except ValueError as e:
            errors.append(f"line {n}: {lab}: {e}")
            continue
        d = rules
        for k in path[:-1]:
            d = d.setdefault(k, {})
        if v == "" and kind == "str":
            d.pop(path[-1], None)
        else:
            d[path[-1]] = v
    opt = lambda d, k, v: d.update({k: v}) if v else None
    colors = []
    for n, (name, hx, role, pan, cmyk, src) in rows["Colors"]:
        c = {"name": name, "hex": hex_norm(hx) or hx, "role": role.lower(), "source": src}
        opt(c, "pantone", pan), opt(c, "cmyk", cmyk)
        colors.append(c)
    rules["colors"] = colors
    rules["unresolved_colors"] = [{"name": a, "reason": b, "source": c} for _, (a, b, c) in rows["Colors without a usable hex"]]
    rules["color_meanings"] = [{"meaning": a, "hex": hex_norm(b) or b, "match": [x.strip() for x in c.split(",") if x.strip()], "source": d}
                               for _, (a, b, c, d) in rows["Color meanings"]]
    rules["contrast"]["avoid_pairs"] = [dict({"foreground": hex_norm(a) or a, "background": hex_norm(b) or b, "source": d}, **({"note": c} if c else {}))
                                         for _, (a, b, c, d) in rows["Avoid color pairs"]]
    chart = []
    for n, item in lists["Chart colors"]:
        tok = item.split()[0] if item.split() else ""
        if not hex_norm(tok):
            errors.append(f"line {n}: a chart color must start with a hex value such as #0099CC, found {item[:40]!r}")
        else:
            chart.append(hex_norm(tok))
    if chart:
        rules.setdefault("dataviz", {})["chart_colors"] = chart
    if rules.get("dataviz"):
        rules["dataviz"] = {"chart_colors": rules["dataviz"].get("chart_colors", []), **({"notes": rules["dataviz"]["notes"]} if rules["dataviz"].get("notes") else {})}
    rules["fonts"] = {"approved": [{"name": a, "family": b, "use": c, "source": d} for _, (a, b, c, d) in rows["Fonts/Approved"]],
                      "forbidden": [{"name": a, "reason": b, "source": c} for _, (a, b, c) in rows["Fonts/Forbidden"]]}
    terms = []
    for i, (n, (kind, text_, use, src)) in enumerate(rows["Terms"], 1):
        if kind.lower() not in ("preferred", "avoid"):
            errors.append(f"line {n}: a term's Kind must be Preferred or Avoid, found {kind!r}")
        t = {"id": f"T{i}", "kind": kind.lower(), "text": text_, "source": src}
        opt(t, "use_instead", use)
        terms.append(t)
    rules["terms"] = terms
    rules["voice"] = [{"id": f"V{i}", "rule": a, "source": b} for i, (_, (a, b)) in enumerate(rows["Voice"], 1)]
    rules["manual"] = [{"id": f"BRD-M{i}", "topic": a, "check": b, "applies": c.lower(), "source": d} for i, (_, (a, b, c, d)) in enumerate(rows["Manual checks"], 1)]
    rules["notes"] = [t for _, t in lists["Notes"]]
    return rules, errors


def _esc(v):
    return str(v if v is not None else "").replace("\n", " ").replace("|", "\\|")


def _table(cols, data):
    if not data:
        return ["_None_", ""]
    cells = [[_esc(c) for c in cols]] + [[_esc(c) for c in r] for r in data]
    w = [min(max(len(r[i]) for r in cells), 48) for i in range(len(cols))]     # long cells overflow rather than stretch every row
    fmt = lambda r: "| " + " | ".join(c.ljust(w[i]) for i, c in enumerate(r)) + " |"
    return [fmt(cells[0]), "| " + " | ".join("-" * x for x in w) + " |"] + [fmt(r) for r in cells[1:]] + [""]


def render_md(rules):
    """The Markdown template for a rules dict. Deterministic: the same rules always give the same text."""
    g = lambda d, *k: (d or {}).get(k[0]) if len(k) == 1 else g((d or {}).get(k[0]), *k[1:])
    out = [f"# Brand rules: {rules.get('brand_name', '')}", ""]
    h = rules.get("sources_sha256")
    out += [f"<!-- lvdash-brand-rules v{SCHEMA_VERSION}" + (f" sources_sha256={h}" if h else "") + " -->", ""]
    notes = []
    if g(rules, "tolerance", "assumed"):
        notes.append("The tint tolerance and contrast thresholds were not found in the documents; they are assumed defaults. Confirm or change them under Settings.")
    if rules.get("unresolved_colors"):
        notes.append(f"{len(rules['unresolved_colors'])} color(s) have no usable hex value (see 'Colors without a usable hex'). Supply a hex value or leave them out; rules that need them are not checked.")
    if not rules.get("title_case"):
        notes.append("No title case convention was set, so titles are not checked for case.")
    if not rules.get("color_meanings"):
        notes.append("No fixed color meanings were set, so the color-meaning check is off.")
    if not rules.get("terms"):
        notes.append("No preferred or avoided terms were set.")
    try:
        notes += ["Palette: " + n for n in Brand(rules).palette_notes()]
    except Exception:
        pass
    out += ["> **Review notes** (generated; ignored when this file is read)"] + [f"> - {n}" for n in notes]
    out += ["> - Every row needs a Source (a page or section). To add a rule, add a row; to remove one, delete its row.",
            f"> - When it is right, approve it: python3 brand_rules.py approve <this file>. Editing it after approval cancels the approval.", ""]
    val = lambda kind, v: ("yes" if v else "no") if kind == "yesno" else ("none" if v is None else v) if kind == "case" else ("" if v is None else v)
    out += ["## Settings", ""] + _table(TABLES["Settings"], [[lab, val(kind, g(rules, *path))] for lab, path, kind in SETTINGS])
    out += ["## Colors", ""] + _table(TABLES["Colors"], [[c.get("name"), c.get("hex"), c.get("role"), c.get("pantone"), c.get("cmyk"), c.get("source")] for c in rules.get("colors", [])])
    out += ["## Colors without a usable hex", ""] + _table(TABLES["Colors without a usable hex"], [[c.get("name"), c.get("reason"), c.get("source")] for c in rules.get("unresolved_colors", [])])
    out += ["## Color meanings", ""] + _table(TABLES["Color meanings"], [[m.get("meaning"), m.get("hex"), ", ".join(m.get("match", [])), m.get("source")] for m in rules.get("color_meanings", [])])
    out += ["## Avoid color pairs", ""] + _table(TABLES["Avoid color pairs"], [[p.get("foreground"), p.get("background"), p.get("note"), p.get("source")] for p in g(rules, "contrast", "avoid_pairs") or []])
    names = {c.get("hex"): c.get("name") for c in rules.get("colors", [])}
    chart = [f"- {x}" + (f"  {names[x]}" if x in names else "") for x in (g(rules, "dataviz", "chart_colors") or [])]
    out += ["## Chart colors", "", *(chart or ["_None_"]), ""]
    out += ["## Fonts", "", "### Approved", ""] + _table(TABLES["Fonts/Approved"], [[f.get("name"), f.get("family"), f.get("use"), f.get("source")] for f in g(rules, "fonts", "approved") or []])
    out += ["### Forbidden", ""] + _table(TABLES["Fonts/Forbidden"], [[f.get("name"), f.get("reason"), f.get("source")] for f in g(rules, "fonts", "forbidden") or []])
    out += ["## Terms", ""] + _table(TABLES["Terms"], [[t.get("kind", "").capitalize(), t.get("text"), t.get("use_instead"), t.get("source")] for t in rules.get("terms", [])])
    out += ["## Voice", ""] + _table(TABLES["Voice"], [[v.get("rule"), v.get("source")] for v in rules.get("voice", [])])
    out += ["## Manual checks", ""] + _table(TABLES["Manual checks"], [[m.get("topic"), m.get("check"), m.get("applies"), m.get("source")] for m in rules.get("manual", [])])
    out += ["## Notes", "", *([f"- {n}" for n in rules.get("notes", [])] or ["_None_"]), ""]
    return "\n".join(out)


def roundtrip_errors(rules):
    """Render the rules and read the text back: anything that does not survive is reported, so nothing is silently lost."""
    again, errs = parse_md(render_md(rules))
    if errs:
        return ["the rules do not survive being written as Markdown: " + errs[0]]
    keep = lambda r: {k: v for k, v in r.items() if k not in ("approval", "sources", "sources_sha256")}
    a, b = keep(rules), keep(again)
    if a != b:
        diff = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
        return ["the rules changed when written as Markdown and read back (" + ", ".join(diff) + "); check for unusual characters"]
    return []


def load_rules(path):
    """(rules, errors) from a .md template or a .json rules file."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8-sig")
    except OSError as e:
        return None, [f"{p.name}: {e}"]
    if p.suffix.lower() == ".md":
        return parse_md(text)
    try:
        return json.loads(text), []
    except ValueError as e:
        return None, [f"{p.name}: {e}"]


# ---------- state ----------
def state(folder):
    """Where the branding folder stands. 'usable' says whether approved rules can check dashboards."""
    folder = Path(folder)
    out = dict(state="no_branding_folder", usable=False, rules=None, folder=str(folder), documents=[], skipped=[], message="")
    if not folder.is_dir():
        out["message"] = f"No branding folder at {folder}; brand checks are off."
        return out
    docs, skipped = scan_documents(folder)
    out.update(documents=[d["file"] for d in docs], skipped=skipped)
    current = combined_hash(docs)
    jp, mp, dp = folder / RULES_NAME, folder / RULES_MD, folder / DRAFT_MD
    approved, err_a = load_json(jp) if jp.exists() else (None, None)
    draft_err, draft_matches = None, False
    if dp.exists():
        d, errs = parse_md(dp.read_text(encoding="utf-8-sig"))
        draft_err = errs[0] if errs else None
        draft_matches = not errs and bool(docs) and d.get("sources_sha256") == current
    if err_a:
        out.update(state="invalid", message=f"{RULES_NAME} cannot be read ({err_a}); brand checks are off.")
    elif approved:
        errors, _ = validate(approved)
        ap = approved.get("approval") if isinstance(approved.get("approval"), dict) else {}
        again = f"python3 brand_rules.py approve {mp if mp.exists() else dp}"
        if errors:
            out.update(state="invalid", message=f"{RULES_NAME} is not valid ({errors[0]}); brand checks are off.")
        elif ap.get("status") != "approved" or ap.get("content_sha256") != content_hash(approved):
            out.update(state="not_approved", message=f"{RULES_NAME} was changed after approval or never approved; brand checks are off. It is built from the Markdown: edit {RULES_MD}, then run: {again}")
        elif mp.exists() and ap.get("md_sha256") != sha256_file(mp):
            out.update(state="not_approved", message=f"{RULES_MD} was edited after approval; brand checks are off until you approve it again: {again}")
        elif docs and approved.get("sources_sha256") != current:
            out.update(state="stale", usable=True, rules=approved,
                       message="The brand documents changed since the rules were approved. The approved rules are still used. "
                               + (f"A new draft matches the changed documents: review it with brand_rules.py diff, then approve {DRAFT_MD}."
                                  if draft_matches else "Re-extract the rules into a new draft and review the changes."))
        else:
            out.update(state="ready", usable=True, rules=approved, message="Approved brand rules are in use.")
            if draft_err:
                out["message"] += f" A newer draft {DRAFT_MD} has a problem ({draft_err}); fix it before approving."
            elif dp.exists():
                out["message"] += f" A draft {DRAFT_MD} is also waiting for approval."
        if out["state"] == "stale" and draft_err:
            out["message"] += f" The draft {DRAFT_MD} has a problem ({draft_err})."
    elif draft_err:
        out.update(state="draft_invalid", message=f"{DRAFT_MD} cannot be read ({draft_err}); brand checks are off until it is fixed.")
    elif draft_matches:
        out.update(state="pending_approval", message=f"The draft {DRAFT_MD} is waiting for approval; brand checks are off until then.")
    elif docs:
        out.update(state="needs_extraction", message="Brand documents found but no approved rules: extract a draft (references/branding.md); brand checks are off until it is approved.")
    else:
        out.update(state="no_documents", message="The branding folder holds no supported brand documents (PDF, DOCX, Markdown, text, HTML); brand checks are off.")
    return out


# ---------- schema ----------
def validate(r):
    """(errors, warnings) for a rules dict. Errors make the file unusable; warnings are for the reviewer."""
    E, W = [], []
    if not isinstance(r, dict):
        return ["the file root must be an object"], W

    def need(obj, key, typ, where):
        v = obj.get(key) if isinstance(obj, dict) else None
        if not isinstance(v, typ) or (isinstance(v, str) and not v.strip()):
            E.append(f"{where}.{key} is missing or not a {typ.__name__}")
            return None
        return v

    if r.get("schema_version") != SCHEMA_VERSION:
        E.append(f"schema_version must be {SCHEMA_VERSION}")
    need(r, "brand_name", str, "root")
    ap = r.get("approval")
    if not isinstance(ap, dict) or ap.get("status") not in ("draft", "approved"):
        E.append("approval.status must be 'draft' or 'approved'")
    tol = {**DEFAULT_TOLERANCE, **(r.get("tolerance") or {})}
    for k, hi in (("hue_degrees", 60), ("saturation_points", 100), ("lightness_points", 100)):
        if not isinstance(tol.get(k), (int, float)) or not 0 <= tol[k] <= hi:
            E.append(f"tolerance.{k} must be a number from 0 to {hi}")
    ct = {"min_text_ratio": 4.5, "min_graphic_ratio": 3.0, **(r.get("contrast") or {})}
    for k in ("min_text_ratio", "min_graphic_ratio"):
        if not isinstance(ct.get(k), (int, float)) or not 1 <= ct[k] <= 21:
            E.append(f"contrast.{k} must be a number from 1 to 21")
    for i, p in enumerate(ct.get("avoid_pairs") or []):
        if not (isinstance(p, dict) and hex_norm(p.get("foreground")) and hex_norm(p.get("background"))):
            E.append(f"contrast.avoid_pairs[{i}] needs foreground and background hex colors")
    colors = r.get("colors")
    if not isinstance(colors, list) or not colors:
        E.append("colors must list at least one brand color")
        colors = []
    seen = set()
    for i, c in enumerate(colors):
        w = f"colors[{i}]"
        if not isinstance(c, dict):
            E.append(f"{w} must be an object")
            continue
        need(c, "name", str, w)
        h = hex_norm(c.get("hex"))
        if not h or c.get("hex") != h:
            E.append(f"{w}.hex must be a 6-digit upper-case hex such as #0099CC (got {c.get('hex')!r})")
        elif h in seen:
            E.append(f"{w}.hex {h} is listed twice")
        seen.add(h)
        if c.get("role") not in ROLES:
            E.append(f"{w}.role must be one of {sorted(ROLES)}")
        need(c, "source", str, w)
    for i, u in enumerate(r.get("unresolved_colors", [])):
        if not (isinstance(u, dict) and u.get("name") and u.get("reason") and u.get("source")):
            E.append(f"unresolved_colors[{i}] needs name, reason and source")
        else:
            W.append(f"Color '{u['name']}' has no usable hex value ({u['reason']}); rules that need it are not checked until you supply one.")
    for i, m in enumerate(r.get("color_meanings", [])):
        w = f"color_meanings[{i}]"
        if not (isinstance(m, dict) and m.get("meaning") and hex_norm(m.get("hex")) and isinstance(m.get("match"), list) and m["match"] and m.get("source")):
            E.append(f"{w} needs meaning, hex, a non-empty match list and source")
        elif hex_norm(m["hex"]) not in seen:
            E.append(f"{w}.hex {m['hex']} is not in colors")
    dv = r.get("dataviz") or {}
    for i, h in enumerate(dv.get("chart_colors") or []):
        if hex_norm(h) not in seen:
            E.append(f"dataviz.chart_colors[{i}] {h!r} is not in colors")
    fonts = r.get("fonts") or {}
    for key in ("approved", "forbidden"):
        for i, f in enumerate(fonts.get(key) or []):
            if not (isinstance(f, dict) and f.get("name") and f.get("source")):
                E.append(f"fonts.{key}[{i}] needs name and source")
    if r.get("title_case") not in (None, "title", "sentence"):
        E.append("title_case must be null, 'title' or 'sentence'")
    ids = set()
    for i, t in enumerate(r.get("terms", [])):
        w = f"terms[{i}]"
        if not (isinstance(t, dict) and t.get("id") and t.get("kind") in ("preferred", "avoid") and t.get("text") and t.get("source")):
            E.append(f"{w} needs id, kind ('preferred' or 'avoid'), text and source")
        elif t["id"] in ids:
            E.append(f"{w}.id {t['id']} is used twice")
        else:
            ids.add(t["id"])
    for i, v in enumerate(r.get("voice", [])):
        if not (isinstance(v, dict) and v.get("id") and v.get("rule") and v.get("source")):
            E.append(f"voice[{i}] needs id, rule and source")
    for i, m in enumerate(r.get("manual", [])):
        if not (isinstance(m, dict) and re.fullmatch(r"BRD-M\d+", str(m.get("id", ""))) and m.get("topic") and m.get("check")
                and m.get("applies") in APPLIES and m.get("source")):
            E.append(f"manual[{i}] needs id like BRD-M1, topic, check, applies ({sorted(APPLIES)}) and source")
    if not W and not E and not r.get("terms") and not r.get("voice"):
        W.append("No terminology or voice rules were extracted; confirm the documents have none.")
    return E, W


# ---------- the checker used by assess_lvdash.py and the verbiage skill ----------
class Brand:
    def __init__(self, rules, info=None):
        self.rules, self.info = rules, info or {}
        self.name = rules.get("brand_name", "")
        self.palette = [dict(c, rgb=rgb(c["hex"]), hls=hls(c["hex"])) for c in rules.get("colors", []) if hex_norm(c.get("hex"))]
        self.tol = {**DEFAULT_TOLERANCE, **(rules.get("tolerance") or {})}
        self.contrast = {"min_text_ratio": 4.5, "min_graphic_ratio": 3.0, "avoid_pairs": [], **(rules.get("contrast") or {})}
        self.terms = rules.get("terms", [])
        self.meanings = rules.get("color_meanings", [])
        self.approved_fonts = [f["name"] for f in (rules.get("fonts") or {}).get("approved", [])]
        self.forbidden_fonts = (rules.get("fonts") or {}).get("forbidden", [])
        self.title_case = rules.get("title_case")

    # colors
    def label(self, c):
        return f"{c['name']} {c['hex']}"

    def nearest(self, h):
        return min(self.palette, key=lambda c: distance(h, c["hex"]))

    def classify(self, h):
        """('exact' | 'tint' | 'neutral' | 'off', closest brand color). A tint keeps a brand hue within the tolerance;
        any low-saturation color counts as a tint of a brand gray, black or white."""
        h = hex_norm(h)
        if not h:
            return "off", None
        for c in self.palette:
            if c["hex"] == h:
                return "exact", c
        hh, l, s = hls(h)
        neutrals = [c for c in self.palette if c["hls"][2] <= 0.10]
        if s <= 0.10 and neutrals:
            return "neutral", min(neutrals, key=lambda c: distance(h, c["hex"]))
        best = None
        for c in self.palette:
            ch, cl, cs = c["hls"]
            if cs <= 0.10:
                continue
            if (hue_gap(hh, ch) <= self.tol["hue_degrees"] and abs(s - cs) * 100 <= self.tol["saturation_points"]
                    and abs(l - cl) * 100 <= self.tol["lightness_points"]):
                if best is None or distance(h, c["hex"]) < distance(h, best["hex"]):
                    best = c
        return ("tint", best) if best else ("off", self.nearest(h))

    def accessible_alternative(self, h, minimum=None):
        """The brand color closest in hue to h that keeps at least `minimum` contrast on white."""
        minimum = minimum or self.contrast["min_graphic_ratio"]
        hh = hls(h)[0]
        ok = [c for c in self.palette if contrast(c["hex"]) >= minimum and c["hls"][2] > 0.10]
        return min(ok, key=lambda c: (hue_gap(hh, c["hls"][0]), distance(h, c["hex"]))) if ok else None

    def meaning_for(self, value):
        v = str(value).strip().lower()
        for m in self.meanings:
            if any(v == str(x).strip().lower() for x in m["match"]):
                return m
        return None

    def palette_notes(self):
        """Facts about the palette itself that affect how it can be used, computed rather than quoted."""
        notes, ch = [], self.palette
        for c in ch:
            ratio = contrast(c["hex"])
            if c["hls"][2] > 0.10 and ratio < self.contrast["min_graphic_ratio"]:
                alt = self.accessible_alternative(c["hex"])
                notes.append(f"{self.label(c)} has {ratio:.1f}:1 contrast on white, below {self.contrast['min_graphic_ratio']:g}:1 for chart marks"
                             + (f"; {alt['name']} {alt['hex']} is the closest brand color in hue that passes." if alt else "."))
        reds = [c for c in ch if (c["hls"][0] <= 20 or c["hls"][0] >= 340) and c["hls"][2] > 0.35 and 0.25 < c["hls"][1] < 0.75]
        greens = [c for c in ch if 80 <= c["hls"][0] <= 160 and c["hls"][2] > 0.3 and 0.2 < c["hls"][1] < 0.75]
        for r_ in reds:
            for g_ in greens:
                notes.append(f"{self.label(r_)} and {self.label(g_)} are a red-or-orange and green pair that color-blind viewers cannot tell apart; "
                             "do not use them together without a second cue such as labels.")
        return notes

    # text
    def term_findings(self, text):
        """Avoid-phrases and wrong-case brand names found in display text: [(term, found, suggestion)]."""
        out = []
        for t in self.terms:
            pat = r"(?<!\w)" + r"\s+".join(re.escape(w) for w in t["text"].split()) + r"(?!\w)"
            for m in re.finditer(pat, text, re.I):
                if t["kind"] == "avoid":
                    out.append((t, m.group(0), t.get("use_instead", "")))
                elif m.group(0) != t["text"]:
                    out.append((t, m.group(0), t["text"]))
        return out

    def font_finding(self, family):
        """None when fine, else (kind, entry|None): 'forbidden' (named by the brand) or 'unlisted'."""
        f = family.strip().strip("'\"")
        if not f or f.lower() in GENERIC_FONTS:
            return None
        for x in self.forbidden_fonts:
            if x["name"].lower() == f.lower():
                return "forbidden", x
        if self.approved_fonts and f.lower() not in (a.lower() for a in self.approved_fonts):
            return "unlisted", None
        return None

    def manual_items(self):
        return self.rules.get("manual", [])

    def rule_status(self):
        """[(rule, status, reason)] so a rule that could not be checked is shown as such, never as a pass."""
        r = self.rules
        rows = [("BRD-01", "Checked", f"{len(self.palette)} brand colors; tints within {self.tol['hue_degrees']:g} degrees of hue are accepted. "
                                      "Only colors written into the dashboard file can be checked; widgets on the workspace theme are listed on 'Color coverage'.")]
        rows.append(("BRD-02", "Checked", f"Marks need {self.contrast['min_graphic_ratio']:g}:1 and text {self.contrast['min_text_ratio']:g}:1 contrast on white; "
                                          "where this conflicts with the brand palette, accessibility wins."))
        rows.append(("BRD-03", "Checked" if self.meanings else "Not checked",
                     f"{len(self.meanings)} color meaning(s) defined." if self.meanings else "The brand documents define no color meanings."))
        rows.append(("BRD-04", "Partly checked" if self.approved_fonts or self.forbidden_fonts else "Not checked",
                     "Fonts set in text boxes are checked; the dashboard theme font is not in the dashboard file (see the manual review rows)."
                     if self.approved_fonts or self.forbidden_fonts else "The brand documents name no fonts."))
        rows.append(("BRD-05", "Checked" if self.terms else "Not checked",
                     f"{len(self.terms)} term rule(s) applied to titles, labels, descriptions and text boxes." if self.terms else "The brand documents give no terminology rules."))
        rows.append(("BRD-06", "Checked" if self.title_case else "Not checked",
                     f"Titles must be in {self.title_case} case." if self.title_case else "The brand documents define no title case convention."))
        rows.append(("BRD-07", "Judgment" if r.get("voice") else "Not checked",
                     f"{len(r.get('voice', []))} voice rule(s), reviewed by Claude; the wording is fixed by lvdash-verbiage-fix." if r.get("voice") else "The brand documents define no voice."))
        return rows


def load_brand(path=None):
    """Brand for a branding folder or a rules file, plus its state. Brand is None unless approved rules can be used."""
    p = Path(path) if path else Path("branding")
    if p.is_file():
        rules, err = load_json(p)
        if err or not rules:
            return None, dict(state="invalid", usable=False, message=err or "empty", folder=str(p.parent), documents=[], skipped=[])
        errors, _ = validate(rules)
        ok = (not errors and isinstance(rules.get("approval"), dict) and rules["approval"].get("status") == "approved"
              and rules["approval"].get("content_sha256") == content_hash(rules))
        info = dict(state="ready" if ok else "not_approved", usable=ok, message="Approved brand rules are in use." if ok else "The rules file is not approved or not valid; brand checks are off.",
                    folder=str(p.parent), documents=[], skipped=[])
        return (Brand(rules, info) if ok else None), info
    info = state(p)
    return (Brand(info["rules"], info) if info["usable"] else None), info


# ---------- document text ----------
def doc_text(path):
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        try:
            raw = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        except (OSError, subprocess.CalledProcessError):
            try:
                from pypdf import PdfReader
                raw = "\f".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages)
            except ImportError:
                sys.exit(f"Cannot read {p.name}: install poppler (pdftotext) or run: python3 -m pip install pypdf")
        pages = raw.split("\f")
        return "\n".join(f"----- page {i} -----\n{t}" for i, t in enumerate(pages, 1) if t.strip())
    if ext == ".docx":
        with zipfile.ZipFile(p) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    return re.sub(r"<[^>]+>", " ", text) if ext in (".html", ".htm") else text


# ---------- commands ----------
def cmd_status(a):
    s = state(a.folder)
    f = Path(a.folder)
    print(f"STATE: {s['state']}")
    print(s["message"])
    if s["documents"]:
        print("Documents: " + ", ".join(s["documents"]))
    if s["skipped"]:
        print("Not readable (unsupported type): " + ", ".join(s["skipped"]))
    nxt = {"needs_extraction": f"python3 brand_rules.py text {f}   (read the documents, then write {f / DRAFT_MD})",
           "pending_approval": f"review {f / DRAFT_MD}, then: python3 brand_rules.py approve {f / DRAFT_MD}",
           "draft_invalid": f"python3 brand_rules.py validate {f / DRAFT_MD}   (it lists each problem with its line)"}.get(s["state"])
    if s["state"] == "stale":
        nxt = (f"python3 brand_rules.py diff {f / RULES_MD} {f / DRAFT_MD}, then approve the draft" if "matches" in s["message"]
               else f"python3 brand_rules.py text {f}   (read the changed documents, then write {f / DRAFT_MD})")
    if nxt:
        print("Next: " + nxt)


def cmd_text(a):
    docs, _ = scan_documents(a.folder)
    if not docs:
        sys.exit(f"No supported brand documents in {a.folder}")
    out = "\n\n".join(f"##### FILE: {d['file']}\n{doc_text(Path(a.folder) / d['file'])}" for d in docs)
    if a.output:
        Path(a.output).write_text(out, encoding="utf-8")
        print(f"{len(docs)} document(s) -> {a.output}")
    else:
        print(out)


def cmd_validate(a):
    r, errs = load_rules(a.file)
    E, W = ([], [])
    if r is not None:
        E, W = validate(r)
        if str(a.file).lower().endswith(".md") and not errs and not E:
            E += roundtrip_errors(r)
    E = errs + E
    for e in E:
        print("ERROR:", e)
    for w in W:
        print("NOTE:", w)
    print(("INVALID" if E else "VALID") + f": {len(E)} error(s), {len(W)} note(s)")
    sys.exit(1 if E else 0)


def _stamp(rules, folder):
    docs, _ = scan_documents(folder)
    rules["sources"], rules["sources_sha256"] = docs, combined_hash(docs)
    return rules


def cmd_stamp(a):
    p = Path(a.file)
    if p.suffix.lower() != ".md":
        sys.exit("stamp works on the Markdown draft (.md)")
    text = p.read_text(encoding="utf-8-sig")
    r, errs = parse_md(text)
    if errs:
        sys.exit("Not stamped, the draft has problems:\n  " + "\n  ".join(errs))
    docs, _ = scan_documents(p.parent)
    marker = f"<!-- lvdash-brand-rules v{SCHEMA_VERSION} sources_sha256={combined_hash(docs)} -->"
    lines = text.splitlines()
    for i, l in enumerate(lines):
        if MARKER.match(l.strip()):
            lines[i] = marker
            break
    else:
        at = next((i for i, l in enumerate(lines) if l.startswith("# ")), -1)
        lines[at + 1:at + 1] = ["", marker]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Draft stamped with the hash of {len(docs)} document(s): {p}")


def cmd_approve(a):
    p = Path(a.file)
    if p.suffix.lower() != ".md":
        sys.exit("approve works on the Markdown file (.md): that is what you review")
    data = p.read_bytes()
    r, errs = parse_md(data.decode("utf-8-sig"))
    if errs:
        sys.exit("Not approved, the file has problems:\n  " + "\n  ".join(errs))
    E, W = validate(r)
    E += roundtrip_errors(r)
    if E:
        sys.exit("Not approved, the rules are invalid:\n  " + "\n  ".join(E))
    folder = p.parent
    docs, _ = scan_documents(folder)
    if docs and r["sources_sha256"] and r["sources_sha256"] != combined_hash(docs):
        sys.exit("Not approved: the brand documents changed after this draft was made. Re-extract the rules from the current documents.")
    _stamp(r, folder)
    r["approval"] = {"status": "approved", "by": a.by or getpass.getuser(), "on": datetime.date.today().isoformat(),
                     "md_sha256": hashlib.sha256(data).hexdigest(), "content_sha256": content_hash(r)}
    dest_md = folder / RULES_MD
    if p.resolve() != dest_md.resolve():
        dest_md.write_bytes(data)                      # the approved Markdown is the reviewed file, byte for byte
        if p.name == DRAFT_MD:
            p.unlink()
    write_rules(r, folder / RULES_NAME)
    print(f"Approved by {r['approval']['by']} on {r['approval']['on']} -> {folder / RULES_NAME} (from {dest_md.name})")
    for w in W:
        print("NOTE:", w)


def cmd_render(a):
    r, errs = load_rules(a.file)
    if errs:
        sys.exit("\n".join(errs))
    text = render_md(r)
    if a.output:
        Path(a.output).write_text(text, encoding="utf-8")
        print(f"Rules written as Markdown: {a.output}")
    else:
        print(text)


def _keyed(r):
    k = {}
    for c in r.get("colors", []):
        k[f"color {c.get('name')}"] = (c.get("hex"), c.get("role"))
    for c in r.get("unresolved_colors", []):
        k[f"unresolved color {c.get('name')}"] = c.get("reason")
    for t in r.get("terms", []):
        k[f"term {t.get('kind')}: {t.get('text')}"] = t.get("use_instead")
    for v in r.get("voice", []):
        k[f"voice {v.get('id')}"] = v.get("rule")
    for m in r.get("manual", []):
        k[f"manual {m.get('topic')}"] = m.get("check")
    for m in r.get("color_meanings", []):
        k[f"meaning {m.get('meaning')}"] = (m.get("hex"), tuple(m.get("match", [])))
    for key in ("approved", "forbidden"):
        for f in (r.get("fonts") or {}).get(key, []):
            k[f"font {key}: {f.get('name')}"] = f.get("use", f.get("reason"))
    for key in ("tolerance", "contrast", "title_case"):
        k[key] = json.dumps(r.get(key), sort_keys=True)
    return k


def cmd_diff(a):
    (old, e1), (new, e2) = load_rules(a.old), load_rules(a.new)
    if e1 or e2:
        sys.exit("\n".join(e1 + e2))
    ko, kn = _keyed(old), _keyed(new)
    n = 0
    for key in sorted(set(ko) | set(kn)):
        if key not in ko:
            print(f"+ {key}: {kn[key]}")
        elif key not in kn:
            print(f"- {key}: {ko[key]}")
        elif ko[key] != kn[key]:
            print(f"~ {key}: {ko[key]}  ->  {kn[key]}")
        else:
            continue
        n += 1
    print(f"{n} difference(s)" if n else "No differences in the rules.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status"); p.add_argument("folder", nargs="?", default="branding"); p.set_defaults(f=cmd_status)
    p = sub.add_parser("text"); p.add_argument("folder", nargs="?", default="branding"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_text)
    p = sub.add_parser("validate"); p.add_argument("file"); p.set_defaults(f=cmd_validate)
    p = sub.add_parser("stamp"); p.add_argument("file"); p.set_defaults(f=cmd_stamp)
    p = sub.add_parser("approve"); p.add_argument("file"); p.add_argument("--by"); p.set_defaults(f=cmd_approve)
    p = sub.add_parser("render"); p.add_argument("file"); p.add_argument("-o", "--output"); p.set_defaults(f=cmd_render)
    p = sub.add_parser("diff"); p.add_argument("old"); p.add_argument("new"); p.set_defaults(f=cmd_diff)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
