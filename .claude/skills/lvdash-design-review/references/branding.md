# Brand rules: extraction, approval and use

Optional. When a `branding/` folder next to `dashboards/` holds an organization's brand documents, the skills turn them
into a small, reviewed rules file and check dashboards against it. Nothing here is specific to one brand: the same
schema and the same steps apply to any brand guide.

## Why a reviewed rules file

Brand documents differ widely in layout and wording. Reading them freshly on every run would give different answers
from run to run. So Claude reads them **once** and writes the result as a short Markdown file in a fixed template. A
person reads, edits and approves that file. Approving it builds the JSON the checks use. From then on every check reads
only the approved rules, and a script (not Claude) does the matching and the contrast math. Claude's judgment is confined
to the extraction, and the review exists to catch its mistakes.

```
branding/
  <brand documents>              PDF, DOCX, Markdown, text or HTML
  brand-rules.draft.md           written by Claude: the file you read, edit and approve (never used for checks)
  brand-rules.md                 the approved Markdown, unchanged from what you approved
  brand-rules.json               built from brand-rules.md at approval; the only file the checks read. Do not edit it
```

Keep `branding/` out of git unless the documents may be shared (the repository's `.gitignore` lists it). A pipeline
that only runs the review needs just the approved `brand-rules.json`.

## States (`python3 "$SKILL_DIR/scripts/brand_rules.py" status`)

| State | Meaning | Brand checks | What to do |
|---|---|---|---|
| `no_branding_folder` | No folder | Off, silently | Nothing |
| `no_documents` | Folder has no supported documents | Off | Say so |
| `needs_extraction` | Documents, no approved rules, no matching draft | Off | Extract a draft (below) |
| `draft_invalid` | The draft cannot be read | Off | Run `validate`; it lists each problem with its line. Fix it |
| `pending_approval` | A draft matches the documents | Off until approved | Ask the person to approve |
| `ready` | Approved rules match the documents | **On** | Use them |
| `stale` | Documents changed since approval | On, with a warning | Extract a new draft and review the diff |
| `not_approved` | `brand-rules.md` or the JSON changed after approval | Off | Review it, then approve again |
| `invalid` | The JSON does not validate | Off | Approve again from the Markdown |

Every time a skill runs, run `status` first. When it reports `needs_extraction` or `stale`, extract a draft
automatically without being asked; the approval step below still stops for the person.

## Extracting a draft (Claude)

1. Read the documents: `python3 "$SKILL_DIR/scripts/brand_rules.py" text branding -o <scratch>/brand.txt`
   (PDF pages are marked `----- page N -----`; use them for citations). If a document is mostly images and the text
   has no colors, ask the person for the values instead of guessing.
2. Write `branding/brand-rules.draft.md` in the template below. Rules:
   - **Only what the documents say.** Copy values; never invent, round or "improve" them. Anything uncertain goes under Notes.
   - **Every row has a Source** (document, page or section) so the reviewer can check it.
   - **Colors need a hex value.** Take it from a hex or RGB value the document gives. A color named only by a name,
     Pantone or CMYK value goes under "Colors without a usable hex" with the reason; never convert or guess.
   - **Use only the template.** If something does not fit a table (for example logo clear space), it is a row under
     "Manual checks", not a new section.
   - **Conflicts between documents** are not resolved by you: list both values under Notes and ask the person which wins.
   - **Defaults you chose** (tolerance, contrast ratios) keep "assumed" set to yes so the reviewer sees they are not from the documents.
   - The `## Settings` rows you cannot support from the documents keep their defaults; a title case you did not find is `none`.
3. `python3 "$SKILL_DIR/scripts/brand_rules.py" validate branding/brand-rules.draft.md` (it reports each problem with its
   line number, and checks that the rules survive being written back as Markdown), fix any errors, then
   `... stamp branding/brand-rules.draft.md` (records the documents' hash so the draft can be matched to them).
4. If approved rules already exist (a re-extraction), show `... diff branding/brand-rules.md branding/brand-rules.draft.md`.

## Approval (the person)

Point the person at `branding/brand-rules.draft.md` (they can read and edit it as it is) and summarize it: brand name;
the palette (names and hex); fonts; terms to prefer and avoid; voice rules; manual checks; **assumptions**,
**unresolved colors** and **conflicts**. The person may edit the file, or ask you to. After any edit run `validate`
again. Then ask with AskUserQuestion: approve, or what to change. Only after the person approves run
`... approve branding/brand-rules.draft.md --by <name>` (default: the OS user). It validates, builds `brand-rules.json`,
keeps the file you approved as `brand-rules.md`, and removes the draft. It refuses if the documents changed after the draft
was made. Never approve on your own. If they defer, carry on without brand checks and say in the report that the rules are pending.

## The template

The draft is Markdown with fixed sections, each a table or list. The title is `# Brand rules: <brand name>`, and a
marker comment `<!-- lvdash-brand-rules v1 sources_sha256=... -->` follows it (`stamp` maintains it). Blank lines,
blockquotes (`> ...`, used for the generated review notes) and HTML comments are ignored; anything else the reader
cannot place is an error with a line number, never silently skipped. Write a literal `|` in a cell as `\|`.

| Section | Content |
|---|---|
| `## Settings` | Table `Setting \| Value`. Fixed settings: tint tolerance (hue degrees, saturation points, lightness points, where it applies, whether it is assumed), minimum contrast for chart marks and text, `Title case` (`title`, `sentence` or `none`) and its source, chart color notes |
| `## Colors` | `Name \| Hex \| Role \| Pantone \| CMYK \| Source`. Role is primary, secondary, neutral, accent, positive, negative or warning. Hex is `#RRGGBB` (a lower-case hex is accepted and normalized) |
| `## Colors without a usable hex` | `Name \| Reason \| Source` |
| `## Color meanings` | `Meaning \| Hex \| Applies to \| Source`. "Applies to" is a comma-separated list of category values (for example `at risk, risk`). Only when the documents define fixed meanings |
| `## Avoid color pairs` | `Foreground \| Background \| Note \| Source`: combinations the brand says not to use |
| `## Chart colors` | A list of hex values in order of preference: `- #002F6C` (text after the hex is ignored) |
| `## Fonts` | Two tables under `### Approved` (`Name \| Family \| Use \| Source`, substitutes included) and `### Forbidden` (`Name \| Reason \| Source`) |
| `## Terms` | `Kind \| Text \| Use instead \| Source`. Kind is `Preferred` (a name written exactly this way) or `Avoid` (a phrase the brand asks not to use) |
| `## Voice` | `Rule \| Source`: tone-of-voice rules, applied by Claude |
| `## Manual checks` | `Topic \| Check \| Applies to \| Source`. "Applies to" is `dashboard`, `page` or `image`. Things a person must look at, such as logo use or photography |
| `## Notes` | A list of anything a reviewer should know: conflicts, assumptions, gaps |

A complete, fictional example is `examples/branding-sample/brand-rules.md` (approved, with its built `brand-rules.json`)
and its source `acme-brand-guide.md`. `python3 brand_rules.py render rules.json -o rules.md` converts an older JSON draft.

## The brand rules

| Rule | What it checks | How |
|---|---|---|
| BRD-01 | Chart, counter and text-box colors against the palette; a tint within the tolerance is accepted | Script |
| BRD-02 | Brand colors with too little contrast on white (marks 3:1, text 4.5:1) or in a pair the brand lists as bad | Script |
| BRD-03 | A color the brand ties to a meaning is used for that meaning, and only for it | Script, only if `color_meanings` exist |
| BRD-04 | Fonts set in text boxes against the approved and forbidden lists | Script; the theme font is not in the file, so it stays manual |
| BRD-05 | Preferred terms written exactly, and avoid-phrases, in titles, labels, descriptions, page names and text boxes | Script |
| BRD-06 | Titles follow the brand's case convention | Script, only if `title_case` is set |
| BRD-07 | Text follows the brand voice | Claude (judgment); the wording is fixed with `lvdash-verbiage-fix` |
| BRD-M# | The `manual` items | Person, on the Manual review sheet |

A rule that cannot be checked is shown on the **Brand rules** sheet as "Not checked" with the reason, never as a pass.
Widgets that use the workspace or default theme have no colors in the file; the **Color coverage** sheet lists them.

**Precedence.** Accessibility wins over the brand: a brand color or pair that fails contrast or color-blind safety is
flagged with the closest brand alternative (BRD-02, and a note on COL-03), never waved through. COL-05 (same meaning,
same color) still applies on top of BRD-03.

**Brand findings have their own score** (Brand score, Brand suggestions on the Summary sheet). They never change the
main score, and the main counts exclude them.

## Using the rules in the judgment pass (BRD-07)

When rules are `ready` or `stale`, read the page names, titles, descriptions and text boxes against `voice` and flag
sentences that depart from it (for example passive sentences where the brand asks for active voice). Append them with
`scripts/append_suggestions.py` using rule `BRD-07`, category `Brand`, and quote the voice rule's id and source.
Suggest the wording; do not edit the dashboard.

## Limits

- Only colors written into the dashboard file can be checked. Dashboards on the default or workspace theme show
  "Not checked" for colors; check the rendered dashboard.
- The approval is only as good as the review. A wrong hex value that is approved is applied everywhere.
- The Markdown reader is strict on purpose: a malformed row is an error with a line number, never a silent skip.
- Documents change: `stale` means the approved rules still apply but no longer match the documents.
