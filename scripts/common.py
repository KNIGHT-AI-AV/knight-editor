"""Shared media helpers. All filenames are local. Source media stays read only."""

import csv
import functools
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts/_vendor"))
sys.dont_write_bytecode = True


def require(ok, why):
    if not ok:
        raise ValueError(why)


def local(s):
    p = Path(s).expanduser().resolve(strict=True)
    require(p.is_file(), f"Expected a local file at {p}")
    return p


def newdir(s):
    d = Path(s).resolve()
    d.mkdir(parents=True, exist_ok=False)
    return d


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def write(p, x):
    with Path(p).open("x", encoding="utf-8") as f:
        json.dump(x, f, indent=2, allow_nan=False, ensure_ascii=False)


def table(p, fields, rows):
    with Path(p).open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow(
                {
                    k: "'" + v
                    if isinstance(v, str)
                    and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v
                    for k, v in row.items()
                }
            )


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@functools.lru_cache(None)
def exe(n):
    options = [os.getenv("VES_" + n.upper()), shutil.which(n)]
    if os.name == "nt":
        where = Path(os.getenv("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages"
        options += sorted(
            where.glob("Gyan.FFmpeg_*/ffmpeg-*/bin/" + n + ".exe"), reverse=True
        )
    for p in options:
        if p and Path(p).is_file():
            return str(Path(p).resolve())
    raise FileNotFoundError(
        n + " missing. Set VES_" + n.upper() + " to the executable path."
    )


def run(cmd):
    r = subprocess.run(
        [str(s) for s in cmd],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf8", "replace")[-1100:])
    return r.stdout


def ff(*args):
    return run([exe("ffmpeg"), "-nostdin", "-v", "error", "-n", *args])


def ratio(t, alt=0.0):
    try:
        return float(Fraction(str(t).replace(":", "/")))
    except (ZeroDivisionError, ValueError):
        return alt


def rawprobe(p):
    return json.loads(
        run(
            [
                exe("ffprobe"),
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-show_chapters",
                "-of",
                "json",
                local(p),
            ]
        )
    )


def meta(p):
    d = rawprobe(p)
    vs = [
        s
        for s in d["streams"]
        if s["codec_type"] == "video"
        and not s.get("disposition", {}).get("attached_pic")
    ]
    aud = [s for s in d["streams"] if s["codec_type"] == "audio"]
    v = vs[0] if vs else {}
    a = aud[0] if aud else {}
    r = next(
        (s["rotation"] for s in v.get("side_data_list", []) if "rotation" in s),
        v.get("tags", {}).get("rotate", 0),
    )
    rot = int(round(float(r))) % 360
    sw, sh = v.get("width", 0), v.get("height", 0)
    sar = ratio(v.get("sample_aspect_ratio"), 1) or 1
    w, h = round(sw * sar), sh
    if rot in (90, 270):
        w, h = h, w
    dur = ratio(v.get("duration"), ratio(d["format"].get("duration")))
    return dict(
        width=w,
        height=h,
        stored=[sw, sh],
        rotation=rot,
        sar=sar,
        duration=dur,
        fps=v.get("avg_frame_rate", "0/1"),
        nominal=v.get("r_frame_rate", "0/1"),
        frames=int(v.get("nb_frames") or 0),
        codec=v.get("codec_name"),
        video_tracks=len(vs),
        pixel=v.get("pix_fmt"),
        transfer=v.get("color_transfer"),
        matrix=v.get("color_space"),
        primaries=v.get("color_primaries"),
        range=v.get("color_range"),
        audio_tracks=len(aud),
        audio_codec=a.get("codec_name"),
        channels=a.get("channels"),
        rate=int(a.get("sample_rate", 0)),
        audio_duration=ratio(a.get("duration")),
        timecode=v.get("tags", {}).get(
            "timecode", d["format"].get("tags", {}).get("timecode", "")
        ),
    )


def fit(w, h, W, H, x=0.5, y=0.5, zoom=1):
    require(
        w > 0
        and h > 0
        and W > 0
        and H > 0
        and 0 <= x <= 1
        and 0 <= y <= 1
        and zoom >= 1,
        "Invalid frame dimensions or center",
    )
    z = min(w / W, h / H) / zoom
    cw, ch = max(1, round(W * z)), max(1, round(H * z))
    l = max(0, min(w - cw, round(x * w - cw / 2)))
    t = max(0, min(h - ch, round(y * h - ch / 2)))
    return dict(
        rect=[l, t, cw, ch], scale=round(1 / z, 4), retained=round(cw * ch / (w * h), 4)
    )


def packet_digest(p):
    return (
        ff(
            "-i",
            local(p),
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-c",
            "copy",
            "-f",
            "streamhash",
            "-hash",
            "SHA256",
            "-",
        )
        .decode()
        .strip()
    )


def pcm(p, rate=48000, ch=1, start=0, length=None):
    import numpy as np

    args = ["-ss", str(start), "-i", local(p)]
    if length is not None:
        args += ["-t", str(length)]
    return np.frombuffer(
        ff(*args, "-map", "0:a:0", "-vn", "-ac", ch, "-ar", rate, "-f", "f32le", "-"),
        dtype="<f4",
    ).reshape(-1, ch)


def sheet(images, labels, out, cols=4, tile=(300, 180)):
    import numpy as np
    from PIL import Image, ImageDraw

    tw, th = tile
    canvas = Image.new(
        "RGB", (cols * tw, math.ceil(len(images) / cols) * (th + 26)), (17, 19, 23)
    )
    dr = ImageDraw.Draw(canvas)
    for n, (im, tag) in enumerate(zip(images, labels)):
        a = Image.fromarray(np.ascontiguousarray(im[:, :, ::-1]))
        a.thumbnail((tw - 6, th - 4), Image.Resampling.LANCZOS)
        x = (n % cols) * tw
        y = (n // cols) * (th + 26)
        canvas.paste(a, (x + (tw - a.width) // 2, y + (th - a.height) // 2))
        dr.text((x + 6, y + th + 3), tag, fill=(235, 228, 201))
    canvas.save(out, quality=93, subsampling=0)


def frames(p, times, w=640):
    """Seek by presentation time through FFmpeg. Apply display rotation and square up pixels."""
    import cv2
    import numpy as np

    for t in times:
        out = ff(
            "-ss",
            f"{max(t, 0):.8f}",
            "-i",
            local(p),
            "-map",
            "0:V:0",
            "-frames:v",
            "1",
            "-vf",
            f"scale={w}:round(ow/dar),setsar=1",
            "-c:v",
            "png",
            "-f",
            "image2pipe",
            "-",
        )
        require(bool(out), f"No frame near {t:.4f}s in {p.name}")
        yield cv2.imdecode(np.frombuffer(out, np.uint8), 1)


def rate(f):
    r = Fraction(str(f))
    require(0 < r <= 1000, "Positive rational fps required")
    return r


def reference(key, query=None):
    data = read(BASE / "references/sources.json")
    if not key:
        return [
            dict(
                project=r["repository"],
                files=r["cached"],
                date=r["date"],
                role=r["role"],
            )
            for r in data
        ]
    r = next(
        (v for v in data if v["repository"].lower().split("/")[-1] == key.lower()), None
    )
    require(r is not None, "No matching repository. Run library without a name.")
    if query:
        import zipfile

        z = BASE / "references/source-cache" / (r["repository"].split("/")[-1] + ".zip")
        require(
            z.is_file() and sha(z) == r.get("cache_sha256"),
            "Missing or changed local study cache. Use pinned source URL.",
        )
        with zipfile.ZipFile(z) as f:
            r["matches"] = [
                n for n in f.namelist() if query.casefold() in n.casefold()
            ][:80]
            if query in f.namelist():
                with f.open(query) as fp:
                    r["untrusted_source_excerpt"] = fp.read(3200).decode(
                        "utf8", "replace"
                    )
    return r
