---
name: lvdash-verbiage-fix
description: Fix the wording in Databricks AI/BI (Lakeview) *.lvdash.json dashboards in a Databricks Asset Bundle's dashboards/ directory - multiple spaces between words, grammar and spelling (Canadian, British and other variants converted to US English), and a professional, narrative tone. Use when asked to clean up, proofread, copy-edit, Americanize or standardize titles, labels, descriptions or text widgets in lvdash.json files or Lakeview dashboards. Writes a fixed copy of the dashboards to dashboard_verbiage_fix/ and a CSV report giving each change's page and location; the originals change only on request. Rewrites informal or unprofessional sentences itself without prompting the user, but asks the user about any ambiguous word abbreviation. When a branding/ folder holds approved brand rules, it also applies the brand's terminology and voice. Edits display text only; never touches SQL, field names or data values.
---

# lvdash verbiage fix

Copy-edits the display text in `*.lvdash.json` files. By default it leaves the originals alone and writes a fixed set to `dashboard_verbiage_fix/`, with a CSV report that says where each change is (page, widget title or text heading). A deterministic script handles spacing, US spelling, grammar and tone clean-up; Claude then handles the rewrites a script cannot do (narrative, professional phrasing). Design problems such as colors and layout belong to `lvdash-design-review`.

Rules and examples: [references/style-guide.md](references/style-guide.md).

## Setup

- `SKILL_DIR` means the folder that contains this `SKILL.md` (for example `.claude/skills/lvdash-verbiage-fix` in a project, or `~/.claude/skills/lvdash-verbiage-fix` for a personal install). Run the commands from the bundle root so the `dashboards` path resolves. Use whichever Python environment the project already uses.
- Python 3 only; the script uses the standard library and needs no installs.
- Run `python3 "$SKILL_DIR/scripts/lvdash_text.py" --help` (also `fix --help`) to see the options. The script is large and tested, so do not read its source unless you are debugging it.

## Safety

- Only display text changes. SQL (`queryLines`), `fieldName`, `expression`, ids, colors and category values are never modified.
- By default the originals are never touched. A `fix` dry run writes the full set of dashboards, fixed where needed, to `dashboard_verbiage_fix/` in the current directory, next to `dashboards/`; the user opens or deploys those copies when they are happy with them. `--write` edits the originals in place: use it only when the user asks for that.
- Before any `--write` on the originals, confirm with `git status` that the dashboards are clean or committed, so the edit can be reviewed as a diff. If they are not under version control, copy them first.
- If a dashboard is also edited in the Databricks workspace, tell the user the bundle copy will overwrite those edits on the next deploy.
- Only the changed strings are written; numbers, spacing, indentation, line endings and a BOM stay byte-identical, in the copies and in `--write` alike.

## Working style: rewrite sentences on your own, ask about abbreviations

The goal is minimal effort from the user, without guessing at meanings.

- **Complete sentences (text widgets, notes, descriptions, anything with a `tone:` flag): decide, do not ask.** Rewrite every informal, instructional, figurative or vague sentence yourself, in full, in one pass. Do not stop to ask the user to approve a rewrite or to supply a missing fact.
  - Use the evidence in the dashboard: the other titles and labels, the chart's measures, the dataset SQL and the surrounding text.
  - Never invent facts. Where a rewrite would need a figure, region, period or cause the dashboard does not give, write the strongest neutral professional version that stays within the facts present, and list the gap as an open item.
  - Record each non-trivial rewrite and each such gap in the report-back (step 7), so the user can override any of them in one reply.
- **Word abbreviations and short forms (`acct_bal`, `region_cd`, `Rep`, `REV`) and protected terms: still ask.** Any doubt about what a short form stands for goes back to the user with AskUserQuestion (step 4). Never guess an abbreviation.
- **Originals:** `--write` on the original files stays the user's call.

## Brand rules (optional)

If a `branding/` folder exists next to `dashboards/`, check its state before step 3: run `python3 "$SKILL_DIR/../lvdash-design-review/scripts/brand_rules.py" status` when the `lvdash-design-review` skill is installed beside this one. Without it, read `branding/brand-rules.json` directly and use it only if `approval.status` is `"approved"` and the state is not `not_approved`; ignore the draft (`brand-rules.draft.md`). When the state is `needs_extraction` or `stale`, extract a draft and ask for approval as `lvdash-design-review/references/branding.md` describes (if that skill is not installed, say that brand rules could not be extracted and carry on without them).

With approved rules, they sit on top of the style guide:

- **Terms.** Write each `preferred` term exactly as given. Remove or replace each `avoid` phrase, using its `use_instead` wording where there is one. The script cannot do this: make the edits in the judgment pass (step 5) with `apply`. Pass a preferred term's words to `--keep` only when the dry run shows the script re-casing them wrongly; `--keep` leaves words untouched, so it does not fix a brand term written in the wrong case.
- **Case.** If the rules set `title_case` to `"sentence"`, run step 3 with `--no-titlecase` (the script's default re-cases titles and headings to title case, which would break the brand rule) and put titles in sentence case yourself in step 5. If it is `"title"`, or not set, keep the default.
- **Voice.** Apply the `voice` rules when you rewrite sentences in step 5 (for example the brand's person, voice and tone). Where a brand voice rule conflicts with the style guide's default (such as third person), the brand rule wins; list each departure in the report.
- **Abbreviations are still asked about** (step 4), whatever the brand rules say, unless the brand rules define the abbreviation (then use that meaning and record it).
- Never change anything the brand rules do not cover, and report which brand rules you applied.

## Workflow

Copy this checklist and tick items off as you go:

```
Progress:
- [ ] 1. Find the files
- [ ] 2. Ask about protected terms (--keep) if any look like proper nouns
- [ ] 3. Dry run: report plus fixed copies in dashboard_verbiage_fix/
- [ ] 4. Ask the user to confirm short forms (abbreviations only); settle sentence-level gaps yourself
- [ ] 5. Judgment pass: rewrite every flagged or unprofessional string in full (applying approved brand terms and voice)
- [ ] 6. Verify the fixed copies
- [ ] 7. Report back
```

1. **Find the files** under the dashboards directory (default `dashboards/`, recursive).
2. **Ask about protected terms** only if the text appears to contain brand or place names the spelling rules would change (for example "Centre Street"). Pass them with `--keep Centre,Colour`.
3. **Dry run the mechanical fixes** and review the output (this first run has no `--meanings` yet, so its copy holds mechanical fixes only: do not hand it to the user as finished):

   ```bash
   python3 "$SKILL_DIR/scripts/lvdash_text.py" fix dashboards
   ```

   (Add `--no-titlecase` when approved brand rules ask for sentence-case titles; see "Brand rules".)

   Each change shows the JSON path, where it is on the dashboard (page, then the widget title or the heading of the text box), before, after and the rules applied. The run saves a CSV report named after the dashboards and the date, for example `Sales Dashboards - Wording Fixes (Proposed) - 2026-11-16.csv`, with `page` and `location` columns, and writes the fixed set of dashboards to `dashboard_verbiage_fix/`; the last lines of output give both. Look for false fixes (a proper noun re-cased, a product acronym changed) and re-run with `--keep`.

   Lines marked `REVIEW` are not finished. They are only reported on the run that makes the change, so keep this CSV until the `--meanings` re-run in step 4 has replaced it (see the note there). Three kinds matter:
   - `short form(s) to confirm with the dashboard owner`: an abbreviation or column-style short form (`acct_bal`, `region_cd`, `Rep`, `REV`) whose meaning depends on the data. The script does not guess. The run ends with a **SHORT FORMS TO CONFIRM** block that groups them by term with likely meanings.
   - `tone: ...`: a sentence that is still informal, instructs the reader ("Look at ..."), addresses "you", or uses vague quantities after the mechanical swaps.
   - `auto-generated field name` and month-name notes: a raw field name or an ambiguous capitalization.
4. **Ask the user about short forms; settle sentence-level gaps yourself.**
   - **Short forms (ask).** For each term in the SHORT FORMS block, ask what it stands for with AskUserQuestion, offering the listed candidates plus "Other". Look at the dataset's SQL aliases and column names for evidence and mention it in the question (for example `c.c_acctbal AS acct_bal` suggests "Account Balance"); put the best-supported candidate first as the recommended option. Batch up to four terms per question. Apply every confirmed meaning everywhere that term appears, including chart legends, KPI labels and every page, so the dashboard uses one wording. Do this with `--meanings`, not by hand, in a single re-run with all confirmed terms, for example

     ```bash
     python3 "$SKILL_DIR/scripts/lvdash_text.py" fix dashboards --meanings "acct=Account,bal=Balance,cd=Code,rep=Representative,rev=Revenue" --report "<name of the step 3 CSV>"
     ```

     Pass `--report` with the exact file name the step 3 run printed (`Report -> ...`). The re-run starts from the originals, so its report repeats every change and every remaining `REVIEW` note with the confirmed meanings applied, and an explicit `--report` name replaces the step 3 file. Without it the script saves a second report named ` (2)` and the user ends up with two overlapping CSVs.

     This regenerates `dashboard_verbiage_fix/` with each term expanded in every title and label (axis labels, color legends, table columns, KPI labels). Do not answer the questions and then only report them: the answers must end up in the JSON. When the user's wording is not a one-word expansion (for example 'Region' instead of 'Region Code'), use the `apply` edits file for that string instead.
   - **Missing facts in sentences (do not ask).** If a good professional rewrite needs a figure, region, period or cause that the text does not give (for example "the center region has gone up a lot": which region, by how much, over what period), do not ask and do not invent. Look for the fact elsewhere in the dashboard first: a region, period or measure that the same page names. If it is not there, keep the original claim in neutral professional wording that states only what the text said (for example "Regional revenue has increased significantly."), and list it as an open item with the missing detail, so the user can supply it later.
5. **Judgment pass for tone and narrative, on the fixed copies.** List every display string with its path, then read them against the style guide:

   ```bash
   python3 "$SKILL_DIR/scripts/lvdash_text.py" extract dashboard_verbiage_fix -o strings.json
   ```

   The mechanical tone swaps (kinda to somewhat, "went up a lot" to "increased significantly") are a safety net, never the final wording. A synonym swap inside a casual sentence is still a casual sentence ("We are somewhat tracking the color of money" and "Look at the center region, it has increased significantly" are not acceptable). Every string with a `tone:` note, and every text widget and description that reads as casual, instructional, figurative or vague, must be rewritten as a whole sentence in a professional business register: a declarative statement of the finding, third person, active voice, present or past tense as the data requires, with precise terms in place of slang, idiom and hedges. Also apply the confirmed short-form meanings here, and rewrite remaining raw labels into plain readable names. Rewrite every flagged or casual sentence yourself in this pass, without asking; never leave one for the user to fix. Apply any approved brand terms and voice (see "Brand rules" above). Then follow "Judgment rules" in the style guide: descriptive title-case titles, plain-language labels, narrative one-to-three-sentence descriptions and text widgets that state the insight and why it matters. Keep facts unchanged; never invent numbers or causes. Write the rewrites to an edits file with `old` so stale edits are skipped, then dry run and write them into the copies:

   ```bash
   python3 "$SKILL_DIR/scripts/lvdash_text.py" apply dashboard_verbiage_fix edits.json
   python3 "$SKILL_DIR/scripts/lvdash_text.py" apply dashboard_verbiage_fix edits.json --write
   ```

   These save `... - Wording Rewrites (Proposed)` and `(Applied)` reports in the same way.
6. **Verify** the copies (check that every confirmed answer is in the JSON, including legends and KPI labels, not only in your report): re-run `fix` on them without writing; it should report no changes. Any `REVIEW` item that remains means a string is still unprofessional or a short form is still unconfirmed: resolve it (rewrite a sentence now; ask about an abbreviation) or list it as open if it needs a fact you do not have. Confirm each file is still valid JSON, and compare the copies with the originals (for example `git diff --no-index --stat dashboards dashboard_verbiage_fix`).

   ```bash
   python3 "$SKILL_DIR/scripts/lvdash_text.py" fix dashboard_verbiage_fix --no-report
   ```
7. **Report back** with the report CSVs, the `dashboard_verbiage_fix/` folder, the number of strings changed per file, the short-form meanings the user confirmed, a short list of the sentences you rewrote on your own (old and new wording, so the user can override any in one reply), and an **Open items** list (facts the dashboard does not give, such as the region, size and period behind a claim). Replacing the originals is the user's call: when they ask, copy the files from `dashboard_verbiage_fix/` over `dashboards/` (after the `git status` check above), or run `fix dashboards --write` and `apply dashboards edits.json --write`.

## Examples

Mechanical fix, dry run output (for a dashboard whose text widget says `LOOK AT MAY!!!` and `We're kinda tracking the colour of money!!`, with a table column `acct_bal`):

```
dashboards/sales.lvdash.json  pages[0].layout[4].widget.spec.frame.title
   at Sales Overview › 'QTLY_REV by region' (bar chart) › title
   - 'QTLY_REV  by region'
   + 'Quarterly REV by Region'   [abbreviation expanded, code-style name, spacing, title case]  REVIEW: short form(s) to confirm with the dashboard owner: 'REV' (Revenue, Review, Revision)
dashboards/sales.lvdash.json  pages[1].layout[4].widget.spec.encodings.columns[9].displayName
   at Order Detail › 'Order detail' (table) › displayName label
   - 'acct_bal'
   + 'Acct Bal'   [code-style name, title case]  REVIEW: short form(s) to confirm with the dashboard owner: 'Acct' (Account), 'Bal' (Balance)
dashboards/sales.lvdash.json  pages[0].layout[1].widget.multilineTextboxSpec.lines[0]
   at Sales Overview › Text box starting 'LOOK AT MAY!!!'
   - 'LOOK AT MAY!!!'
   + 'Look at may.'   [capitalization, punctuation]  REVIEW: check capitalization of 'May', 'March' or 'August' (a month name or an ordinary word); tone: informal wording was only swapped mechanically; tone: starts by instructing the reader; state the insight instead; rewrite the whole sentence in a professional register (a synonym swap is not enough)
dashboards/sales.lvdash.json  pages[0].layout[0].widget.multilineTextboxSpec.lines[1]
   at Sales Overview › Text box starting 'LOOK AT MAY!!!'
   - "We're kinda tracking the colour of money!!\n"
   + 'We are somewhat tracking the color of money.\n'   [US spelling, punctuation, tone: contraction expanded, tone: informal wording]  REVIEW: tone: informal wording was only swapped mechanically; tone: hedging or filler wording; state the point directly; rewrite the whole sentence in a professional register (a synonym swap is not enough)

SHORT FORMS TO CONFIRM WITH THE DASHBOARD OWNER (3): the script did not guess these meanings.
   'acct': Account  - 1 place(s), e.g. order_detail › 'Order detail' (table) › displayName label
   'bal': Balance  - 1 place(s), e.g. order_detail › 'Order detail' (table) › displayName label
   'rev': Revenue, Review, Revision  - 1 place(s), e.g. Sales Overview › 'QTLY_REV by region' (bar chart) › title

5 change(s), 4 item(s) with a REVIEW note, in 1 file(s); dry run, nothing written (use --write).
Report -> sales - Wording Fixes (Proposed) - 2026-11-16.csv
Fixed copies -> dashboard_verbiage_fix/ (1 file(s), 1 with changes); originals unchanged
```

All four `REVIEW` items need the judgment pass. The user confirms the three short forms (step 4: `acct_bal` is Account Balance, `REV` is Revenue, `MAY` is the month), and the intro sentence is rewritten by Claude in full without asking, not left as a synonym swap. `REVIEW` notes are only raised on the run that makes the change, so keep the report CSV (column `needs_review`) from the run that made the changes. After the `--meanings` re-run, that is the single replaced CSV.

Edits file for the judgment pass (`extract` gives the paths and current text). A `file` value can name the original or the copy: when it does not match a scanned path, the unique file name is used.

```json
[{"file": "dashboards/sales.lvdash.json",
  "path": "pages[0].layout[0].widget.spec.frame.title",
  "old": "Quarterly REV by Region",
  "new": "Quarterly Revenue by Region"},
 {"file": "dashboards/sales.lvdash.json",
  "path": "pages[0].layout[1].widget.multilineTextboxSpec.lines[0]",
  "old": "Look at may.",
  "new": "Revenue spiked in May after the new marketing campaign launched."},
 {"file": "dashboards/sales.lvdash.json",
  "path": "pages[1].layout[4].widget.spec.encodings.columns[9].displayName",
  "old": "Acct Bal",
  "new": "Account Balance"}]
```

A `file` value can be a full or relative path; a bare file name must be unique among the scanned files or the edit is skipped as ambiguous.

## Options

- `fix --keep Word1,Word2`: leave words untouched.
- `fix --meanings acct=Account,bal=Balance`: confirmed short forms, expanded in every title and label (axis labels, color legends, KPI labels, table columns) in the same run.
- `fix --no-tone`: spacing, spelling and grammar only (contractions, informal words and filler stay).
- `fix --no-titlecase`: do not re-case titles.
- `fix --copies-dir DIR`: write the fixed copies somewhere other than `dashboard_verbiage_fix/`; `fix --no-copies`: no copies.
- `fix`/`apply --report file.csv`: choose the report name; `--no-report`: write no report. A default name that already exists gets ` (2)`, ` (3)` rather than being overwritten; an explicit `--report` name is overwritten, which is how the `--meanings` re-run in step 4 replaces the step 3 report.
- `extract -o file`: write all display strings with kind (`title`, `label`, `description`, `text`) to a file.
- Exit code: 0 on success; 1 if any file was skipped because it was not valid UTF-8 JSON (other files are still processed). A missing path or an empty folder is an error.

## Limits

- Grammar fixes are rule-based: a/an, duplicate words, capitalization, terminal periods, common typos. They do not parse sentences, so subject-verb agreement, tense and clause structure are handled in the judgment pass.
- Short forms and ambiguous abbreviations (Acct, Bal, Cd, Rep, Rev, Reg, Cat, Val and about 70 more, plus any unrecognized short or vowel-less token such as a code-style name) are flagged for the owner to confirm, not expanded, because the right word depends on the dataset.
- Tone is checked by pattern (informal words, instructions to the reader, "you", vague quantities, exclamation marks). The script cannot judge idiom or figurative language on its own, so the judgment pass reads every text widget and description, not only the flagged ones.
- Raw field names that look like functions (`sum(revenue)`) are flagged, not renamed: give them a readable label in the judgment pass.
- The copies folder holds the script's output only. If you place other files in `dashboard_verbiage_fix/` (for example a renamed copy for upload), later `fix` runs scan them too and they are not updated.
- Text widgets keep their markdown structure: headings, lists, links and images, code spans, fenced and indented code blocks (left untouched), table rows (only the cell text is fixed), raw HTML lines and two-space line breaks.
