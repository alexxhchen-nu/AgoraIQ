# AgoraIQ Rich Document Ingestion & Stricter IRB PII Guidance

**Status:** EXECUTED (PR-B/C/D merged as #4/#5/#7; Workbench checkbox in v0.5.0).

## What changes

AgoraIQ today ingests `.txt`/`.md`/`.html`/`.htm`/`.json`/`.csv`/`.jsonl` with
HTML noise sanitization and custom column overrides. This plan adds **optional**
`.pdf` / `.docx` text extraction and **opt-in** stricter IRB name/entity
warnings without bloating the default install.

## Landing order & dependency graph

```text
main
 └─ PR-A  docs-already-in-flight may land independently
 └─ PR-B  optional extras + extractors          (branches from trunk)
      └─ PR-C  wire extractors into ingest        (waits on PR-B)
           └─ PR-D  opt-in IRB name warnings      (waits on PR-C; review-gated)
```

| PR id | Branches from | Depends on | Independent? | Review-gated? |
|---|---|---|---|---|
| **PR-B** `optional-doc-extras` | `main` | none | yes | no |
| **PR-C** `ingest-pdf-docx` | `main` after B | PR-B | no | no |
| **PR-D** `irb-name-warnings` | `main` after C | PR-C | no | **yes** (UX copy + false-positive policy) |

PR-A (README/HTML+columns docs) is unrelated and may merge any time.

---

## PR-B — Optional `[docs]` extras + extractor stubs

- [ ] Depends on: nothing (trunk)
- [ ] Files: `pyproject.toml`, `src/agoraiq/docs_extract.py` (new),
  `tests/test_docs_extract.py` (new), `README.md`, `README.zh-CN.md`
- [ ] One change: add optional dependency group `[docs]` (e.g. `pypdf`,
  `python-docx`) and pure functions `extract_text_from_pdf(path) -> str` /
  `extract_text_from_docx(path) -> str` that raise a clear
  `DocsExtraMissingError` when extras are absent.
- [ ] Result you see: `pip install -e ".[docs]"` imports succeed; without
  extras, calling extractors errors with install hint; core `pip install -e .`
  stays free of PDF/docx packages.
- [ ] Verification:
  - [ ] Unit: missing-extra error path; with extras mocked/installed, sample
        fixture PDF/docx returns non-empty text and no binary junk.
  - [ ] Live: in a clean venv without `[docs]`, `python -c "from agoraiq.pii
        import ingest_and_redact_corpus"` still imports; extractor call prints
        the install hint.
  - [ ] Perf: extract one ≤1 MB PDF fixture; wall time baseline on trunk N/A
        (new path). Fail if >5s on CI runners for that fixture (probe:
        `time python -c '...'`).

---

## PR-C — Wire PDF/DOCX into ingest pipeline

- [ ] Depends on: PR-B merged
- [ ] Files: `src/agoraiq/pii.py`, `src/agoraiq/cli.py` (help text only if
      needed), `tests/test_pii_and_codebook.py`, maybe `tools.py` verifier
      messages
- [ ] One change: extend `_SUPPORTED_SUFFIXES` with `.pdf`/`.docx`; for those
      suffixes call extractors, then existing
      `sanitize_markup_noise` → `redact_pii_text` pipeline; keep primary files
      read-only; SHA-256 still of raw bytes.
- [ ] Result you see: a corpus dir with `hearing.pdf` produces a
      `sanitized_text` record; missing `[docs]` yields a typed error naming
      `pip install "agoraiq[docs]"`; span-grounded coding still matches
      sanitized text.
- [ ] Verification:
  - [ ] Unit: `.pdf`/`.docx` ingest with fixtures; primary bytes unchanged;
        without extras raises docs-missing error.
  - [ ] Live: `agora code --dir <fixture_dir> --offline` on a dir containing
        one PDF fixture exits 0 with `[docs]` installed; without extras exits
        non-zero with install hint on stdout/stderr.
  - [ ] Perf: same ≤1 MB fixture through full ingest+redact; fail if >8s on CI
        (probe: timed `ingest_and_redact_corpus`).

---

## PR-D — Opt-in stricter IRB name/entity warnings (review-gated)

- [ ] Depends on: PR-C merged
- [ ] Files: `src/agoraiq/pii.py` or small `src/agoraiq/irb_warnings.py`,
  CLI flag e.g. `--warn-names`, web schema field, tests, bilingual README IRB
  note
- [ ] One change: when enabled, emit **warnings** (not silent rewrites) for
      likely person-name / high-risk entity patterns in sanitized text, with
      counts in the ingest summary. Default remains off. Do **not** auto-redact
      names in v1 (false positives destroy span grounding).
- [ ] Result you see: default ingest unchanged; with flag, summary includes
      `irb_warnings` counts; researchers can decide adjudication offline.
- [ ] Verification:
  - [ ] Unit: default path zero warnings field or empty; flag on fixture with
        known names increments counts; sanitized_text unchanged by warnings.
  - [ ] Live: `agora code --dir <fixture> --warn-names --offline` shows warning
        counts; without flag, no name-warning section. **Operator reviews**
        sample false-positive rate before merge.
  - [ ] Perf: warning scan on 100-doc fixture; fail if adds >20% wall time vs
        trunk baseline measured first on the same fixture
        (`time ingest_and_redact_corpus` before/after).

---

## Product calls that need the operator (no run settles these)

1. Accept optional `[docs]` extras vs vendoring a lighter pure-Python PDF path.
2. Confirm PR-D is **warn-only** (no auto name redaction) for v1.
3. Whether Workbench UI needs a checkbox for `--warn-names` in the same PR-D
   or a follow-up.

## What stays unproven until execution

- Real-world OCR-scanned PDFs (image-only) are out of scope; text-layer PDFs
  only unless a later PR adds OCR as another optional extra.
- Legal sufficiency of name warnings for any specific IRB protocol.
