# A review that catches things the timeline misses

## Four passes on the exported file

| Pass | What to do | Evidence to retain |
| --- | --- | --- |
| Picture only | Watch at speed. Look for empty holds, repeated angles, dead movement, losing a face or hand, shot-to-shot color jumps, flash frames and a weak ending. | Timecode, severity and likely source |
| Audio only | Listen on headphones and a small speaker. Check room bleed, doubled words, accidental guides, handoffs, rests, clipping, end decay and mono. | Routing, windows, intended print and exceptions |
| Combined | Watch without scrubbing. Does the first promise pay off? Can a first-time viewer read the copy, see the result and follow the geography? | Exact version and device |
| Technical | Decode the full master. Check dimensions, aspect, fps, frame count, channel count, loudness, transfer, metadata, title safety and captions. Inspect the flagged windows in context. | Report, decisions, newly rendered file hash |

## Diagnose before changing a cut

- **Static-looking live action.** Look at presentation timestamps, nearby frame differences, speed settings, source handles, stops at edit points and optical-flow failures. Compare a direct decode. A deliberate black title, long exposure or quiet close-up can trip the detector.
- **A bad insert.** Identify the subject at 1× speed with no explanation. Check the raw frame before the digital push, the source selection and any auto-reframe, preview scaling or player stretch. Replace a weak action instead of enlarging it again.
- **Music sounds doubled.** Inspect the actual file's streams and player selection. Mute the print and listen to every remaining path. A single stereo stream can contain a double mix. Compare an aligned decode to the intended print, inspect residuals, solo suspect sections and rebuild from isolated sources if necessary.
- **A name appears in playback.** Seek and play different files in the same player. Compare a decoded frame, subtitles, attached image, container title, stream title, filename and player overlay. A remux cannot change visible text in the pixels. Preserve approved credits and required attribution.
- **Different speed from the camera.** Check true PTS intervals, record frame rate vs capture rate, duration, audio clock, source timecode and drop-frame display. Evaluate sync at the middle and end after retiming. Frame interpolation can create invented motion and poor lips.
- **A delivery opens only for the sender.** Check the parent permissions, account and exact file. Verify through the intended recipient access pattern. A public link is inappropriate for a private delivery.

## Revision and recovery

Use the smallest revision that solves the observed problem. Save the previous project or export first. Keep versioned local working names, with clean client names only in the delivery folder. Compare shot decisions and mix paths with `compare`. It cannot detect an in-place replacement, changed audio under the same path, grade or host keyframes. Record content hashes and a viewing comparison too.

For each stop, record timestamp, cause, treatment and result. For each advisory, either fix or explain the intentional event. A detector threshold is a review aid. An unevaluated flag is open. Repeat affected tests on all versions sharing the change. Re-run on the exact files after renaming, remux or transfer.

Confirm destination, audience, authorization, filenames and expected count. Upload only the requested artifacts. Verify every object independently through metadata and a downloaded hash when possible. Distinguish private team access from anyone-with-link. Never put project databases, private source lists, local source paths, proxies, scripts or working titles inside a client handoff by default.

Record the project save, source roots, relink map, grades, fonts, dependencies, template rights and recovery steps privately. An exported project file may still depend on media. Test a new-open or import and a representative playback before retiring the working copy. Count unique allocation across roots and report missing volumes. Separate irreplaceable media and camera cards from rebuildable caches. A request for a size report is not a deletion instruction.
