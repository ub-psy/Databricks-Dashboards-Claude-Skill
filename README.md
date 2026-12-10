# Dashboard skills for Claude Code

Two Claude Code skills for **Databricks AI/BI (Lakeview) dashboards**, the `*.lvdash.json` files you keep in a Databricks Asset Bundle (usually in a `dashboards/` folder).

| Skill | What it does | Changes your dashboards? |
|---|---|---|
| `lvdash-design-review` | Reviews each dashboard against dashboard design best practices (color, typography and labeling, layout, annotations, accessibility, interactivity and storytelling) and writes an Excel report of suggestions, each with the page and widget it applies to. With your organization's brand documents in a `branding/` folder, it also checks colors, contrast, fonts, terminology and voice against your brand | No, read-only |
| `lvdash-verbiage-fix` | Cleans up the wording: extra spaces, grammar, US spelling (Canadian and British variants converted) and a professional, narrative tone. Writes a fixed copy of your dashboards to `dashboard_verbiage_fix/` and a CSV report of every change. With approved brand rules it also applies your brand's terms and voice | No, unless you ask it to update the originals |

Both skills are self-contained: their rules live in the skill folders, so they need no other document, service or API key. Brand checks are optional and use only your own brand documents.

## Requirements

- Claude Code.
- **Python 3.9 or later.** The wording skill uses only the standard library. The design review also needs `openpyxl`:

  ```bash
  python3 -m pip install -r requirements.txt
  ```
- **Git** (recommended), so you can review any change to your dashboards as a diff.
- Only if you use brand rules with a PDF brand guide: `pdftotext` (part of poppler, `brew install poppler`) or `python3 -m pip install pypdf`. Markdown, text, DOCX and HTML guides need nothing extra.

## Install

Choose where the skills should be available:

- **One project.** Copy the two skill folders into the `.claude/skills/` folder of the repository that holds your dashboards, and commit them so everyone who clones it gets the skills:

  ```bash
  mkdir -p /path/to/your-bundle/.claude/skills
  cp -R .claude/skills/lvdash-design-review .claude/skills/lvdash-verbiage-fix /path/to/your-bundle/.claude/skills/
  ```

- **All your projects.** Copy them to your personal skills folder:

  ```bash
  mkdir -p ~/.claude/skills
  cp -R .claude/skills/lvdash-design-review .claude/skills/lvdash-verbiage-fix ~/.claude/skills/
  ```

- **Just to try them.** Open Claude Code in this repository; the skills load from its `.claude/skills/` folder.

Restart Claude Code if it was already running, type `/` and check that both skills are listed.

## Try it on the sample dashboard

`examples/dashboards/sales_performance.lvdash.json` is a small made-up dashboard with typical problems: a code-style title, red next to green, raw field names as labels, an unlabeled filter, KPIs without a period, British spelling and an informal tone.

```bash
cd examples
claude
```

Then ask:

```
/lvdash-design-review review the dashboards in dashboards/
/lvdash-verbiage-fix clean up the wording in dashboards/
```

## Using the design review

Open Claude Code in the folder that contains `dashboards/` and ask in plain language, for example "review my Lakeview dashboards for design best practices", or run the skill by name:

```
/lvdash-design-review review the dashboards in dashboards/
```

Claude runs the automated checks, looks for false positives, adds judgment points a script cannot catch (for example a chart type that does not suit the data) and summarizes the top suggestions per dashboard. The dashboards are never edited. If a `branding/` folder exists, Claude also handles the brand rules first (see [Using brand rules](#using-brand-rules)).

**The report** is an Excel workbook named after your dashboards and the date, for example `Sales Dashboards - Design Review - 2026-11-16.xlsx`. A second run on the same day adds ` (2)` instead of overwriting.

| Sheet | What it holds |
|---|---|
| Read me | What the report is and how to use it. Everything in it is a **suggestion** for the dashboard owner to consider, not an error |
| Summary | One row per dashboard: a rough score (100 minus 10 per High, 4 per Medium and 1 per Low suggestion) and counts by priority and category. Brand findings have their own Brand score and count and never change the main score |
| Suggestions | One row per suggestion: page, widget, what was found, the suggested change, the guideline behind it and the JSON path. Status starts as "To consider"; set it to Accepted, Done or Not applicable as you go |
| Manual review | Checks that need a person to look at the rendered dashboard, condensed: one row for the whole dashboard, then per page a row about the page and a row about its charts, each naming the charts, filters or images it covers |
| Rules | Every rule with its guideline in one sentence |
| Color coverage | For each chart and counter: whether its colors are explicit, from the workspace theme or the default, which explicit colors it uses and, with brand rules, how they match the brand |
| Brand rules | Only when a `branding/` folder exists: whether brand rules were used (or why not), the palette with its color meanings, palette notes, which brand rules were checked or could not be checked and why, and the manual brand items |

**Finding things.** Every suggestion names its page and widget the way a user sees them: by title, or for an untitled widget by its type, the text directly above it and its grid position, for example *Untitled bar chart under 'Ownership Optimism' at column 1, row 6*. Suggestions that span pages, such as one category shown in two colors, list every page and widget involved.

**Priority.** High is likely to mislead or exclude readers (overlapping widgets, red next to green, more than 12 visuals on a page). Medium weakens clarity (missing or raw titles, inconsistent colors, unlabeled filters). Low is polish.

**What is checked.** 33 automated design rules and 10 manual checks, plus 7 brand rules (BRD-01 to BRD-07) when approved brand rules are loaded:

| Area | Examples |
|---|---|
| Color | Too many colors, rainbow scales, red with green, low contrast, one category in different colors |
| Typography and labeling | Missing, generic or code-style titles, raw field names as labels, mixed title case, long text boxes, too many or decorative fonts |
| Layout | Overlaps, widgets off the 12-column grid, uneven rows, crowded pages, key numbers below charts, filters below content |
| Annotations | Pages without a takeaway, too many text boxes, no overview on the first page |
| Accessibility | Charts without a description, images without alt text |
| Interactivity | Too many filters, unlabeled filters, filters that open pre-set |
| Storytelling | KPIs that do not name their period, pages that open with a chart instead of the takeaway |
| Brand (optional) | Colors outside the brand palette, brand colors with low contrast, colors used against their brand meaning, forbidden fonts, avoided phrases and wrongly written brand terms, title case, brand voice, logo and imagery |

The full rule list is in [`.claude/skills/lvdash-design-review/references/guidelines.md`](.claude/skills/lvdash-design-review/references/guidelines.md). Images and logos are never treated as charts.

## Using brand rules

Optional. Put your organization's brand documents (PDF, DOCX, Markdown, text or HTML) in a `branding/` folder next to `dashboards/`. Nothing in the skills is specific to one brand.

```
branding/
  your-brand-guide.pdf
  brand-rules.draft.md       written by Claude: the readable file you review, edit and approve
  brand-rules.md             the approved Markdown, unchanged
  brand-rules.json           built from it at approval: the only file the checks use (do not edit)
```

1. **Claude extracts a draft automatically** the first time a skill runs and finds new or changed documents. It copies palette hex values, fonts, preferred terms and phrases to avoid, voice rules and manual items (logo, photography) into a fixed Markdown template, citing the page of each. Colors given only as a name, Pantone or CMYK value are listed as unresolved, never guessed, and conflicts between documents are put to you.
2. **You read, edit and approve the Markdown.** Open `branding/brand-rules.draft.md`: it is a readable set of tables with a source page on every row and the assumptions listed at the top. Change a cell, add a row, delete a rule, or ask Claude to. Nothing is checked against an unapproved draft. Approve with Claude, or yourself: `python3 .claude/skills/lvdash-design-review/scripts/brand_rules.py approve branding/brand-rules.draft.md`. That builds `brand-rules.json` from exactly what you approved; a malformed row is an error with its line number, never silently skipped, and editing the approved Markdown later cancels the approval until you approve again.
3. **Every later run uses the approved rules**, so the same dashboard and the same rules give the same report. Matching and contrast are computed by script, not by Claude. If the documents change, the approved rules still apply with a warning until you review and approve a new draft (`brand_rules.py diff branding/brand-rules.md branding/brand-rules.draft.md` shows what changed).

What the review then adds, in the same workbook: brand suggestions (BRD-01 to BRD-07) with their own **Brand score**, a **Brand rules** sheet (palette, color meanings, what could not be checked and why) and a **Color coverage** sheet (which widgets use explicit colors and which use the default or workspace theme). Accessibility wins over the brand: a brand color or pair that fails contrast or color-blind safety is flagged with the closest brand alternative.

`lvdash-verbiage-fix` uses the same approved file to write brand terms exactly and to follow the brand voice when it rewrites sentences.

Try it without a brand guide of your own using the fictional sample: `python3 .claude/skills/lvdash-design-review/scripts/assess_lvdash.py examples/dashboards --brand examples/branding-sample`. `branding/` is listed in `.gitignore` because brand guides are often confidential; remove that line to commit it.

Limits: only colors written into the dashboard file can be checked, so widgets on the default or workspace theme show "Not checked" for colors; a mistake you approve is applied everywhere, so review the draft; fonts set by the dashboard theme are a manual check. See [`references/branding.md`](.claude/skills/lvdash-design-review/references/branding.md) for the schema and the rules.

## Using the wording fix

```
/lvdash-verbiage-fix clean up the wording in dashboards/ - US English, no double spaces, professional tone
```

Other ways to ask: "proofread the text in my lvdash.json files", "convert the dashboard text to US spelling".

Claude works in two stages:

1. **Mechanical fixes** by script: spacing, punctuation, US spelling (colour to color, centre to center), common typos, a/an, repeated words, capitalization, title case, contractions, filler words and exclamation marks.
2. **Judgment rewrites** by Claude: terse, vague or informal text becomes descriptive titles, plain-language labels and short narrative descriptions. Facts are never invented; anything that needs context Claude does not have is listed as an open question.

**What you get**

- `dashboard_verbiage_fix/`: a complete copy of your dashboards, fixed where needed, with the same file names, next to `dashboards/`. **Your originals are not changed.** Open, compare or deploy the copies when you are happy with them.
- A CSV report, for example `Sales Dashboards - Wording Fixes (Proposed) - 2026-11-16.csv`, with one row per change: the page, the location in plain words (for example `'Revenue by Region' (bar chart) › title` or `Text box, under heading 'Key Findings'`), the JSON path, the text before and after, the rules applied and anything flagged for review.

Only display text is touched: page names, widget titles and descriptions, axis and column labels, and text-box markdown. SQL, field names, expressions, ids, colors, data values and HTML tags are never changed, and the rest of each file stays byte-identical.

**Compare and replace.** See what changed with:

```bash
git diff --no-index --stat dashboards dashboard_verbiage_fix
```

To update the originals, copy the files over, or ask Claude to write the changes in place. Commit first so the edit is a reviewable diff. If someone also edits the same dashboard in the Databricks workspace, the next `bundle deploy` overwrites their edits with the bundle copy.

Tell Claude about brand or place names that the spelling rules should leave alone (for example "Centre Street"); it passes them to the script with `--keep`.

## Running the scripts without Claude

Both skills are thin wrappers around Python scripts, so they also work on their own, for example in CI. Run them from the folder that contains `dashboards/`:

```bash
# Design review: writes '<dashboards> - Design Review - <date>.xlsx' (-o to choose the name)
python3 .claude/skills/lvdash-design-review/scripts/assess_lvdash.py dashboards

# Brand rules in ./branding are used automatically when approved; point elsewhere or turn off:
python3 .claude/skills/lvdash-design-review/scripts/assess_lvdash.py dashboards --brand path/to/branding
python3 .claude/skills/lvdash-design-review/scripts/assess_lvdash.py dashboards --no-brand

# Brand rules: state, document text, validate/stamp/approve a Markdown draft, render, diff two rule files
python3 .claude/skills/lvdash-design-review/scripts/brand_rules.py status
python3 .claude/skills/lvdash-design-review/scripts/brand_rules.py validate branding/brand-rules.draft.md
python3 .claude/skills/lvdash-design-review/scripts/brand_rules.py approve branding/brand-rules.draft.md

# Wording fix, dry run: writes dashboard_verbiage_fix/ and '<dashboards> - Wording Fixes (Proposed) - <date>.csv'
python3 .claude/skills/lvdash-verbiage-fix/scripts/lvdash_text.py fix dashboards

# Change the originals in place instead (report saved as '(Applied)')
python3 .claude/skills/lvdash-verbiage-fix/scripts/lvdash_text.py fix dashboards --write

# List every display string with its JSON path; apply reviewed rewrites from an edits file
python3 .claude/skills/lvdash-verbiage-fix/scripts/lvdash_text.py extract dashboards -o strings.json
python3 .claude/skills/lvdash-verbiage-fix/scripts/lvdash_text.py apply dashboard_verbiage_fix edits.json --write
```

| Wording option | Effect |
|---|---|
| `--write` | Change the original files in place (the default is a dry run) |
| `--copies-dir DIR` | Write the fixed copies to `DIR` instead of `dashboard_verbiage_fix/` |
| `--no-copies` | Do not write fixed copies |
| `--report file.csv` | Choose the report name |
| `--no-report` | Do not write a report |
| `--keep Word1,Word2` | Leave these words unchanged |
| `--no-tone` | Spacing, spelling and grammar only; keep contractions, informal words and filler |
| `--no-titlecase` | Do not re-case titles |

An edits file for `apply` is a JSON list; `old` makes an edit skip if the text has changed since you reviewed it:

```json
[{"file": "dashboards/sales.lvdash.json",
  "path": "pages[0].layout[0].widget.spec.frame.title",
  "old": "Quarterly REV by Region",
  "new": "Quarterly Revenue by Region"}]
```

Exit codes: `0` on success; `1` if a file was skipped because it was not valid JSON (the others are still processed). Run any script with `--help` for all options.

Append judgment suggestions to a report and refresh its Summary: `python3 .claude/skills/lvdash-design-review/scripts/append_suggestions.py "<report>.xlsx" suggestions.json`. Run the tests with `python3 -m unittest test_brand_rules` from `.claude/skills/lvdash-design-review/scripts`.

### Example: design review in GitHub Actions

The design review can run on every pull request that touches a dashboard and attach the report to the run. This uses the script only, so no Claude credentials are needed. It assumes the skills are committed under `.claude/skills/` in the bundle repository. To include brand checks, commit an approved `branding/brand-rules.json` (the script reads only that file, never the brand documents) and remove `branding/` from `.gitignore`.

```yaml
name: Dashboard design review
on:
  pull_request:
    paths: ["dashboards/**.lvdash.json"]
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install openpyxl
      - run: python .claude/skills/lvdash-design-review/scripts/assess_lvdash.py dashboards -o design-review.xlsx
      - uses: actions/upload-artifact@v4
        with:
          name: dashboard-design-review
          path: design-review.xlsx
```

## Suggested order

1. Run the **design review** to see structural and visual issues.
2. Run the **wording fix** and review the report and the copies in `dashboard_verbiage_fix/`.
3. With brand rules, approve the draft once; the design review and the wording fix then both use it.
4. Re-run the design review on `dashboard_verbiage_fix/`: title and label suggestions should be gone; layout and color suggestions stay until you change the dashboard.
5. Work through the Manual review sheet on the rendered dashboard.

## Limits

- The design review reads the JSON, not the rendered dashboard. It cannot see theme fonts, the real data, whether a chart type suits it, or how colors look together; those items are on the Manual review sheet. Brand checks need approved brand rules and see only colors written into the dashboard file. Treat the report as a prioritized list of suggestions, not a verdict.
- Lakeview widget specs vary by version. The scripts tolerate missing or unexpected keys; an empty report means nothing was detected, not that a dashboard is perfect.
- Grammar fixes are rule-based (a/an, repeated words, capitalization, punctuation, common typos). Sentence-level rewrites are left to Claude's judgment pass.

## Repository layout

```
.claude/skills/
  lvdash-design-review/
    SKILL.md                    instructions Claude follows
    scripts/assess_lvdash.py    the automated review (writes the Excel report)
    scripts/brand_rules.py      brand rules: status, text, validate, approve, diff, and the brand checks
    scripts/append_suggestions.py  adds judgment suggestions to a report and refreshes the Summary
    scripts/test_brand_rules.py tests for the brand rules
    references/guidelines.md    the rule catalog
    references/branding.md      how brand documents become approved rules, the schema and the BRD rules
  lvdash-verbiage-fix/
    SKILL.md
    scripts/lvdash_text.py      the wording fixer (fix, extract, apply)
    references/style-guide.md   the wording rules
examples/dashboards/            a sample dashboard to try the skills on
examples/branding-sample/       a fictional brand guide and its approved rules, to try the brand checks
requirements.txt                openpyxl, for the design review
```
