# Wording style guide for dashboard text

Based on dashboard typography, labeling and annotation practice and US business-writing norms. Self-contained: no other document is needed.

## What counts as user-facing text

Edited: page names (`pages[].displayName`), widget titles and descriptions (`spec.frame.title`, `spec.frame.description`),
axis, legend and column labels (`displayName`, `title` inside `encodings`), text-widget markdown
(`multilineTextboxSpec.lines[]`), dataset display names (hygiene only).

Never edited: `queryLines` (SQL), `fieldName`, `expression`, `name` ids, `datasetName`, color values, category
`value` strings in `mappings`, `scale`, `format`, URLs, backtick code, `{{parameters}}`.

## Mechanical rules (applied by `lvdash_text.py fix`)

| Area | Rule |
|---|---|
| Spacing | One space between words; no space before `, . ; : ! ?`; a space after commas and sentence ends; no padding inside parentheses; no leading or trailing spaces. Markdown indentation and a deliberate two-space line break are kept. |
| Spelling | US English: colour to color, centre to center, analyse to analyze, organisation to organization, labelled to labeled, grey to gray, whilst to while, programme to program, and so on. Common typos corrected. |
| Grammar | Duplicate words removed ("the the"); a/an agreement; sentence-initial capital; standalone "i" to "I"; full sentences in descriptions and paragraphs end with a period; `&` becomes "and". |
| Titles | Title case (small words such as of, by, and the stay lowercase, except first and last); no ALL CAPS; snake_case and camelCase become spaced words; unambiguous abbreviations expanded (Qtly to Quarterly, Amt to Amount). Acronyms (KPI, YTD, SQL, FY25) keep their case. Short forms whose meaning depends on the data (Acct, Bal, Cd, Rep, Rev, Reg, Val and more, or any unrecognized short token) are **not** expanded: they are flagged for the owner to confirm. |
| Tone | Contractions expanded (do not, it is); informal words and phrases swapped (kinda to somewhat, went up to increased); filler such as "really", "very", "basically" removed; exclamation marks become periods; emoji removed; shouting (ALL CAPS) lowercased to sentence or title case. |

Use `--keep Word1,Word2` for brand names or proper nouns that must be left alone (for example a place called "Centre Street").

## Judgment rules (done by Claude, then applied with `apply`)

The script flags these with `REVIEW`; it does not rewrite them. A mechanical synonym swap is a safety net, not a finished edit.

0. **Confirm short forms first.** Never expand `acct_bal`, `region_cd`, `Rep`, `REV` and similar by guesswork. Ask the user what each stands for (offer the candidates the script lists and any evidence from the dataset's SQL aliases), then use that one wording everywhere the term appears: titles, axis labels, legends, table columns and text. This applies to word abbreviations only; complete sentences are rewritten without asking (rules 1, 2 and 6).
1. **Professional register.** Write as a business analyst would for an executive audience: a declarative statement of the finding, third person, active voice, no slang, idiom, hype, humor, hedging or second-person chatter. Replace casual words with precise ones, and rewrite the whole sentence when the problem is its construction rather than one word.
   - Never leave an instruction to the reader ("Look at ...", "Check out ...", "Notice ..."); state what the data shows instead.
   - Never leave figurative language ("the color of money", "through the roof") or vague amounts ("a lot", "huge", "stuff"); use the measure and, where known, the size.
   - Preferred wording: went up / gone up a lot → increased significantly (better: increased by N percent); went down → decreased; kinda / sort of → drop the hedge; big / huge → substantial, or the figure; stuff / things → the specific item; get better → improve; figure out → determine; check out → review.
2. **Narrative.** Text widgets and descriptions say what the viewer is looking at and why it matters, in complete sentences, active voice, present tense. Lead with the insight, then the context. One to three sentences; the guide limits annotations to 1-3 per chart and "a sentence or less" for each callout.
   - Weak: `rev by reg q1`
   - Better title: `Quarterly Revenue by Region (Q1 2025)`
   - Weak description: `shows sales`
   - Better description: `Revenue by region for the current quarter, ranked highest to lowest, to show where growth is concentrated.`
   - Weak callout: `LOOK AT MAY!!!`
   - Better callout: `Revenue spiked in May after the new marketing campaign launched.`
   - Weak intro: `We're kinda tracking the colour of money this quarter!!`
   - Mechanical output (not acceptable as final): `We are somewhat tracking the color of money this quarter.`
   - Better intro: `This page summarizes total revenue, order volume, and average order value by region.`
   - Weak note: `Look at the centre region, it has really gone up a lot.`
   - Mechanical output (not acceptable as final): `Look at the center region, it has increased significantly.`
   - Better note when the facts are not available (no region or figure on the dashboard): `Regional revenue has increased significantly.`
   - Better note when the facts are known: `Revenue in the Europe region increased 12 percent year over year, the largest gain of any region.`
3. **Titles.** Descriptive and specific: what is measured, for whom, and the period when relevant. Spell out abbreviations once confirmed. Under about 60 characters.
4. **Labels.** Axis and column labels are short readable names with units where helpful (`Total Revenue ($M)`). Hide an axis title instead of repeating the chart title. Replace raw names such as `sum(revenue)` with `Total Revenue`.
5. **Consistency.** Same term for the same concept on every page (customer vs client), one case convention for titles, one voice across text widgets.
6. **Facts are fixed, and missing facts are reported.** Never invent figures, causes, dates, regions or business meaning. When a professional rewrite needs a fact you do not have (which region, how much, over what period), look for it elsewhere in the dashboard; if it is not there, keep the original claim in neutral professional wording (for example `Regional revenue has increased significantly.`), do not pad it with made-up detail, and list it as an open item in the report. Do not stop to ask the user.
7. **Brand rules come first when they exist.** If approved brand rules are in use (`branding/brand-rules.json`), their preferred terms, avoid-phrases and voice rules take precedence over the defaults in this guide where they conflict (for example a brand that writes in the first person, or that spells its own name in a particular case). Everything else here still applies. Never invent a brand rule: use only what the approved file says, and list the brand rules you applied in the report.
