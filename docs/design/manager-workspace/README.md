# Manager Workspace prototype (archive)

Archive of the Claude Design prototype that the Manager Workspace is restyled to (RF-13,
plan step 14) and that RF-15 brings the screen closer to. Standalone Claude Design closes on
2026-12-14, so the files are kept here.

These files are a reference, not product code: nothing in `web/` imports them, and they are
not part of the build or the tests. To see the prototype, serve this folder over HTTP and open
`Manager Workspace.dc.html` (for example `python -m http.server 8123 --bind 127.0.0.1` from
this folder). It loads `support.js` from the same folder, React and Babel from `unpkg.com`
(network needed) and the Hanken Grotesk font from Google Fonts. That is the prototype's own
behaviour; the product self-hosts the font and loads nothing from third parties.

## Origin

- Claude Design project: "Manager Workspace Prototype", id `08d27d67-84ef-4908-9c06-14439d6b7f7a`.
- The three files are the owner's own download of the project (the "Manager Workspace Prototype"
  folder), copied byte for byte on 2026-12-09. They replace an earlier copy of the main file made
  by reading it through DesignSync, which was an older version of the prototype.
- Line endings are LF and `.gitattributes` turns off line-ending conversion for this folder, so
  the bytes stay as listed below.

| File | Bytes | sha256 |
|---|---|---|
| `support.js` | 69150 | `8fe7df74405f3c55f49b7249c74ea1397e65d07dea2b1bd3b4a489bec2e28cbe` |
| `Manager Workspace.dc.html` | 43444 | `41458426f901a85b408b1eed88576a49c35a79d2f2aecf3defd8e829dbbc1420` |
| `Design System.dc.html` | 12377 | `f117148b9480973d4577697acc3194e377bb99d953abb6ce1a2786f9a43d747a` |

The current `Manager Workspace.dc.html` differs from the earlier copy only by a "▶ Reproduzir
demonstração" button and its `demo()` method, which play the whole flow by themselves (typing,
loading, READY, a decision, the debug footer). The product has no equivalent and does not need one.

## Not copied from the prototype

The product follows the prototype's look, not its data or behaviour: sample names, rule and
event names, the 30 s timeout text, the non-blocking conflict wording and the 403 wording are
different in the product (see the RF-13 spec, "not copied from the prototype").

## How the product compares today

See `fidelity-gap.md` (measured differences, 2026-12-09) and the screenshots in `fidelity/`.
