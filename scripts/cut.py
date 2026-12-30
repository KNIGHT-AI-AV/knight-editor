"""Frame-exact, half-open selections. Evidence first. A plan never changes a source."""

import itertools
from collections import Counter

from common import (
    ff,
    fit,
    frames,
    local,
    meta,
    newdir,
    rate,
    ratio,
    read,
    require,
    sha,
    sheet,
    table,
    write,
)


def safe_path(root, s):
    require(isinstance(s, str) and s and "://" not in s, "Need local media paths")
    return local(root / s)


def validate(doc):
    require(isinstance(doc.get("shots"), list) and doc["shots"], "Empty shot list")
    require(isinstance(doc.get("sources"), dict), "No sources object")
    W, H = doc["size"]
    r = rate(doc["fps"])
    require(
        all(type(k) is int and k >= 16 and k % 2 == 0 for k in [W, H]),
        "Use even pixel dimensions",
    )
    return W, H, r


def inspect(plan, d, proof=False):
    plan = local(plan)
    doc = read(plan)
    root = plan.parent
    W, H, r = validate(doc)
    cursor = 0
    log = []
    alerts = []
    cached = {}
    covered = Counter()
    subjects = Counter()
    chapters = Counter()
    run = 0
    previous = None
    spans = {}
    proofs = []
    legends = []
    page = 1
    for j, q in enumerate(doc["shots"]):
        key = q["source"]
        src = doc["sources"][key]
        a = q["in"]
        n = q["frames"]
        require(
            type(a) is int and type(n) is int and a >= 0 and n > 0,
            "Nonnegative in and positive integer frame count required",
        )
        if key not in cached:
            p = safe_path(root, src["path"])
            cached[key] = (p, meta(p))
        p, m = cached[key]
        require(m["video_tracks"] == 1, f"Expected one picture track in {key}")
        tags = []

        def flag(tag, block=False):
            tags.append(tag)
            alerts.append(dict(cut=j + 1, frame=cursor, kind=tag, stop=block))

        if src.get("role", "camera") in ("missing", "reference", "preview", "proxy"):
            flag("ineligible-source", True)
        if src.get("reviewed") is not True:
            flag("needs-visual-review", True)
        if src.get("vfr", False) or abs(ratio(m["fps"]) - float(r)) > 0.0002:
            flag("conform-cadence-first", True)
        if (
            m["frames"]
            and a + n > m["frames"]
            or not m["frames"]
            and (a + n - 1) / float(r) >= m["duration"]
        ):
            flag("beyond-media", True)
        if q.get("at", cursor) != cursor:
            flag("gap-or-overlap", True)
        x, y = q.get("center", [0.5, 0.5])
        z = q.get("zoom", 1)
        c = fit(m["width"], m["height"], W, H, x, y, z)
        l, t, cw, ch = c["rect"]
        if c["scale"] > doc.get("upscale_warning", 1.2):
            flag("enlarged", q.get("crop_reviewed") is not True)
        if c["retained"] < doc.get("area_warning", 0.43):
            flag("tight-extraction", q.get("crop_reviewed") is not True)
        for box in q.get("protect", []):
            x0, y0, x1, y1 = box
            require(
                0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1,
                "Protected rect must be normalized left top right bottom",
            )
            if (
                x0 * m["width"] < l
                or x1 * m["width"] > l + cw
                or y0 * m["height"] < t
                or y1 * m["height"] > t + ch
            ):
                flag("protected-region-lost", True)
        if not q.get("reason", "").strip():
            flag("missing-editorial-reason")
        if any(a < end and a + n > start for start, end in spans.setdefault(p, [])):
            flag("repeated-source-frames")
        spans[p].append((a, a + n))
        who = q.get("subject", "")
        chapter = q.get("chapter", "")
        run = n + (run if previous == who else 0)
        previous = who
        if who and run / float(r) > doc.get("attention_seconds", 8):
            flag("extended-subject-run")
        covered[key] += n
        subjects[who] += n
        chapters[chapter] += n
        log.append(
            dict(
                cut=j + 1,
                at=cursor,
                end=cursor + n,
                seconds=round(cursor / float(r), 6),
                source=key,
                path=str(p),
                source_in=a,
                source_end=a + n,
                frames=n,
                subject=who,
                chapter=chapter,
                reason=q.get("reason", ""),
                scale=c["scale"],
                area=c["retained"],
                crop=c["rect"],
                flags=" ".join(tags),
            )
        )
        if proof and not any(
            k in tags
            for k in ("beyond-media", "ineligible-source", "conform-cadence-first")
        ):
            samples = [a, a + (n - 1) // 2, a + n - 1]
            times = [max(0, (i - 0.15) / float(r)) for i in samples]
            imgs = list(frames(p, times, 640 if m["width"] > m["height"] else 360))
            proofs.append(imgs[1])
            legends.append(f"{j + 1}  native / {key}"[:38])
            for i, img in zip(samples, imgs):
                y2, x2 = img.shape[:2]
                xx, yy, ww, hh = fit(x2, y2, W, H, x, y, z)["rect"]
                proofs.append(img[yy : yy + hh, xx : xx + ww])
                legends.append(
                    f"frame {i} / {c['scale']:.2f}x / {100 * c['retained']:.0f}%"
                )
            if len(proofs) >= 24:
                sheet(proofs, legends, d / f"framing-{page:03d}.jpg", 4, (330, 230))
                proofs = []
                legends = []
                page += 1
        cursor += n
    if proofs:
        sheet(proofs, legends, d / f"framing-{page:03d}.jpg", 4, (330, 230))
    if doc.get("expected_frames", cursor) != cursor:
        alerts.append(dict(kind="runtime", stop=True))
    if doc.get("mix"):
        mix = safe_path(root, doc["mix"])
        a = meta(mix)
        if (
            a["video_tracks"]
            or a["audio_tracks"] != 1
            or a["rate"] != 48000
            or a["channels"] != 2
            or not a["audio_codec"].startswith("pcm_")
            or abs(a["duration"] - cursor / float(r)) > 0.5 / float(r)
        ):
            alerts.append(
                dict(kind="mix-must-be-duration-matched-48k-stereo-pcm", stop=True)
            )
    if doc.get("sound") == "music-only" and not doc.get("mix"):
        alerts.append(dict(kind="missing-mix", stop=True))
    table(d / "cuts.csv", list(log[0]), log)
    fields = ["source", "role", "used_frames", "appearances", "status"]
    table(
        d / "coverage.csv",
        fields,
        [
            dict(
                source=k,
                role=s.get("role", "camera"),
                used_frames=covered[k],
                appearances=sum(row["source"] == k for row in log),
                status="reviewed" if s.get("reviewed") else "pending",
            )
            for k, s in doc["sources"].items()
        ],
    )
    result = dict(
        plan_sha256=sha(plan),
        frames=cursor,
        seconds=round(cursor / float(r), 6),
        edits=len(log),
        distinct_selected=len(set(o[0] for o in cached.values())),
        listed=len(doc["sources"]),
        by_subject_frames=dict(subjects),
        by_chapter_frames=dict(chapters),
        alerts=alerts,
        ready=not any(o["stop"] for o in alerts),
    )
    write(d / "decision.json", result)
    return doc, log, result


def plan_report(a):
    d = newdir(a.out)
    info = inspect(a.plan, d, a.proof)[2]
    return {k: v if k != "alerts" else len(v) for k, v in info.items()}


def prepare(a):
    # A portable, explicitly baked SDR approval proxy with a conformable, per-shot version.
    d = newdir(a.out)
    plan = local(a.plan)
    doc, items, stats = inspect(plan, d)
    require(stats["ready"], "Address stop flags in decision.json before rendering")
    W, H, r = validate(doc)
    codec = "libx264"
    conform = dict(
        fps=doc["fps"],
        size=[W, H],
        sources={},
        shots=[],
        expected_frames=stats["frames"],
        sound=doc.get("sound", "silent"),
    )
    idx = []
    segments = []
    for row in items:
        k = f"S{row['cut']:04d}"
        p = local(row["path"])
        m = meta(p)
        require(
            m["transfer"] not in ("smpte2084", "arib-std-b67", "log100", "log316")
            and m["primaries"] not in ("bt2020", "smpte432")
            and m["rotation"] in (0, 90, 180, 270)
            and m["sar"] == 1
            and (doc["sources"][row["source"]].get("display_sdr") is True),
            "Prepare a managed SDR source and confirm display_sdr first",
        )
        out = d / (k + ".mp4")
        start = row["source_in"]
        dur = row["frames"]
        l, t, w, h = row["crop"]
        require(w > 1 and h > 1, "Crop too small")
        # Input seek stays on the original presentation clock. Trim after fast seek with pre-roll.
        pre = max(0, start - round(3 * float(r)))
        filters = f"trim=start_frame={start - pre}:end_frame={start - pre + dur},setpts=PTS-STARTPTS,crop={w}:{h}:{l}:{t}:exact=1,scale={W}:{H}:flags=lanczos,setsar=1"
        ff(
            "-ss",
            str(max(0, (pre - 0.2) / float(r))),
            "-i",
            p,
            "-map",
            "0:V:0",
            "-an",
            "-vf",
            filters,
            "-frames:v",
            dur,
            "-r",
            str(r),
            "-c:v",
            codec,
            "-crf",
            "14",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-g",
            "12",
            "-bf",
            "0",
            "-map_metadata",
            "-1",
            "-write_tmcd",
            "0",
            out,
        )
        require(meta(out)["frames"] == dur, "Decoded frames do not match shot length")
        segments.append(f"file '{out.name}'")
        conform["sources"][k] = dict(
            path=out.name, role="prepared", display_sdr=True, reviewed=True
        )
        conform["shots"].append(
            dict(
                source=k,
                at=row["at"],
                frames=dur,
                **{"in": 0},
                reason=row["reason"],
                subject=row["subject"],
                chapter=row["chapter"],
            )
        )
        idx.append(
            dict(
                file=out.name,
                parent=row["source"],
                parent_path=row["path"],
                start=start,
                frames=dur,
                crop=row["crop"],
                sha256=sha(out),
            )
        )
    concat = d / "parts.txt"
    concat.write_text("\n".join(segments) + "\n", encoding="ascii")
    opts = ["-f", "concat", "-safe", "1", "-i", concat]
    if doc.get("mix"):
        mix = safe_path(plan.parent, doc["mix"])
        conform["mix"] = str(mix)
        opts += ["-i", mix, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "320k"]
    else:
        opts += ["-map", "0:v", "-an"]
    out = d / "review.mp4"
    ff(
        *opts,
        "-c:v",
        "copy",
        "-map_metadata",
        "-1",
        "-fflags",
        "+bitexact",
        "-movflags",
        "+faststart",
        out,
    )
    m = meta(out)
    require(
        m["frames"] == stats["frames"]
        and abs(m["duration"] - stats["seconds"]) < 1 / float(r),
        "Check duration",
    )
    write(d / "prepared.json", conform)
    write(d / "lineage.json", idx)
    return dict(
        review=str(out),
        frames=m["frames"],
        sources=len(idx),
        audio_tracks=m["audio_tracks"],
    )


def compare(a):
    old = read(a.first)
    new = read(a.second)

    def flatten(data):
        validate(data)
        res = []
        at = 0
        for shot in data["shots"]:
            out = dict(shot)
            out.pop("at", None)
            res.append(
                (
                    shot.get("at", at),
                    shot["frames"],
                    out,
                    data["sources"][shot["source"]],
                )
            )
            at += shot["frames"]
        return res

    left, right = flatten(old), flatten(new)
    return dict(
        format_change=old["fps"] != new["fps"] or old["size"] != new["size"],
        mix_change=old.get("mix") != new.get("mix"),
        changes=[
            dict(
                shot=i + 1,
                old_at=x[0] if x else None,
                new_at=y[0] if y else None,
                source_before=x[2]["source"] if x else None,
                source_after=y[2]["source"] if y else None,
            )
            for i, (x, y) in enumerate(itertools.zip_longest(left, right))
            if x != y
        ],
    )
