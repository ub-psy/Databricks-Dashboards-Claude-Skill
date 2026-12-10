#!/usr/bin/env python3
"""Tests for brand_rules.py and the brand checks in assess_lvdash.py. Run: python3 -m unittest test_brand_rules -v
(the report tests need openpyxl and are skipped without it)."""
import copy, json, shutil, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_rules as BR

SAMPLE = Path(__file__).resolve().parents[4] / "examples" / "branding-sample"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.folder = self.tmp / "branding"
        shutil.copytree(SAMPLE, self.folder)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rules(self):
        return json.loads((self.folder / BR.RULES_NAME).read_text())

    def md(self):
        return (self.folder / BR.RULES_MD).read_text()

    def make_draft(self, text=None):
        """Turn the approved sample back into a draft: only the Markdown draft is left."""
        text = text if text is not None else self.md()
        (self.folder / BR.RULES_NAME).unlink()
        (self.folder / BR.RULES_MD).unlink()
        (self.folder / BR.DRAFT_MD).write_text(text)
        return self.folder / BR.DRAFT_MD

    def approve(self, path, by="tester"):
        class A:
            pass
        a = A()
        a.file, a.by = str(path), by
        BR.cmd_approve(a)


class State(Base):
    def test_sample_is_ready(self):
        self.assertEqual(BR.state(self.folder)["state"], "ready")

    def test_rules_files_are_not_brand_documents(self):
        self.assertEqual(BR.state(self.folder)["documents"], ["acme-brand-guide.md"])

    def test_no_folder_and_no_documents(self):
        self.assertEqual(BR.state(self.tmp / "none")["state"], "no_branding_folder")
        empty = self.tmp / "empty"
        empty.mkdir()
        self.assertEqual(BR.state(empty)["state"], "no_documents")

    def test_documents_without_rules_need_extraction(self):
        (self.folder / BR.RULES_NAME).unlink()
        (self.folder / BR.RULES_MD).unlink()
        self.assertEqual(BR.state(self.folder)["state"], "needs_extraction")

    def test_changed_document_makes_rules_stale_but_still_usable(self):
        (self.folder / "acme-brand-guide.md").write_text("changed")
        s = BR.state(self.folder)
        self.assertEqual((s["state"], s["usable"]), ("stale", True))

    def test_json_edited_after_approval_is_not_used(self):
        r = self.rules()
        r["colors"][0]["name"] = "Acme Marine"
        BR.write_rules(r, self.folder / BR.RULES_NAME)
        s = BR.state(self.folder)
        self.assertEqual((s["state"], s["usable"]), ("not_approved", False))

    def test_markdown_edited_after_approval_is_not_used(self):
        (self.folder / BR.RULES_MD).write_text(self.md().replace("| Slate", "| Slate Gray"))
        s = BR.state(self.folder)
        self.assertEqual((s["state"], s["usable"]), ("not_approved", False))
        self.assertIn("approve", s["message"])

    def test_draft_matching_documents_is_pending(self):
        d = self.make_draft()
        self.assertEqual(BR.state(self.folder)["state"], "pending_approval")
        d.write_text(d.read_text() + "\nnot a valid line\n")
        self.assertEqual(BR.state(self.folder)["state"], "draft_invalid")

    def test_a_draft_next_to_approved_rules_is_mentioned(self):
        (self.folder / BR.DRAFT_MD).write_text(self.md())
        self.assertIn("waiting for approval", BR.state(self.folder)["message"])
        (self.folder / BR.DRAFT_MD).write_text(self.md() + "\nnot a valid line\n")
        s = BR.state(self.folder)
        self.assertEqual((s["state"], s["usable"]), ("ready", True))
        self.assertIn("has a problem", s["message"])

    def test_draft_for_other_documents_needs_extraction(self):
        self.make_draft()
        (self.folder / "acme-brand-guide.md").write_text("changed")
        self.assertEqual(BR.state(self.folder)["state"], "needs_extraction")

    def test_approve_builds_json_keeps_markdown_and_removes_draft(self):
        d = self.make_draft()
        text = d.read_text()
        self.approve(d)
        self.assertFalse(d.exists())
        self.assertEqual(self.md(), text)                       # the reviewed file, unchanged
        self.assertEqual(BR.state(self.folder)["state"], "ready")
        ap = self.rules()["approval"]
        self.assertEqual((ap["status"], ap["by"]), ("approved", "tester"))

    def test_approve_refuses_when_documents_changed_after_the_draft(self):
        d = self.make_draft()
        (self.folder / "acme-brand-guide.md").write_text("changed")
        with self.assertRaises(SystemExit) as cm:
            self.approve(d)
        self.assertIn("documents changed", str(cm.exception))
        self.assertTrue(d.exists())

    def test_approve_refuses_an_invalid_draft(self):
        d = self.make_draft(self.md().replace("#1B2A49", "navy"))
        with self.assertRaises(SystemExit):
            self.approve(d)
        self.assertFalse((self.folder / BR.RULES_NAME).exists())


class Markdown(Base):
    def parse(self, text):
        return BR.parse_md(text)

    def test_sample_round_trips(self):
        r, errs = self.parse(self.md())
        self.assertEqual(errs, [])
        self.assertEqual(BR.roundtrip_errors(r), [])
        again, errs = self.parse(BR.render_md(r))
        self.assertEqual(errs, [])
        self.assertEqual(BR.render_md(again), BR.render_md(r))     # rendering is stable

    def test_markdown_gives_the_same_rules_as_the_approved_json(self):
        r, _ = self.parse(self.md())
        keep = lambda d: {k: v for k, v in d.items() if k not in ("approval", "sources", "sources_sha256")}
        self.assertEqual(keep(r), keep(self.rules()))

    def test_unknown_heading_wrong_columns_prose_and_cell_count_are_errors_with_lines(self):
        base = self.md()
        cases = {
            "unknown heading": (base + "\n## Surprise\n", "unknown heading"),
            "wrong columns": (base.replace("| Name ", "| Label ", 1), "needs the columns"),
            "stray prose": (base.replace("## Voice\n", "## Voice\n\nPlease be nice.\n"), "expected a table row"),
            "short row": (base.replace("| Slate ", "| Slate |", 1), "cell"),
            "duplicate section": (base + "\n## Voice\n", "appears twice"),
            "text outside a section": (base.replace("## Settings", "loose text\n\n## Settings", 1), "outside any section"),
            "bad number": (base.replace("| 8 ", "| eight ", 1), "not a number"),
        }
        for name, (text, want) in cases.items():
            errs = self.parse(text)[1]
            self.assertTrue(any(want in e for e in errs), f"{name}: {errs}")
            self.assertTrue(all(e.startswith("line ") for e in errs), f"{name}: {errs}")

    def test_blockquotes_comments_and_none_are_ignored(self):
        text = self.md().replace("## Voice\n", "## Voice\n\n> a note to myself\n<!-- reviewer: ok -->\n")
        self.assertEqual(self.parse(text)[1], [])

    def test_hex_is_normalised_and_pipes_survive(self):
        text = self.md().replace("#1B2A49", "#1b2a49", 1).replace("Everything", "Everything \\| anything", 1)
        r, errs = self.parse(text)
        self.assertEqual(errs, [])
        self.assertEqual(r["colors"][0]["hex"], "#1B2A49")
        self.assertIn("Everything | anything", [f["use"] for f in r["fonts"]["approved"]])
        self.assertEqual(BR.roundtrip_errors(r), [])

    def test_a_row_without_a_source_fails_validation(self):
        r, _ = self.parse(self.md())
        r["terms"][0]["source"] = ""
        self.assertTrue(any("terms[0]" in e for e in BR.validate(r)[0]))

    def test_unsupported_template_version(self):
        errs = self.parse(self.md().replace("lvdash-brand-rules v1", "lvdash-brand-rules v9"))[1]
        self.assertTrue(any("v9" in e for e in errs))

    def test_render_of_json_converts_an_older_draft(self):
        r = self.rules()
        r["approval"] = {"status": "draft"}
        back, errs = self.parse(BR.render_md(r))
        self.assertEqual(errs, [])
        self.assertEqual(back["colors"], r["colors"])

    def test_stamp_updates_only_the_marker(self):
        d = self.make_draft()
        before = d.read_text()
        class A:
            file = str(d)
        (self.folder / "acme-brand-guide.md").write_text("changed")
        BR.cmd_stamp(A)
        after = d.read_text()
        self.assertEqual(before.replace(BR.parse_md(before)[0]["sources_sha256"], "X"), after.replace(BR.parse_md(after)[0]["sources_sha256"], "X"))
        self.assertEqual(BR.state(self.folder)["state"], "pending_approval")

    def test_diff_works_between_markdown_and_json(self):
        r, _ = self.parse(self.md())
        r["terms"].append({"id": "T9", "kind": "avoid", "text": "disrupt", "source": "x"})
        (self.folder / "new.md").write_text(BR.render_md(r))
        old, e1 = BR.load_rules(self.folder / BR.RULES_NAME)
        new, e2 = BR.load_rules(self.folder / "new.md")
        self.assertEqual((e1, e2), ([], []))
        self.assertEqual(set(BR._keyed(new)) - set(BR._keyed(old)), {"term avoid: disrupt"})


class Validate(Base):
    def test_sample_is_valid(self):
        self.assertEqual(BR.validate(self.rules())[0], [])

    def test_rejects_bad_hex_missing_source_and_unknown_role(self):
        r = self.rules()
        r["colors"][0]["hex"] = "#1b2a49"
        r["colors"][1].pop("source")
        r["colors"][2]["role"] = "loud"
        E = " ".join(BR.validate(r)[0])
        self.assertIn("hex must be", E)
        self.assertIn("source", E)
        self.assertIn("role", E)

    def test_meaning_must_use_a_palette_color(self):
        r = self.rules()
        r["color_meanings"][0]["hex"] = "#123456"
        self.assertTrue(any("not in colors" in e for e in BR.validate(r)[0]))

    def test_unresolved_color_is_a_note_not_an_error(self):
        r = self.rules()
        r["unresolved_colors"] = [{"name": "Brand Red", "reason": "only a Pantone value", "source": "p.3"}]
        E, W = BR.validate(r)
        self.assertEqual(E, [])
        self.assertTrue(any("Brand Red" in w for w in W))

    def test_range_and_duplicate_checks(self):
        r = self.rules()
        r["tolerance"]["hue_degrees"] = 999
        r["manual"][0]["id"] = "M1"
        r["terms"][1]["id"] = "T1"
        r["colors"][1]["hex"] = r["colors"][0]["hex"]
        r["title_case"] = "upper"
        E = " ".join(BR.validate(r)[0])
        for want in ("tolerance", "manual", "twice", "title_case"):
            self.assertIn(want, E)


class Checks(Base):
    def setUp(self):
        super().setUp()
        self.b = BR.Brand(self.rules())

    def test_exact_tint_neutral_off(self):
        self.assertEqual(self.b.classify("#1AA5A5")[0], "exact")
        self.assertEqual(self.b.classify("#1aa5a5")[0], "exact")
        self.assertEqual(self.b.classify("#1AA5A5".replace("A5A5", "B5B5"))[0], "tint")
        self.assertEqual(self.b.classify("#999999")[0], "neutral")
        self.assertEqual(self.b.classify("#FF0000")[0], "off")
        self.assertEqual(self.b.classify("#ddd")[0], "neutral")

    def test_contrast_and_alternative(self):
        self.assertAlmostEqual(BR.contrast("#000000"), 21, places=0)
        alt = self.b.accessible_alternative("#F28C28")
        self.assertGreaterEqual(BR.contrast(alt["hex"]), 3.0)

    def test_terms(self):
        hits = self.b.term_findings("We leverage Synergy in acme cloud and Acme Cloud.")
        found = {(t["kind"], f) for t, f, _ in hits}
        self.assertEqual(found, {("avoid", "leverage"), ("avoid", "Synergy"), ("preferred", "acme cloud")})
        self.assertEqual(self.b.term_findings("Leverages and cloudy"), [])

    def test_fonts(self):
        self.assertEqual(self.b.font_finding("Comic Sans MS")[0], "forbidden")
        self.assertEqual(self.b.font_finding("Times New Roman")[0], "unlisted")
        self.assertIsNone(self.b.font_finding("Inter"))
        self.assertIsNone(self.b.font_finding("sans-serif"))

    def test_same_input_same_checks(self):
        hs = ("#1AA5A5", "#5DADE2", "#FF0000", "#777777")
        a = [self.b.classify(h)[0] for h in hs]
        c = [BR.Brand(copy.deepcopy(self.rules())).classify(h)[0] for h in hs]
        self.assertEqual(a, c)


class Terms(Base):
    def setUp(self):
        super().setUp()
        r = self.rules()
        r["terms"] += [{"id": "T4", "kind": "avoid", "text": "co-op", "source": "x"}, {"id": "T5", "kind": "avoid", "text": "a (b)", "source": "x"},
                       {"id": "T6", "kind": "preferred", "text": "Café Cloud", "source": "x"}]
        self.b = BR.Brand(r)

    def found(self, text):
        return [f for _, f, _ in self.b.term_findings(text)]

    def test_boundaries_and_escaping(self):
        self.assertEqual(self.found("Our co-op, not coop"), ["co-op"])
        self.assertEqual(self.found("see a (b) now"), ["a (b)"])
        self.assertEqual(self.found("synergy's and synergy."), ["synergy", "synergy"])
        self.assertEqual(self.found("synergistic"), [])
        self.assertEqual(self.found("SYNERGY\nsynergy"), ["SYNERGY", "synergy"])

    def test_unicode_terms(self):
        self.assertEqual(self.found("café cloud and Café Cloud"), ["café cloud"])
        self.assertEqual(self.found("Café Clouds"), [])


class Tolerance(Base):
    def test_zero_tolerance_accepts_only_exact(self):
        r = self.rules()
        r["tolerance"] = {"hue_degrees": 0, "saturation_points": 0, "lightness_points": 0}
        self.assertEqual(BR.Brand(r).classify("#1BA5A5")[0], "off")

    def test_garbage_is_off(self):
        b = BR.Brand(self.rules())
        self.assertEqual((b.classify("nope")[0], b.classify(None)[0]), ("off", "off"))


class Reports(Base):
    def setUp(self):
        super().setUp()
        try:
            global A, AP, load_workbook
            import assess_lvdash as A
            import append_suggestions as AP
            from openpyxl import load_workbook
        except SystemExit:
            self.skipTest("openpyxl is not installed")

    def review(self, dash, brand=True):
        f = self.tmp / "d.lvdash.json"
        f.write_text(json.dumps(dash))
        b, info = BR.load_brand(self.folder) if brand else (None, None)
        if b:
            A.register_brand_manual(b)
        rv = A.Reviewer(str(f), b)
        rv.review(dash)
        return f, rv, b, info

    def test_report_has_brand_findings_and_separate_score(self):
        dash = {"pages": [{"name": "p", "displayName": "Overview", "pageType": "PAGE_TYPE_CANVAS", "layout": [
            {"widget": {"name": "t", "multilineTextboxSpec": {"lines": ["# Acme overview\n", "We leverage synergy.\n"]}}, "position": {"x": 0, "y": 0, "width": 12, "height": 2}},
            {"widget": {"name": "c", "spec": {"version": 3, "widgetType": "bar", "frame": {"showTitle": True, "title": "Revenue By Region"},
                                              "encodings": {"color": {"fieldName": "s", "scale": {"type": "categorical", "mappings": [{"value": "At risk", "color": "#d62728"}]}}}}},
             "position": {"x": 0, "y": 2, "width": 6, "height": 6}}]}]}
        f, rv, b, info = self.review(dash)
        rules = {r["rule"] for r in rv.rows}
        self.assertTrue({"BRD-01", "BRD-03", "BRD-05", "BRD-06"} <= rules, rules)
        st = A.summary_stats(rv.rows)
        self.assertLess(st["brand_score"], 100)
        self.assertEqual(st["total"], len([r for r in rv.rows if r["category"] != "Brand"]))
        out = self.tmp / "o.xlsx"
        A.write_xlsx({f: (rv.rows, rv.manual, rv.coverage)}, [f], str(out), b, info)
        self.assertIn("Brand rules", load_workbook(out).sheetnames)

    def test_quoted_font_names_are_read(self):
        html = "<span style=\"font-family: 'Comic Sans MS', cursive\">a</span>\n<p style='font-family:Georgia, serif'>b</p>\n"
        dash = {"pages": [{"name": "p", "displayName": "Fonts", "pageType": "PAGE_TYPE_CANVAS", "layout": [
            {"widget": {"name": "t", "multilineTextboxSpec": {"lines": [html]}}, "position": {"x": 0, "y": 0, "width": 12, "height": 2}}]}]}
        _, rv, _, _ = self.review(dash)
        found = " ".join(r["observation"] for r in rv.rows if r["rule"] == "BRD-04")
        self.assertIn("Comic Sans MS", found)
        self.assertIn("Georgia", found)

    def test_append_refreshes_summary_and_keeps_brand_apart(self):
        dash = {"pages": [{"name": "p", "displayName": "Overview", "pageType": "PAGE_TYPE_CANVAS", "layout": []}]}
        f, rv, _, _ = self.review(dash, brand=False)
        out = self.tmp / "o.xlsx"
        A.write_xlsx({f: (rv.rows, rv.manual, rv.coverage)}, [f], str(out))
        base = [c.value for c in load_workbook(out)["Summary"][2]]
        self.assertEqual(base[-2:], ["Not checked", "Not checked"])
        new = [dict(file=str(f), page="p", widget="w", category="Color", rule="MAN-01", priority="High", found="f", change="c", guideline="g"),
               dict(file=str(f), page="p", widget="w", category="Brand", rule="BRD-07", priority="Low", found="f", change="c", guideline="g")]
        (self.tmp / "n.json").write_text(json.dumps(new))
        sys.argv = ["append_suggestions.py", str(out), str(self.tmp / "n.json")]
        AP.main()
        after = [c.value for c in load_workbook(out)["Summary"][2]]
        self.assertEqual(after[1], base[1] - 10)            # the High row lowers the main score
        self.assertEqual(after[-2:], [99, 1])               # the Brand row only moves the Brand score


if __name__ == "__main__":
    unittest.main()
