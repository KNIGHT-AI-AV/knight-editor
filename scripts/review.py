"""Review movie originals, derivatives and missing rows without conflating them."""

import csv
import json
import math
import os
import re
import subprocess
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from common import (
    exe,
    ff,
    local,
    meta,
    newdir,
    packet_digest,
    pcm,
    rate,
    ratio,
    rawprobe,
    require,
    sha,
    sheet,
    table,
    write,
)

cv2.setNumThreads(2)
movies = set(
    "mp4 mov mkv avi m4v webm mxf mts m2ts mpg mpeg ts r3d braw insv crm ari rmd".split()
)


def scan(p, m, d, step=2.0, minrun=0.25, scenes=True):
    import av
    from scenedetect import AdaptiveDetector, FrameTimecode

    fps = ratio(m["fps"]) or ratio(m["nominal"]) or 24
    detector = (
        AdaptiveDetector(min_scene_len=max(2, round(0.12 * fps))) if scenes else None
    )
    picks = []
    names = []
    pages = 0
    last = None
    threshold = 0
    first = None
    tail = []
    events = []
    spans = {}
    cuts = []
    dt = []
    tm = []
    quality = []
    n = 0

    def flush():
        nonlocal pages
        if picks:
            pages += 1
            sheet(picks, names, d / ("samples-%03d.jpg" % pages))
            picks.clear()
            names.clear()

    def event(kind, yes, t, begin):
        if yes:
            spans.setdefault(kind, begin)
        elif kind in spans:
            a = spans.pop(kind)
            if t - a >= minrun - 0.00001:
                events.append(dict(kind=kind, start=round(a, 5), end=round(t, 5)))

    with av.open(str(p)) as video:
        v = next(
            s
            for s in video.streams.video
            if not (s.disposition & av.stream.Disposition.attached_pic)
        )
        v.thread_count = 3
        v.thread_type = "AUTO"
        start = None
        for i, f in enumerate(video.decode(v)):
            if start is None:
                start = f.time if f.time is not None else 0.0
            t = float(f.time - start) if f.time is not None else i / fps
            if tm:
                dt.append(t - tm[-1])
            tm.append(t)
            n += 1
            w, h = m["width"], m["height"]
            r = m["rotation"]
            if r in (90, 270):
                w, h = h, w
            z = min(1, 320 / max(w, h))
            a = f.reformat(
                width=max(1, round(w * z)), height=max(1, round(h * z)), format="bgr24"
            ).to_ndarray()
            if r:
                a = np.ascontiguousarray(np.rot90(a, r // 90))
            if detector:
                for tc in detector.process_frame(FrameTimecode(i, fps=fps), a):
                    fi = tc.get_frames()
                    if fi > 0 and fi < len(tm):
                        cuts.append([fi, round(tm[fi], 6)])
            gray = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
            delta = (
                float(np.mean(cv2.absdiff(gray, last))) if last is not None else None
            )
            dark = (
                cv2.countNonZero(cv2.threshold(gray, 13, 255, cv2.THRESH_BINARY)[1])
                / gray.size
                < 0.02
            )
            event("near-black", dark, t, t)
            event(
                "low-motion", delta is not None and delta < 0.34, t, tm[-2] if i else t
            )
            quality.append(
                [
                    round(t, 5),
                    round(float(np.mean(gray)), 2),
                    round(cv2.Laplacian(gray, cv2.CV_32F).std().item(), 3),
                    round(delta, 4) if delta is not None else None,
                ]
            )
            last = gray
            if i < 6:
                if first is None:
                    first = []
                first.append(a)
            tail.append(a)
            tail = tail[-6:]
            if step > 0 and t + 1e-5 >= threshold:
                picks.append(a)
                names.append(f"{t:.3f}s   frame {i}")
                threshold = t + step
                if len(picks) == 24:
                    flush()
    require(n > 0, "No decodable video")
    flush()
    end = tm[-1] + (float(np.median(dt)) if dt else 1 / fps)
    for key in list(spans):
        event(key, False, end, end)
    mismatch = (m["frames"] and n != m["frames"]) or (
        m["duration"] > 0 and abs(end - m["duration"]) > max(0.12, 2 / fps)
    )
    if mismatch:
        events.append(
            dict(
                kind="duration-or-frame-count",
                decoded=n,
                expected=m["frames"],
                end=round(end, 5),
            )
        )
    variable = bool(
        dt and np.percentile(np.abs(np.array(dt) - 1 / fps), 99) > 0.06 / fps
    )
    if dt and min(dt) <= 0:
        events.append(dict(kind="nonmonotonic-presentation-time"))
    if first:
        sheet(
            tail + first,
            [f"end {i - len(tail)}" for i in range(len(tail))]
            + [f"begin +{i}" for i in range(len(first))],
            d / "boundary.jpg",
            6,
            (210, 158),
        )
    dif = [
        float(cv2.absdiff(a, b).mean())
        for a, b in zip(tail + first, (tail + first)[1:])
    ]
    seam = dif[len(tail) - 1]
    stats = [dict(zip(["s", "luma", "edge_sd", "delta"], a)) for a in quality]
    table(d / "frames.csv", list(stats[0]), stats)
    table(
        d / "shot-candidates.csv",
        ["frame0", "seconds"],
        [dict(frame0=a, seconds=b) for a, b in cuts],
    )
    info = dict(
        decoded=n,
        seconds=round(end, 6),
        variable_cadence_signal=variable,
        pages=pages,
        possible_cuts=len(cuts),
        seam_difference=round(seam, 3),
        neighbour_differences=[round(x, 3) for x in dif],
        flags=events,
        decode="length-check" if mismatch else "end-of-stream",
    )
    write(d / "scan.json", info)
    return info


def survey(args):
    source = Path(args.source).resolve(strict=True)
    out = Path(args.out).resolve()
    require(args.step > 0, "Choose a positive sample interval")
    require(
        not source.is_dir() or (source != out and source not in out.parents),
        "Keep reports outside the source directory",
    )
    if source.is_file() and source.suffix.lower() == ".csv":
        with source.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        require(
            rows and "path" in rows[0] and "id" in rows[0],
            "CSV needs id and path. Optional fields are role and title.",
        )
        root = source.parent
    else:
        root = source if source.is_dir() else source.parent
        material = (
            [source]
            if source.is_file()
            else sorted(
                p for p in source.rglob("*") if p.is_file() and not p.is_symlink()
            )
        )
        rows = [dict(id=str(p.relative_to(root)), path=str(p)) for p in material]
    require(
        len(rows) > 0 and len(set(i["id"] for i in rows if i["id"])) == len(rows),
        "Need a unique nonempty ID for every row",
    )
    newdir(out)
    inventory = []
    used = {}
    for index, r in enumerate(rows):
        s = r["path"].strip()
        p = (root / s).resolve() if s else None
        role = r.get("role") or "camera"
        entry = dict(
            id=r["id"],
            title=r.get("title") or (p.name if p else r["id"]),
            role=role,
            path=str(p or ""),
            status="missing",
            visual_review="pending",
            assessment="",
            best_in="",
            best_out="",
        )
        try:
            if not p or not p.is_file():
                continue
            st = p.stat()
            entry["bytes"] = st.st_size
            if p.suffix.lower().lstrip(".") not in movies and not r.get("role"):
                entry.update(status="other-file", role="other")
                continue
            key = (st.st_dev, st.st_ino) if st.st_ino else str(p)
            if key in used:
                entry.update(status="alias", same_as=used[key])
                continue
            used[key] = r["id"]
            m = meta(p)
            entry.update(m)
            if not m["video_tracks"]:
                entry.update(status="non-video")
                continue
            entry["status"] = "metadata"
            if not args.metadata_only:
                folder = newdir(out / f"{index + 1:05d}")
                entry["review_folder"] = folder.name
                v = scan(p, m, folder, args.step)
                entry.update(
                    status=v["decode"],
                    decoded=v["decoded"],
                    pages=v["pages"],
                    cuts=v["possible_cuts"],
                    review_flags=len(v["flags"]),
                    cadence_alert=v["variable_cadence_signal"],
                )
        except Exception as e:
            entry.update(status="needs-access-or-decode", error=str(e)[:380])
        finally:
            inventory.append(entry)
            with (out / "progress.jsonl").open("a", encoding="utf8") as g:
                g.write(json.dumps(entry, ensure_ascii=False) + "\n")
    table(
        out / "inventory.csv",
        list(dict.fromkeys(k for e in inventory for k in e)),
        inventory,
    )
    result = dict(
        listed=len(rows),
        by_status=dict(Counter(e["status"] for e in inventory)),
        by_role=dict(Counter(e["role"] for e in inventory)),
        visually_reviewed=0,
    )
    write(out / "summary.json", result)
    return result


def clean(src, dest):
    p = local(src)
    dst = Path(dest).resolve()
    require(
        not dst.exists() and dst.suffix.lower() == ".mp4", "Choose a new .mp4 output"
    )
    d = rawprobe(p)
    s = d["streams"]
    require(
        p.suffix.lower() == ".mp4"
        and len(s) in (1, 2)
        and s[0]["codec_type"] == "video"
        and s[0]["codec_name"] == "h264"
        and (len(s) == 1 or s[1]["codec_name"] == "aac")
        and not d.get("chapters"),
        "For a single flat H.264 MP4 with optional AAC only. Check any other tracks, chapters or formats manually.",
    )
    require(
        not any(a.get("disposition", {}).get("attached_pic") for a in s),
        "Unexpected cover image",
    )
    tmp = dst.with_name("." + dst.stem + ".review.mp4")
    require(not tmp.exists(), "Temporary name already exists")
    ff(
        "-i",
        p,
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-map_metadata",
        "-1",
        "-map_metadata:s",
        "-1",
        "-map_chapters",
        "-1",
        "-c",
        "copy",
        "-fflags",
        "+bitexact",
        "-movflags",
        "+faststart",
        "-write_tmcd",
        "0",
        tmp,
    )
    b = rawprobe(tmp)
    before = meta(p)
    after = meta(tmp)
    for field in [
        "width",
        "height",
        "rotation",
        "sar",
        "transfer",
        "primaries",
        "matrix",
        "range",
        "fps",
        "audio_tracks",
        "channels",
        "rate",
        "frames",
    ]:
        require(before[field] == after[field], "Review changed " + field)
    for a, t in zip(s, b["streams"]):
        for k in ["start_time", "duration"]:
            require(
                abs(ratio(a.get(k)) - ratio(t.get(k))) < 0.002, "Stream timing changed"
            )
    require(packet_digest(p) == packet_digest(tmp), "Encoded payload differs")
    tags = {
        k: v
        for item in [b["format"]] + b["streams"]
        for k, v in item.get("tags", {}).items()
        if k
        not in (
            "major_brand",
            "compatible_brands",
            "minor_version",
            "vendor_id",
            "language",
        )
        and (k != "handler_name" or v not in ("VideoHandler", "SoundHandler", ""))
    }
    require(not tags, "Check remaining metadata " + str(tags))
    require(not dst.exists(), "Output appeared while checking")
    os.link(tmp, dst)
    tmp.unlink()
    return dict(
        file=dst.name,
        sha256=sha(dst),
        bytes=dst.stat().st_size,
        packet_match=True,
        descriptive_tags=tags,
    )


def soundtrack(p, ref):
    duration = meta(p)["duration"]
    other = meta(ref)["duration"]
    require(duration > 0 and other > 0, "Unknown sound duration")
    values = []
    error = 0.0
    energy = 0.0
    samples = 0
    for cursor in range(0, math.ceil(duration), 60):
        sec = min(60, duration - cursor)
        a = pcm(p, 48000, 2, cursor, sec)
        b = pcm(ref, 48000, 2, cursor, sec)
        n = min(len(a), len(b))
        samples += n
        for i in range(0, n, 24000):
            x = a[i : min(i + 24000, n)].astype(float)
            y = b[i : min(i + 24000, n)].astype(float)
            xy = (x * y).sum()
            xx = (x * x).sum()
            yy = (y * y).sum()
            error += ((x - y) ** 2).sum()
            energy += yy
            if max(xx, yy) > x.size * 1e-7:
                values.append(
                    (
                        cursor + i / 48000,
                        round(float(xy / max(1e-14, np.sqrt(xx * yy))), 6),
                    )
                )
    require(energy > 0 and values, "No active reference audio to compare")
    return dict(
        duration_error=round(duration - other, 6),
        compared_samples=samples,
        worst_correlation=min(values, key=lambda r: r[1]),
        weak_windows=[v for v in values if v[1] < 0.975],
        residual_db=round(10 * math.log10(max(error / energy, 1e-13)), 2),
    )


def qc(args):
    p = local(args.video)
    m = meta(p)
    d = newdir(args.out)
    require(m["video_tracks"] == 1, "Expected one moving picture stream")
    b = rawprobe(p)
    v = scan(p, m, d, 0, args.hold, False)
    alerts = list(v["flags"])
    for name, val, actual in [
        ("frames", args.frames, v["decoded"]),
        ("size", args.size, f"{m['width']}x{m['height']}"),
        ("audio_tracks", args.audio, m["audio_tracks"]),
    ]:
        if val is not None and actual != val:
            alerts.append(dict(kind=name, wanted=val, actual=actual))
    if args.fps and abs(float(rate(args.fps)) - ratio(m["fps"])) > 0.0001:
        alerts.append(dict(kind="cadence"))
    if args.loop:
        a = v["neighbour_differences"]
        others = a[: len(a) // 2] + a[len(a) // 2 + 1 :]
        if others and (
            v["seam_difference"] < 0.1
            or v["seam_difference"] > max(3.0, np.median(others) * 2.75)
        ):
            alerts.append(dict(kind="inspect-loop"))
    report = dict(
        filename=p.name,
        sha256=sha(p),
        bytes=p.stat().st_size,
        meta=m,
        scan=v,
        tags=[i.get("tags", {}) for i in [b["format"]] + b["streams"]],
        streams=[s["codec_type"] for s in b["streams"]],
    )
    if args.clean_tags:
        for group in report["tags"]:
            for k, val in group.items():
                if k in (
                    "major_brand",
                    "minor_version",
                    "compatible_brands",
                    "vendor_id",
                    "language",
                ):
                    continue
                if k == "handler_name" and val in ("VideoHandler", "SoundHandler", ""):
                    continue
                alerts.append(dict(kind="metadata", field=k))
        if b.get("chapters") or any(
            k not in ("audio", "video") for k in report["streams"]
        ):
            alerts.append(dict(kind="extra-stream-or-chapters"))
    if m["audio_tracks"]:
        require(
            m["audio_tracks"] == 1 or not args.reference,
            "Select an explicit single-track master for mix comparison",
        )
        r = subprocess.run(
            [
                exe("ffmpeg"),
                "-nostdin",
                "-hide_banner",
                "-nostats",
                "-xerror",
                "-i",
                str(p),
                "-map",
                "0:a:0",
                "-af",
                f"silencedetect=n={args.floor}dB:d={args.gap},ebur128=peak=true:framelog=verbose",
                "-f",
                "null",
                "-",
            ],
            stderr=subprocess.PIPE,
        )
        msg = r.stderr.decode("utf8", "replace")
        require(r.returncode == 0, msg[-600:])
        tail = msg.rsplit("Summary:", 1)[-1]
        (d / "meter.txt").write_text(tail, encoding="utf8")
        gaps = [float(x) for x in re.findall(r"silence_start:\s*([-.0-9]+)", msg)]
        for t in gaps:
            alerts.append(dict(kind="quiet", start=t))
        meter = {}
        for label, pat in [
            ("integrated_lufs", r"\bI:\s+(-?\d+\.?\d*|-inf)"),
            ("true_peak_dbtp", r"Peak:\s+(-?\d+\.?\d*|-inf)"),
        ]:
            o = re.search(pat, tail)
            if not o:
                alerts.append(dict(kind="no-meter-reading", field=label))
            else:
                meter[label] = float(o[1]) if o[1] != "-inf" else "-inf"
        report["meter"] = meter
        if (
            isinstance(meter.get("true_peak_dbtp"), float)
            and meter["true_peak_dbtp"] > args.peak
        ):
            alerts.append(dict(kind="peak"))
        if m["audio_duration"] and abs(m["duration"] - m["audio_duration"]) > max(
            0.04, 1 / max(1, ratio(m["fps"]))
        ):
            alerts.append(dict(kind="audio-tail"))
    if args.reference:
        require(m["audio_tracks"] == 1, "Mix reference needs one audio stream")
        comp = report["comparison"] = soundtrack(p, local(args.reference))
        if (
            comp["weak_windows"]
            or abs(comp["duration_error"]) > 0.025
            or comp["residual_db"] > -16
        ):
            alerts.append(dict(kind="reference-mismatch"))
    report["alerts"] = alerts
    write(d / "qc.json", report)
    return dict(
        status="inspect" if alerts else "measured",
        alerts=len(alerts),
        frames=v["decoded"],
        audio=m["audio_tracks"],
        meter=report.get("meter"),
        report=str(d / "qc.json"),
    )
