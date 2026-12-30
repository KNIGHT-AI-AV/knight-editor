# Editor connections

## DaVinci Resolve

Use the installed Developer Scripting documentation matching the application build. Look for the local API under Help and Developer Documentation. Use an available local scripting connection. Do not enable network access, change the firewall, restart an occupied workstation or close a user's project. `RESOLVE_SCRIPT_API` may point at the Scripting directory containing Modules. Follow Blackmagic's local environment instructions for the library and interpreter on the current OS.

```sh
python scripts/studio.py state
python scripts/studio.py resolve lab/test.json --name "Review One" --out native-check
python scripts/studio.py resolve lab/test.json --name "Review One" --out native-build --create
```

State is read-only. The second command validates without a running host. The last command writes to the current project library. Use it only for an authorized new project from an empty Untitled Project, with no bins, clips, timelines or renders. Confirm workspace, drive mapping, color settings and project name. The writer refuses occupied projects and existing names. Use explicit timelines and media links for complex work in the UI.

1. Native mode accepts simple square-pixel, full-canvas SDR clips at a matching integer timebase. For static crops use the prepared plan or keyframe them in the Inspector on originals. For fractional rates, timecode offsets, multicam, linked channels and color management, create the timeline manually with the correct settings before importing.
2. Match import objects by full path. Avoid filename collisions. Treat source ranges as half-open and convert to the host's end convention. Add the timeline start frame to record positions. Use picture-only media for cuts. Import a single approved stereo print separately when supplied.
3. Read back actual source ranges, positions, track state and duration. Check the generated project and `verified.json`. Keep the DRP backup beside its relink map. A failure after project creation can leave a partial project. Preserve it, inspect the last successful step and retry under a fresh name.
4. For a synthetic lab only, `--create --lab-render` with a name starting `DRM_LAB_` attempts a short H.264 NVIDIA render, saves, closes and reopens the newly created project. This needs compatible hardware and preset support. Never assume that preset exists on another machine. The normal writer leaves rendering to the editor.
5. Watch the exported file. Verify the first and final frame of each event, count streams and compare the approved mix. Distinguish a timeline imported into Resolve from a grade, mix and render performed there.

## Adobe Premiere and other editors

```sh
python scripts/studio.py premiere lab/test.json --out exchange-01
```

The writer emits a legacy [Final Cut Pro XML interchange](https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/FinalCutPro_XML/Elements/Elements.html) sequence (xmeml version 5). It is a cuts-only import route. Modern FCPXML and a native Premiere project are different formats. Check the installed release against [Adobe's notes](https://helpx.adobe.com/premiere/desktop/whats-new/release-notes.html).

Open a fresh Premiere project. Use File > Import on `sequence.xml`, inspect translation warnings and open the imported sequence. Relink only to verified local media. For the supplied synthetic test, look for 24 fps, 1280 × 720, 96 frames, picture at 0, 36 and 65, source ins at 5, 12 and 44. Verify one stereo print represented by two channel references, left and right, with no doubled sound or camera scratch. Confirm both channels on meters. Host audio mapping varies. When in doubt, mute the imported audio, place the approved stereo WAV once at frame 0 and verify the export against that file.

Use the CSV to compare head, middle and tail against source and recheck durations, 1000/1001 clocks, nonzero timecode, color interpretation, scaling and levels in the actual host. Export and decode a proof before accepting. The XML contains absolute local URLs. Keep it private. It does not carry grades, transitions, titles, multicam state, keyframes, audio automation or editor-specific effects. Import inside Premiere remains a host test.

For other NLEs, map `cuts.csv` to the editor's native ingest mechanism. First prove a one-shot range and an adjacent reverse angle. Check frame-zero vs timeline origin, source timecode, inclusive out and track targeting. If only a render is available, label it as a reference. Never claim native project delivery from interchange alone.

## Local MCP

Use the official [Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk) with a stdio client. Set the command to your isolated Python binary and provide absolute arguments. Adapt the wrapper to your host. This example is read-only with respect to your plan and media.

```json
{
  "mcpServers": {
    "knight-editor": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["-B", "/absolute/path/to/knight-editor/scripts/editor_mcp.py", "/absolute/path/to/lab/test.json"]
    }
  }
}
```

The operator chooses one trusted local plan. Check all paths in it first. A plan is not a filesystem sandbox. The server can read media named in that plan and temporary reports are written locally. Tool responses can include free text and identifiers from the plan, so choose a client permitted to see that information. No arbitrary tool-supplied paths, terminal commands, uploads or live project edits. If the plan bytes change, review and restart. Do not replace media in place.

| Tool | What it returns |
| --- | --- |
| editor_notes | Revision digest, canvas, fps and intended audio |
| check_edit | Coverage totals, timing and stop flags |
| inspect_cuts | A page of decisions with source path fields omitted. first starts at 1 and count is capped at 50 |
| premiere_sequence | Only registered when `--exports /existing/local/folder` is appended at startup. Creates a new private subfolder with XML and reports |

Test in a real client with `python scripts/test_bridge.py lab/test.json`. Ask the agent to identify a framing risk and the affected shot before requesting any export. Turn off export access by removing the option and restarting the process. Disconnect the stdio client to end the server. A live Resolve mutation remains an explicit native operation.
