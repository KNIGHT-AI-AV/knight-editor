"""Local recordings only. Measure before acting. No downloads or synthesis."""

import math

import numpy as np
from common import local, meta, newdir, pcm, rate, require, table, write
from scipy import signal


def beats(a):
    import librosa

    d = newdir(a.out)
    rate_ = 22050
    step = 256
    audio = pcm(a.source, rate_, 1, a.start, a.length).ravel()
    require(
        len(audio) > rate_ and np.max(np.abs(audio)) > 1e-5, "No usable signal in range"
    )
    env = librosa.onset.onset_strength(
        y=audio, sr=rate_, hop_length=step, aggregate=np.median
    )
    _, idx = librosa.beat.beat_track(
        onset_envelope=env, sr=rate_, hop_length=step, start_bpm=a.bpm, trim=False
    )
    require(len(idx) > 3, "Insufficient reliable pulse. Place manual marks.")
    times = np.asarray(idx) * step / rate_ + a.start
    slope, intercept = np.polyfit(np.arange(len(times)), times, 1)
    errors = times - (intercept + slope * np.arange(len(times)))
    r = rate(a.fps)
    rows = []
    for i, (t, frame) in enumerate(zip(times, idx)):
        rows.append(
            dict(
                pulse=i + 1,
                seconds=round(float(t), 6),
                frame0=round(t * float(r)),
                strength=round(float(env[frame]), 5),
                fit_error_ms=round(float(1000 * errors[i]), 2),
                mark="",
            )
        )
    table(d / "pulses.csv", list(rows[0]), rows)
    report = dict(
        estimated_bpm=round(float(60 / slope), 4),
        fitted_origin_s=round(float(intercept), 6),
        residual_p95_ms=round(float(np.percentile(abs(errors), 95) * 1000), 2),
        pulses=len(rows),
        basis="Estimated pulse. Confirm downbeat, meter, phrase, drift and half-time by ear.",
    )
    write(d / "tempo.json", report)
    return report


def sync(a):
    # Positive offset means the camera started later. Use masters and scratch tracks of the same performance.
    sr = 8000
    filt = signal.butter(3, [140, 2900], btype="bandpass", fs=sr, output="sos")

    def filtered(p, t=0, seconds=None):
        return signal.sosfilt(filt, pcm(p, sr, 1, t, seconds).ravel()).astype("float32")

    require(a.window > 0.5, "Short windows give unreliable offsets")
    master = filtered(a.master, a.search_start, a.length)
    cm = meta(a.camera)
    dur = cm["audio_duration"] or cm["duration"]
    require(dur > 1, "No scratch audio length")
    length = min(a.window, dur / 3)
    squared = np.r_[0.0, np.cumsum(master.astype(float) ** 2)]
    matches = []
    for t in np.linspace(0, max(0, dur - length - 0.02), 3):
        sample = filtered(a.camera, t, length)
        n = len(sample)
        require(n > sr * 0.4 and len(master) > n, "Increase the reference window")
        sample -= np.mean(sample)
        power = np.sum(sample * sample)
        require(power > 1e-7, "Scratch window has no waveform")
        co = signal.correlate(master, sample, mode="valid", method="fft")
        scale = np.sqrt(np.maximum(1e-10, power * (squared[n:] - squared[:-n])))
        values = np.abs(co / scale)
        ix = int(np.argmax(values))
        score = float(values[ix])
        values[max(0, ix - int(0.15 * sr)) : ix + int(0.15 * sr)] = 0
        matches.append(
            dict(
                camera_s=round(float(t), 6),
                offset_s=round(float(a.search_start + ix / sr - t), 6),
                match=round(score, 4),
                runner_up=round(float(np.max(values)), 4),
                polarity="normal" if co[ix] > 0 else "inverted",
            )
        )
    lag = [m["offset_s"] for m in matches]
    return dict(
        points=matches,
        median_offset_s=float(np.median(lag)),
        drift_s=round(lag[-1] - lag[0], 6),
        ambiguous=bool(
            any(
                m["match"] < 0.25 or m["match"] - m["runner_up"] < 0.04 for m in matches
            )
            or np.ptp(lag) > 0.03
        ),
        interpretation="Master time equals camera time plus offset. Verify by sight and sound.",
    )


def warp(x, positions, hop=1152, search=420):
    # One shared alignment for both channels, so the stereo image stays stable.
    n = len(positions)
    padded = np.pad(x, ((hop * 3, hop * 3), (0, 0)))
    mono = padded.mean(axis=1)
    taper = np.sin((np.arange(hop) / hop) * np.pi * 0.5)[:, None] ** 2
    out = np.zeros((n + hop * 2, 2), np.float32)
    last = None
    for j in range(0, n, hop):
        want = round(positions[j]) + hop * 3
        if last is None:
            ix = want
        elif abs(last + hop - want) < 3:
            ix = last + hop
        else:
            lo = want - search
            band = mono[lo : want + search + hop]
            old = mono[last + hop : last + 2 * hop]
            dot = signal.correlate(band, old, mode="valid", method="fft")
            energy = np.r_[0.0, np.cumsum(band.astype("float64") ** 2)]
            score = dot / np.sqrt(
                np.maximum((energy[hop:] - energy[:-hop]) * np.dot(old, old), 1e-11)
            )
            ix = lo + int(
                np.argmax(score - 0.16 * (np.arange(-search, search + 1) / search) ** 2)
            )
        part = padded[ix : ix + 2 * hop]
        if j:
            out[j : j + hop] += (part[:hop] - out[j : j + hop]) * taper
        else:
            out[:hop] = part[:hop]
        out[j + hop : j + 2 * hop] = part[hop:]
        last = ix
    return out[:n]


def bridge(a):
    # Constant tempo on either side of a smooth transition. Cues mark the first shared beat.
    import soundfile as sf

    d = newdir(a.out)
    sr = 48000
    require(
        30 <= min(a.from_bpm, a.to_bpm)
        and max(a.from_bpm, a.to_bpm) <= 300
        and 1 <= a.beats <= 128
        and 0 <= a.lead <= 180
        and 0 <= a.tail <= 180,
        "Check tempo, overlap and handles",
    )
    require(
        a.out_cue >= a.lead and a.in_cue >= 0, "Not enough incoming or outgoing lead"
    )
    span = a.beats * 120 / (a.from_bpm + a.to_bpm)
    nt = round(span * sr)
    lead = round(a.lead * sr)
    tail = round(a.tail * sr)
    u = np.arange(nt, dtype=float) / nt
    # Integral of smoothstep. Exact total beat count across the handoff.
    beat = span / 60 * (a.from_bpm * u + (a.to_bpm - a.from_bpm) * (u**3 - 0.5 * u**4))

    def track(file, cue, bpm, is_out, gain):
        start = cue - (a.lead if is_out else 0)
        need = a.beats * 60 / bpm + (a.lead if is_out else a.tail)
        clip = pcm(file, sr, 2, start, need + 0.15) * 10 ** (gain / 20)
        require(
            len(clip) >= round(need * sr),
            "Recording ends before a requested cue or tail",
        )
        pos = beat * (60 * sr / bpm)
        if is_out:
            pos = np.r_[np.arange(lead), pos + lead]
        else:
            pos = np.r_[pos, np.arange(tail) + a.beats * 60 * sr / bpm]
        return warp(clip, pos)

    left = track(a.outgoing, a.out_cue, a.from_bpm, True, a.gain_a)
    right = track(a.incoming, a.in_cue, a.to_bpm, False, a.gain_b)
    mix = np.zeros((lead + nt + tail, 2), np.float32)
    mix[:lead] = left[:lead]
    mix[lead + nt :] = right[nt:]
    theta = (np.pi * 0.5 * u)[:, None]
    mix[lead : lead + nt] = np.cos(theta) * left[lead:] + np.sin(theta) * right[:nt]
    gain = min(1.0, 0.79 / max(float(np.max(abs(mix))), 1e-9))
    mix *= gain
    sf.write(str(d / "transition.wav"), mix, sr, subtype="PCM_24")
    report = dict(
        frames_at_48k=len(mix),
        overlap_seconds=round(span, 6),
        shared_beats=a.beats,
        peak_trim_db=round(20 * math.log10(gain), 2),
        beat_s=[
            round(
                float(
                    a.lead + np.interp(v, np.r_[beat, a.beats], np.arange(nt + 1) / sr)
                ),
                6,
            )
            for v in range(a.beats + 1)
        ],
    )
    write(d / "bridge.json", report)
    return report


def captions(a):
    import pysubs2

    d = newdir(a.out)
    subs = pysubs2.load(str(local(a.source)), encoding="utf-8-sig")
    checks = []
    last = 0
    for num, line in enumerate(subs, 1):
        if line.is_comment:
            continue
        txt = line.plaintext
        dur = line.end - line.start
        cps = len("".join(txt.splitlines())) * 1000 / max(dur, 1)
        issues = []
        if line.start < last:
            issues.append("overlap or order")
        if line.start < 0 or dur <= 0:
            issues.append("invalid time")
        if a.length is not None and line.end > a.length * 1000:
            issues.append("past end")
        if len(txt.splitlines()) > a.lines:
            issues.append("lines")
        if not txt.strip():
            issues.append("empty")
        if cps > a.cps:
            issues.append("reading speed")
        if any(len(s) > a.chars for s in txt.splitlines()):
            issues.append("width estimate")
        checks.append(
            dict(
                cue=num,
                start_ms=line.start,
                end_ms=line.end,
                cps=round(cps, 1),
                warnings=", ".join(issues),
                text=txt,
            )
        )
        last = max(last, line.end)
    require(checks, "No caption cues")
    table(d / "caption-review.csv", list(checks[0]), checks)
    if a.srt:
        subs.save(str(d / "timing-copy.srt"), encoding="utf-8")
    return dict(cues=len(checks), flagged=sum(bool(s["warnings"]) for s in checks))
