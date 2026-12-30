"""Synthetic functional checks. Outputs only under a caller-supplied new folder. No Resolve changes."""

import os
import sys
from types import SimpleNamespace as Options

import numpy as np
import soundfile as sf
from common import (
    BASE,
    ff,
    fit,
    newdir,
    packet_digest,
    rawprobe,
    read,
    reference,
    require,
    sha,
    write,
)
from cut import compare, inspect, prepare
from resolve_bridge import conform
from review import clean, qc, survey
from sound import bridge, captions, sync
from studio import storage


def test(root):
    d = newdir(root)
    checks = []

    def test_ok(ok, case):
        require(ok, case)
        checks.append(case)
        print("OK", case, flush=True)

    rate_ = 48000
    g = np.random.default_rng(720)
    sr = rate_
    scratch = g.normal(0, 0.008, sr * 14).astype(np.float32)
    env = np.minimum(1, np.sin(np.linspace(0, np.pi, len(scratch))) * 5) ** 2
    cue = (scratch * env).astype(np.float32)
    for stem, data in [
        ("master", cue),
        ("offset", cue[sr * 2 : sr * 11]),
        ("mix", cue[: sr * 4]),
    ]:
        sf.write(
            str(d / (stem + ".wav")),
            np.stack([data, data], axis=-1),
            sr,
            subtype="PCM_24",
        )
    a = d / "original.mp4"
    b = d / "alternate.mp4"
    for target, effect in [(a, "null"), (b, "hflip,hue=h=70")]:
        ff(
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=1280x720:r=24:d=4",
            "-i",
            d / "mix.wav",
            "-vf",
            effect,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-metadata",
            "artist=Remove Test Tag",
            "-metadata",
            "title=Archive label",
            "-movflags",
            "+faststart",
            target,
        )
    plan = {
        "size": [1280, 720],
        "fps": "24",
        "sound": "music-only",
        "mix": "mix.wav",
        "expected_frames": 96,
        "sources": {
            k: dict(path=p.name, role="camera", reviewed=True, display_sdr=True)
            for k, p in [("A", a), ("B", b)]
        },
        "shots": [
            {
                "source": "A",
                "in": 5,
                "frames": 36,
                "subject": "Action",
                "chapter": "Open",
                "reason": "Establish the full movement",
            },
            {
                "source": "B",
                "in": 12,
                "frames": 29,
                "subject": "Reaction",
                "chapter": "Response",
                "reason": "Reverse direction on action",
            },
            {
                "source": "A",
                "in": 44,
                "frames": 31,
                "subject": "Action",
                "chapter": "Response",
                "reason": "Return for the close",
            },
        ],
    }
    planfile = d / "test.json"
    write(planfile, plan)
    if (BASE / "assets/example.json").exists():
        test_ok(
            read(BASE / "assets/example.json") == plan,
            "Working example matches fixture",
        )
    test_ok(
        fit(1080, 1920, 1920, 1080)["scale"] > 1.77
        and fit(1080, 1920, 1920, 1080)["retained"] < 0.32,
        "Portrait to wide loss detected",
    )
    fixture = d / "list.csv"
    fixture.write_text(
        "id,path,role,title\n1,original.mp4,camera,Original\n2,,camera,Missing take\n3,alternate.mp4,preview,Editorial reference\n",
        encoding="utf8",
    )
    r = survey(Options(source=fixture, out=d / "survey", step=0.6, metadata_only=False))
    test_ok(
        r["by_status"] == {"end-of-stream": 2, "missing": 1}
        and r["visually_reviewed"] == 0,
        "Full decode stays distinct from visual review",
    )
    t = inspect(planfile, newdir(d / "check"), True)[2]
    test_ok(
        t["ready"] and t["frames"] == 96 and t["distinct_selected"] == 2,
        "Proof, counts and duration",
    )
    change = read(planfile)
    change["shots"][1].update(at=42, zoom=1.8, protect=[[0, 0, 1, 1]])
    change["sources"]["B"]["role"] = "preview"
    write(d / "invalid.json", change)
    bad = inspect(d / "invalid.json", newdir(d / "hold"))[2]
    test_ok(
        not bad["ready"]
        and {"gap-or-overlap", "enlarged", "protected-region-lost", "ineligible-source"}
        <= {i["kind"] for i in bad["alerts"]},
        "Protection, preview and gap checks",
    )
    test_ok(
        len(compare(Options(first=planfile, second=d / "invalid.json"))["changes"])
        == 1,
        "Revision diff",
    )
    plain = d / "clean.mp4"
    sig = sha(a)
    clean(a, plain)
    test_ok(
        sha(a) == sig
        and packet_digest(a) == packet_digest(plain)
        and "artist" not in rawprobe(plain)["format"]["tags"],
        "Clean remux and original payloads",
    )
    try:
        clean(a, plain)
    except ValueError:
        pass
    else:
        raise AssertionError("Overwrite allowed")
    test_ok(True, "No clobber")
    p = prepare(Options(plan=planfile, out=d / "conform"))
    test_ok(p["frames"] == 96 and p["audio_tracks"] == 1, "Rendered assembly")
    args = Options(
        video=d / "conform" / "review.mp4",
        out=d / "verified",
        size="1280x720",
        hold=0.25,
        audio=1,
        frames=96,
        fps="24",
        floor=-55,
        gap=0.3,
        peak=-1,
        clean_tags=True,
        reference=d / "mix.wav",
        loop=False,
    )
    qc(args)
    result = read(d / "verified/qc.json")
    test_ok(
        not any(
            x["kind"] in ("reference-mismatch", "audio-tail", "metadata")
            for x in result["alerts"]
        ),
        "One intended stereo mix",
    )
    args.out = d / "badmix"
    args.reference = d / "offset.wav"
    qc(args)
    test_ok(
        "reference-mismatch"
        in [x["kind"] for x in read(d / "badmix/qc.json")["alerts"]],
        "Wrong soundtrack caught",
    )
    ff(
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=640x360:r=24:d=1",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=r=48000:cl=stereo:d=1",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        d / "dead.mp4",
    )
    args.video = d / "dead.mp4"
    args.out = d / "deadqc"
    args.reference = None
    qc(args)
    test_ok(
        {"near-black", "low-motion", "quiet", "frames", "size"}
        <= {x["kind"] for x in read(d / "deadqc/qc.json")["alerts"]},
        "Black, holds, silence and wrong specs",
    )
    s = sync(
        Options(
            master=d / "master.wav",
            camera=d / "offset.wav",
            length=14,
            window=2,
            search_start=0,
        )
    )
    test_ok(
        abs(s["median_offset_s"] - 2) < 0.002 and not s["ambiguous"],
        "Sync polarity and known offset",
    )
    r = bridge(
        Options(
            out=d / "ramp",
            outgoing=d / "master.wav",
            incoming=d / "offset.wav",
            out_cue=4,
            in_cue=1,
            from_bpm=136,
            to_bpm=118,
            lead=2,
            tail=1,
            beats=4,
            gain_a=0,
            gain_b=0,
        )
    )
    test_ok(
        len(r["beat_s"]) == 5 and abs(r["overlap_seconds"] - 480 / 254) < 0.00001,
        "Ramped overlap length",
    )
    c = d / "test.srt"
    c.write_text(
        "1\n00:00:00,100 --> 00:00:01,100\nA question?\n\n2\n00:00:01,000 --> 00:00:03,200\nThe answer.\n",
        encoding="utf-8",
    )
    test_ok(
        captions(
            Options(
                source=c,
                out=d / "captions",
                length=3,
                lines=2,
                cps=20,
                chars=42,
                srt=True,
            )
        )["flagged"]
        == 1,
        "Overlapping caption and late end",
    )
    sub = newdir(d / "links")
    (sub / "a").write_text("test")
    os.link(sub / "a", sub / "b")
    test_ok(
        storage(Options(root=[sub], out=d / "usage"))["distinct"] == 1,
        "Hard links counted once",
    )
    test_ok(
        conform(
            Options(plan=planfile, out=d / "dry", name="DRM_LAB_CHECK", create=False)
        )["cuts"]
        == 3,
        "Native preflight is non-mutating",
    )
    test_ok(len(reference(None)) == 10, "Study catalog")
    if (BASE / "references/source-cache").is_dir():
        for record in reference(None):
            k = record["project"].split("/")[-1]
            r = reference(k, "README.md")
            require(r["matches"], "Cache missing " + k)
        test_ok(True, "All local source archives match manifest")
    write(d / "checks.json", checks)
    print("Passed", len(checks))


if __name__ == "__main__":
    test(sys.argv[1])
