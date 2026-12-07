# Each Study is a visible folder; the ledger and keys stay hidden

Every **Study** lives in its own folder under `~/AgoraIQ/<study name>/`, so a
**Researcher** can find, back up and share their files in the file explorer.
Raw **Sources** inside it stay read-only. The provenance ledger and saved
keys remain in `~/.agoraiq/`, because they are machine state, not research
material. Runs recorded before this layout existed are grouped into a
read-only "early runs" **Study** rather than deleted or rewritten.

## Considered Options

- Keep everything under hidden `~/.agoraiq/`: rejected; researchers could not
  find their own files.
- Study folders anywhere the user types a path: rejected; paths do not exist
  in a hosted service (see ADR 0002).
