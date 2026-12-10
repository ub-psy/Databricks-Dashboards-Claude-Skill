# Brand rules: Acme Analytics (sample)

<!-- lvdash-brand-rules v1 sources_sha256=b1a6a64cfa79e2051274a613c96762894291c53126609f2a13cb591f4e75ccc4 -->

> **Review notes** (generated; ignored when this file is read)
> - The tint tolerance and contrast thresholds were not found in the documents; they are assumed defaults. Confirm or change them under Settings.
> - Palette: Sun Orange #F28C28 has 2.5:1 contrast on white, below 3:1 for chart marks; Acme Teal #1AA5A5 is the closest brand color in hue that passes.
> - Palette: Sky Blue #5DADE2 has 2.5:1 contrast on white, below 3:1 for chart marks; Slate #5F6B7A is the closest brand color in hue that passes.
> - Every row needs a Source (a page or section). To add a rule, add a row; to remove one, delete its row.
> - When it is right, approve it: python3 brand_rules.py approve <this file>. Editing it after approval cancels the approval.

## Settings

| Setting                                         | Value                                           |
| ----------------------------------------------- | ----------------------------------------------- |
| Tint tolerance: hue (degrees)                   | 8                                               |
| Tint tolerance: saturation (points)             | 25                                              |
| Tint tolerance: lightness (points)              | 25                                              |
| Tint tolerance: where it applies                | Chart series only; no gradients as backgrounds. |
| Tint tolerance: assumed, not from the documents | yes                                             |
| Minimum contrast: chart marks (ratio)           | 3.0                                             |
| Minimum contrast: text (ratio)                  | 4.5                                             |
| Title case                                      | sentence                                        |
| Title case: source                              | Acme brand guide, Typography                    |
| Chart color notes                               | Order of preference for chart series.           |

## Colors

| Name       | Hex     | Role      | Pantone | CMYK | Source                  |
| ---------- | ------- | --------- | ------- | ---- | ----------------------- |
| Acme Navy  | #1B2A49 | primary   |         |      | Acme brand guide, Color |
| Acme Teal  | #1AA5A5 | primary   |         |      | Acme brand guide, Color |
| Sun Orange | #F28C28 | accent    |         |      | Acme brand guide, Color |
| Sky Blue   | #5DADE2 | secondary |         |      | Acme brand guide, Color |
| Slate      | #5F6B7A | neutral   |         |      | Acme brand guide, Color |
| Charcoal   | #222222 | neutral   |         |      | Acme brand guide, Color |
| White      | #FFFFFF | neutral   |         |      | Acme brand guide, Color |

## Colors without a usable hex

_None_

## Color meanings

| Meaning  | Hex     | Applies to    | Source                  |
| -------- | ------- | ------------- | ----------------------- |
| At risk  | #F28C28 | at risk, risk | Acme brand guide, Color |
| On track | #1AA5A5 | on track      | Acme brand guide, Color |

## Avoid color pairs

| Foreground | Background | Note                     | Source                  |
| ---------- | ---------- | ------------------------ | ----------------------- |
| #FFFFFF    | #F28C28    | White text on Sun Orange | Acme brand guide, Color |
| #FFFFFF    | #5DADE2    | White text on Sky Blue   | Acme brand guide, Color |

## Chart colors

- #1B2A49  Acme Navy
- #1AA5A5  Acme Teal
- #F28C28  Sun Orange
- #5DADE2  Sky Blue
- #5F6B7A  Slate

## Fonts

### Approved

| Name  | Family | Use                  | Source                       |
| ----- | ------ | -------------------- | ---------------------------- |
| Inter | sans   | Everything           | Acme brand guide, Typography |
| Arial | sans   | Substitute for Inter | Acme brand guide, Typography |

### Forbidden

| Name          | Reason        | Source                       |
| ------------- | ------------- | ---------------------------- |
| Comic Sans MS | Never allowed | Acme brand guide, Typography |

## Terms

| Kind      | Text       | Use instead       | Source                  |
| --------- | ---------- | ----------------- | ----------------------- |
| Preferred | Acme Cloud |                   | Acme brand guide, Words |
| Avoid     | synergy    | 'combined effect' | Acme brand guide, Words |
| Avoid     | leverage   | 'use'             | Acme brand guide, Words |

## Voice

| Rule                                             | Source                  |
| ------------------------------------------------ | ----------------------- |
| Write plain, concise, active sentences and lead with the result. | Acme brand guide, Voice |

## Manual checks

| Topic                    | Check                                            | Applies to | Source                             |
| ------------------------ | ------------------------------------------------ | ---------- | ---------------------------------- |
| Logo use and clear space | If the logo is shown, is the clear space around it at least the height of the letter A? | dashboard  | Acme brand guide, Logo and imagery |
| Photography and icons    | Is only supplied photography and flat iconography used? | dashboard  | Acme brand guide, Logo and imagery |

## Notes

- Fictional sample brand for trying the brand checks.
