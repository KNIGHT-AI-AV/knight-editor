# Knight Editor

**A local editing skill, a Resolve timeline builder and a small MCP server for reviewing a cut.**

Start with a camera folder and a brief. Find the useful moments, make a frame-accurate decision list, compare the crop to the original, and check the file that a viewer actually gets. The included exercise makes a four-second sequence without any customer footage or sign-in.

[Editing field guide](references/editing.md) · [Picture and sound](references/picture-sound.md) · [All commands](references/operations.md) · [Editor connections](references/editors.md) · [Final review](references/review.md)

## Try it with two moving test charts

Use Python 3.13 and local FFmpeg and FFprobe with libx264 and AAC. The tested setup used Windows, Python 3.13.7 and FFmpeg 8.0.1. Put the executables on PATH or set `VES_FFMPEG` and `VES_FFPROBE`. Run in a new checkout. Use a short local path on Windows.

```sh
python -m venv .venv
```

Activate with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in a POSIX shell. You can also run the environment's Python executable directly.

```sh
python -m pip install -r requirements.txt
python scripts/studio.py doctor
python scripts/selftest.py lab
python scripts/test_bridge.py lab/test.json
python scripts/studio.py premiere lab/test.json --out premiere-test
```

Open **lab/conform/review.mp4**. The direction changes at frame 36 and returns at frame 65. At 24 fps the picture ends at frame 96 exclusive. The sound is intentionally quiet test noise. Compare **lab/test.json** to [the example](assets/example.json). Each shot has a source, an in point, a frame count and a reason. The tests also create intentionally bad files. Run them in a fresh folder each time.

## Pick a starting point

| I want to… | Start here |
| --- | --- |
| Use this as an agent skill | Place the repository in a folder named `knight-editor` under your client's skills directory. For Codex use `~/.codex/skills/knight-editor`. Start a fresh session and invoke `$knight-editor` |
| See what was actually reviewed | `survey` generates an inventory, contact sheets, motion data and cut candidates. Human review starts pending |
| Catch an aggressive vertical crop | `plan --proof` shows the original and crop at three times. Protect important regions and inspect the full movement |
| Build an editable Resolve sequence | `resolve` preflights a plan. The explicit `--create` path writes picture and one optional stereo print into a new project from an empty workspace |
| Use Premiere | `premiere` writes legacy Final Cut Pro XML plus a CSV checklist for import. The file is round-trip checked in Python. Premiere host acceptance remains unverified |
| Connect an MCP client | [Use the stdio configuration](references/editors.md#local-mcp). Select one plan. Enable new XML writes only when needed |
| Check a music transition | `beats`, `sync` and `bridge` find cue candidates, compare clocks and render a tempo-ramped audition from supplied audio |
| Test the export | `qc` checks a real decode, sound, metadata and loop boundary. `clean` checks encoded stream hashes after a narrow MP4 tag cleanup |

## A useful first prompt

> Use $knight-editor. Survey all listed sources and distinguish unavailable, decoded and visually reviewed media. Build a short proof of the strongest action on the requested canvas. Explain what the crop loses, keep the sound isolated and tell me which decisions still require playback. Leave the live project untouched until the review is complete.

## Tested scope

The native exercise on Resolve Studio 21.2 used three cuts, two generated 720p sources, one stereo print and a fresh project. The saved project reopened with the expected edit positions. An H.264 export decoded to 96 frames and the two largest image changes landed at 36 and 65. These are timing and routing checks. Color equivalence, subjective quality and different host versions require their own checks.

This is a skill and command-line toolkit. It does not install an editor plug-in. The writer handles straightforward cuts. Use the host for color management, RAW, VFR conform, speed changes, motion design and final mixing. The tools operate on trusted files. XML, project backups, contact sheets and reports can contain private paths and material. Keep them local. The optional MCP client may have its own data policies.

## Contribute

Open an issue or pull request with a synthetic reproducer, exact version, expected frame range and observed result. Exclude personal data, real client clips, local paths and credentials. Test the positive result and a failure case. Maintainers review merges and releases.

[Blank field log](assets/field-log.md) · [Source comparison](references/tool-study.md) · [License](LICENSE)

Built by Knight AI+AV with assistance from Codex. Independent of the editor vendors. MIT applies to this project's original files. External software, references and media retain their own terms.
