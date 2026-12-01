# Pick 1 — small-corpus name warning review

- **Date**: 2026-12-01 (America/Chicago)
- **Mode**: gstack `/office-hours` Builder (open source / IRB ops)
- **Goal**: Turn on `--warn-names` on a small *real* folder, review samples,
  decide whether `--redact-names` fits the protocol for this corpus class.

## Corpus

Locator-built open-gov smoke folder (same shape as pick **2**):

| Doc | Source |
|-----|--------|
| `minimal_text.pdf` / `minimal_scan.pdf` | Repo fixtures |
| `mke_housing_authority_agenda.pdf` | Milwaukee Legistar `EventAgendaFile` |
| `mke_zoning_committee_agenda.pdf` | Milwaukee Legistar |
| `sf_board_packet_*.pdf` | SF Legistar gateway Agenda Packet PDFs |

Control: built-in `municipal_ai_hearings` with `--warn-names` → **0**
person-name-like hits (curated CC0 transcripts).

## Run

```bash
agora code --dir ./smoke_pdfs --offline --inductive --warn-names
# compare (optional):
agora code --dir ./out --dataset municipal_ai_hearings --offline --warn-names
```

Open-gov result (local scratch): **200** `person_name_like` warnings across
4 docs with text; candidates written to `irb_name_candidates.jsonl`.
`--redact-names` stayed **off**. Primary PDFs unchanged.

## Sample review (operator)

True-ish public-person spans (often officials / invitees on the public
record): e.g. `Jackie Burrell`, `Sharlen Moore`, `Howard Snyder`,
`N. Ellzey`, `W. Stamper`, `A. Coggs`, `E. Wells`.

Clear false positives / layout artifacts: `O. Box` (P.O. Box),
`Milwaukee\nMeeting`, `Vice Chair`, `Live Stream`, `Meeting Link`,
`Committee Item`, `Board Item`, `S. Housing`, `Cmte Board`,
`Ordinance\nResolution`.

Dry-check: running name redaction on the Housing Authority agenda text
replaced **80** spans (including FPs); title token `Chair` disappeared from
the rewritten string while institution phrases like `Housing Authority`
remained — evidence that blanket redaction **hurts** hearing coding on
agenda packets.

## IRB decision (this corpus class)

For **open government Agenda Packet / hearing PDFs** used as public-record
fieldwork:

1. Prefer **`--warn-names`** for review and Workbench IRB surfaces.
2. Keep **`--redact-names` off by default** — high FP rate + public-official
   names are usually *not* IRB-secret; rewriting damages quote/span utility.
3. Enable `--redact-names` only for **IRB-covered private** corpora (interviews,
   surveys with identifiers), after human review of `irb_name_candidates.jsonl`
   samples for that folder.

## Optional follow-ups (not blocking)

- Expand `_NAME_DENYLIST` / pair filters for agenda boilerplate
  (`Committee Item`, `Board Item`, `Live Stream`, `P.O. Box` patterns).
- Normalize newlines inside candidate samples before display.

## Out of scope

- Changing default CLI flags.
- Automating IRB approval.
