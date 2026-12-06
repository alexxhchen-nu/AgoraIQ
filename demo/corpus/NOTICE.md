# Demo corpus: U.S. congressional hearings on artificial intelligence

`ai-hearings.jsonl` holds 233 speaker turns from three hearings, made with
`agora hearings --query "artificial intelligence" --count 3` on 2026-12-05.
The public demo page (`.github/workflows/pages.yml`) is built from this file.

| Package | Title | Turns |
| :--- | :--- | ---: |
| [CHRG-115hhrg30297](https://www.govinfo.gov/app/details/CHRG-115hhrg30297) | Game Changers: Artificial Intelligence Part II, Artificial Intelligence and the Federal Government | 64 |
| [CHRG-115hhrg31118](https://www.govinfo.gov/app/details/CHRG-115hhrg31118) | Game Changers: Artificial Intelligence Part III, Artificial Intelligence and Public Policy | 81 |
| [CHRG-118shrg52785](https://www.govinfo.gov/app/details/CHRG-118shrg52785) | Artificial Intelligence in Government | 88 |

## Rights

- Source: the official hearing transcripts published by the U.S. Government
  Publishing Office on [GovInfo](https://www.govinfo.gov).
- Statements by Members of Congress and federal officials are works of the
  U.S. Government and are not protected by copyright (17 U.S.C. § 105; see
  GovInfo's [Public Domain & Copyright Notice](https://www.govinfo.gov/about/policies)).
- Witness testimony is part of the official public record. GPO notes that
  government publications may include copyrighted material used with
  permission. Before committing, every included turn was searched for
  "copyright", "©", "all rights reserved", "reprinted with permission" and
  "used with permission"; none matched.
- If you hold rights in any passage and want it removed, open an issue.

## Privacy

- Speakers are recorded by role only (`chair`, `committee_member`,
  `witness`). Names that occur inside quoted speech are kept verbatim
  (owner decision, option A).
- Procedural turns under 40 words are dropped.
