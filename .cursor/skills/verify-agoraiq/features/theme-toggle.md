# Theme toggle

The Workbench shell exposes a Light/Dark theme toggle that flips `data-theme` on the document and updates the toggle button label without reloading the SPA.

## Sub-features

- `theme-markup` serves the toggle control in the Workbench HTML shell.
- `theme-toggle` switches between Light and Dark labels via `#theme-toggle`.

## How to get to it (user POV)

- Open any Workbench view.
- Click the top-right control labeled `Dark Mode` / `Light Mode` (`aria-label="Toggle Light and Dark theme"`).

## Driving it with verify-agoraiq

Preconditions:

- `verify-agoraiq doctor` reports `ok: true`.

- **Confirm shell markup.** Run `verify-agoraiq http GET /` (treat body as HTML string). Assert the document includes `id="theme-toggle"` and `data-theme-toggle="1"` and `aria-label="Toggle Light and Dark theme"`.
- **Browser toggle (when a browser harness is available).** Open `base_url` from doctor, click the theme toggle twice. Observe `html[data-theme]` alternating `light`/`dark` and the button text swapping between `Dark Mode` and `Light Mode`. Capture screenshots before and after as proof.
- **HTTP-only fallback proof.** If no browser is available, save the HTML shell evidence as `theme-shell.html` and report browser toggle as unverified with precondition `browser harness unavailable` — do not claim the interactive toggle passed.

## Gotchas

- Theme state is client-side; REST APIs will not reflect the active theme.
- Do not confuse Observatory `explorer.html` theme (separate air-gapped file) with the Workbench toggle.
- A markup-only check proves the control ships; it does not prove click behavior.
