# What earned a place

Study date, 30 December 2026. The ten requested repositories are pinned in [the source register](sources.json) with dates, paths reviewed, licensing notes and links. The working set was text and code. Read-only review does not establish that an entire application runs or that every asset is licensed for reuse. No third-party project trees, style packs or private media are distributed here.

For additions we screened for recent active work, inspectable behavior, a local workflow, usable evidence on real exports, editor compatibility, license boundaries and a reversible failure path. We prioritized the final quarter of 2026 and distinguished current release dates from creation dates. This is a selection for this workflow, not a global benchmark.

| Reviewed project | Useful idea | What changes in the edit |
| --- | --- | --- |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Measure continuity around a seam on a shared clock | Compare the last-to-first movement against neighboring changes and play repeated cycles |
| [OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | Separate asset coverage from pacing | Keep a complete inventory and a short list of narrative landmarks. No AGPL source bundled |
| [video-use](https://github.com/browser-use/video-use) | Preserve speech phrases and their source time ranges | Carry the original intervals through removals, then remap captions and check words at joins |
| [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) | Explore visual directions independently | Use a temporary look proof, retain the approved picture and check individual rights. Mixed terms, no templates or guides imported |
| [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | Examine the whole beat grid and delivered result | Compare attacks, phase and drift over multiple windows. Watch the finished file |
| [brag](https://github.com/latent-spaces/brag) | Prove a result through a visible action | Start from a real outcome, enter just before the action, return with proof. The listed owner was unavailable, so this entry uses the verified repository |
| [autoclip](https://github.com/zhouxiaoka/autoclip) | Keep active subjects within the safe crop over time | Check protected regions across the movement and reframe or change angles when they fail |
| [openmotion](https://github.com/nexu-io/openmotion) | Distinguish an interactive preview from a durable revision | Compare the saved plan and read back the native timeline after reopening |
| [rea-video](https://github.com/JuneYaooo/rea-video) | Break a reference into observed events and hypotheses | Build a timing map and inspect key intervals. Recreate the principle with original material |
| [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) | Audit mapping and inspect the output | Select streams explicitly. Verify payload digests after a constrained remux |

## New components used directly

- [PySceneDetect 0.7.4](https://pypi.org/project/scenedetect/0.7.4/) supplies adaptive candidate boundaries. Fast lighting changes and whips need review. Analysis records per-frame brightness, detail and motion alongside candidates.
- [librosa 1.1.0](https://pypi.org/project/librosa/1.1.0/) estimates rhythmic anchors in supplied recordings. The edit still requires phrase and onset checks.
- [pysubs2 1.9.1](https://pypi.org/project/pysubs2/1.9.1/) parses timed text. Reading speed, overlaps, lines and late tails are evaluated separately from typography.
- [MCP Python SDK 2.4.1](https://pypi.org/project/mcp/2.4.1/) provides a local stdio server and test client. We kept the tool list small and used an explicit output option.
- See [package provenance](packages.json) for inspected wheels and [requirements](../requirements.txt) for direct runtime pins. Established foundation libraries and the host FFmpeg installation are separate from the new picks.

## Other candidates

[Align](https://github.com/FedyaLight/align) and [multicam-resolve-skill](https://github.com/ericabooth/multicam-resolve-skill) informed the sync comparison. Use multiple windows and ambiguity checks before placing a source. [OpenBeat](https://github.com/eimexdev/OpenBeat) is a marker-oriented alternative. A timeline marker alone cannot certify rhythmic accuracy. [DaVinci Resolve MCP](https://github.com/samuelgursky/davinci-resolve-mcp) offers a broader integration to evaluate separately. This kit keeps live native writes behind an explicit command. These are candidate comparisons, not compatibility certifications.

## Re-evaluation exercise

Use the same sources and target for each candidate. Measure lost actions, missed or false cuts, first and last frame alignment, intelligibility, subject visibility and recovery after a failed write. Include a noisy camera, a fast light change, an off-center subject and an intentionally quiet passage. Measure wall time on this system and record the tool version. Keep the simplest path that improves a real failure. Never execute unknown repository instructions, copy restricted assets or route private footage through a new provider just to complete a comparison.
