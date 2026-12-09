# Manager Workspace prototype (archive)

Archive of the Claude Design prototype that RF-13 restyles the Manager Workspace to
(plan step 14). Standalone Claude Design closes on 2026-12-14, so the files are kept here.

These files are a reference, not product code: nothing in `web/` imports them, and they
are not part of the build or the tests. Open `Manager Workspace.dc.html` in a browser
(it loads `support.js` from the same folder and the Hanken Grotesk font from Google
Fonts, which is the prototype's own behaviour; the product self-hosts the font).

## Origin

- Claude Design project: "Manager Workspace Prototype", id `08d27d67-84ef-4908-9c06-14439d6b7f7a`.
- Read on 2026-12-09 through the DesignSync `get_file` method (read only).
- The files are stored with LF line endings and `.gitattributes` here turns off line-ending
  conversion for this folder, so the bytes stay as listed below.

| File | Bytes | sha256 | How it was stored |
|---|---|---|---|
| `support.js` | 69150 | `8fe7df74405f3c55f49b7249c74ea1397e65d07dea2b1bd3b4a489bec2e28cbe` | Extracted by script from the saved tool result, byte for byte |
| `Manager Workspace.dc.html` | 42008 | `5a136558306d95b26e41dc1e09aaa8ff13bf47b32e28b2dcc7670bfef1f3be7c` | Transcribed from the inline tool result |
| `Design System.dc.html` | 12377 | `f117148b9480973d4577697acc3194e377bb99d953abb6ce1a2786f9a43d747a` | Transcribed from the inline tool result |

## Fidelity caveat

Only `support.js` is proven byte for byte. The two `.dc.html` files were small enough to
come back inline, so they were written out by the agent, not copied by a program. They were
checked structurally (balanced tags, the embedded script passes `node --check`, every template
variable exists in `renderVals`, the placeholder counts match), but a one-character difference
(a space or an accent) would not have been caught. If the exact bytes matter, download the two
files from the Claude Design project (or from its successor in Claude) and compare the sha256
above; replace the files if they differ.

## Not copied from the prototype

RF-13 follows the prototype's look, not its data or behaviour: sample names, rule and event
names, the 30 s timeout text, the non-blocking conflict wording and the 403 wording are
different in the product (see the RF-13 spec, "not copied from the prototype").
