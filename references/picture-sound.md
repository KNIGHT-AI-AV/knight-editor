# Picture, sound and type

## Set the image before styling it

1. For every camera record sensor or profile if known, shooting gamut and transfer, data levels, white balance, frame timing, field order, rotation, lens and stabilization. Confirm the actual interpretation on scopes. A missing tag means unknown. A monitor LUT can make a log original look finished. A display transform applied twice can crush color.
2. Pick a reference viewing condition and a representative hero frame per setup. In Resolve choose either a managed project with correct clip input spaces and one output transform, or a deliberate node pipeline. Document the choice. Respect RAW decode settings. Check waveform, RGB parade, vectorscope, real references and calibrated viewing when possible. Compare the export in its intended player.
3. Work from technical noise repair and primary balance to shot matching, selective corrections, shared look and output trim. Treat skin, neutral objects, shadows and highlights as separate checks. In mixed lighting, preserve purposeful hue differences. Do not neutralize a colored light as though it were a white card.
4. Inspect the transition into and out of a shot in motion. Match perceived exposure and contrast first. Check clipped channels, black floor, hard edges, flicker, banding, noise crawl and clipped practical lights. Toggle bypass at delivery resolution. A still that matches can flicker on the next beat.
5. Stabilize only after finding the viable range. Compare translation, similarity and perspective. Watch corner bending, crop, foreground parallax and wobbling verticals. If the fix harms detail, shorten, use an alternate angle, or keep deliberate handheld movement. Sharpen last and inspect at 100 percent.

## Recompose for each canvas

Choose the composition after rotation and pixel aspect correction. For fill, source pixels per output pixel are `min(source_width / target_width, source_height / target_height) / zoom`. Its reciprocal is enlargement. The extraction area divided by full source area estimates how much context survives.

A 1920 × 1080 wide source filling 1080 × 1920 needs roughly 1.78× linear enlargement and retains about 32 percent of the image, before stabilization. A better source may solve sharpness while still losing the other person. Overlay the crop on the native frame and watch the destination full size.

- Mark where the eye needs to be at entry, action apex, extremes and exit. Include the hands, instrument, product or listener when the relationship matters. Keep lead room. Do not follow every head bob with the virtual camera.
- Prefer a native angle, then a compact single-subject action, then a deliberate timed reframe. Keyframe with dwell at both ends. For a wide two-person moment, try a response cut or a designed moving two-up only when simultaneous information matters. Never distort one axis.
- The plan accepts the union of protected rectangles. When no static crop can preserve them, re-edit or keyframe in the host. Track the active speaker across the full shot and recheck occlusions. Crop approval covers that exact version.
- Test destination controls with a current device overlay, including captions and right-side actions. A generic safe margin is only a starting point. Recheck type after every format change.

## Rhythm, sound and phase

Build sources into named buses for dialogue, production sound, intended ambience, music and effects. Keep camera guides available for sync. Disable their route to the print bus unless their sound is deliberately part of the cut. Solo the final route. Check nested sequences, alternate channels, hidden bus sends and player audio track selection.

For sync, compare distant windows. If the camera starts two seconds into the master, place its zero at master +2 seconds. Inspect a slate, clap, consonant or impact at both ends. A fixed offset needs a slip. Linear drift needs a measured sample-clock correction. A discontinuity needs a new sync segment. Missing mouth positions cannot be reconstructed by a duration match.

For music, choose a usable phrase and mark pickups, downbeats, fills, silence and releases by ear. Listen against the cut rather than snapping every image. Put a hand strike on a transient, anticipation just before it or reaction just after it. Preserve a longer take when its movement supplies the rhythm. Check grid residuals across the whole passage. A correct BPM can be half a beat out of phase.

**Two-track handoff**

- Select two compatible phrase boundaries. Avoid overlapping lead vocals or two sustained competing bass lines. Mark a common beat count, local BPM and cue times in seconds. Use generous handles.
- The `bridge` tool integrates a smooth tempo change across the shared beats, uses a shared stereo alignment search for short overlap-add windows and blends with sine/cosine gains. Eight beats from 136 to 118 BPM occupy about 3.78 seconds. Both sources play during that interval. The result is an audition excerpt.
- Listen around the cut with each side isolated and together in stereo and mono. Listen for transient flams, pitch flutter, bass cancellation and extra gain. Move cues before fixing with EQ. If necessary exchange bass on a downbeat, shorten the overlap, or hand off on a clean stop. Rebuild in Fairlight or the approved DAW for final automation. Verify picture timing after a tempo change.
- For dialogue, protect intelligibility, edit at natural breaths, fill unintended holes with appropriate authorized room tone, and ride music under speech. For music-only edits, carry intended sound through picture cards and chapter breaks. Distinguish a composed rest from missing audio.

Measure the delivered encode, including integrated loudness, true peak, mono behavior, onset and tail. Choose the actual destination specification. Reference comparison is most useful against a duration-matched stereo print, after all intended processing. Correlation can stay high with a quiet contaminant. Check residuals and listen. Never source protected music from an external downloader.

## Motion, looping and written words

Choose one visual logic from the material. Reuse a movement, a sight line, a graphic shape, a sound pickup or an advancing action. Test the untreated cut first. Avoid preset reveals with no relation to the image. Still frames require a clear editorial reason and permission when the brief requires live motion.

For a seamless loop, mark a moving action mid-gesture, use the latter part as the opening and lead into the earlier part at the end. The last frame should advance naturally to the first. Check direction, velocity, motion blur, luminance and color across the join. Align musical phase, eliminate a duplicate boundary frame and listen for codec padding. Preview three repeats on the actual device. An intentional visual jump can work if the rhythm lands.

When deliberately treating a rough shot, give it a reason and visual boundaries. Preserve moving action. Add grain, halation, cadence or an archival frame only after cutting away unusable portions. Check compression on texture and faces. Texture cannot restore lost detail.

For copy, preserve exact approved spelling, punctuation and line order. Time phrase changes to spoken emphasis or musical accents, then test readability silently. Avoid competing text during an important action. Use restrained size contrast, a stable baseline and sufficient dwell at small size. Test dynamic logo color against the actual patch behind the mark. Smooth changes over a shot, clamp contrast, respect brand colors and avoid flashing inversions. Render only approved assets.

For end cards, separate the title close from credits. Group roles by hierarchy and verify preferred spellings and order. Darken and soften moving backgrounds locally if needed. Keep the text sharp, check the longest line at phone size and time a cold read. Continue or resolve music intentionally through the last visible frame.
