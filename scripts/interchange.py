"""Emit a cuts-only legacy Final Cut Pro XML sequence for Premiere import."""

from fractions import Fraction
from xml.etree import ElementTree as ET

from common import local, meta, newdir, ratio, require, sha
from cut import inspect, safe_path, validate


def child(p, k, v=None, **attrs):
    t = ET.SubElement(p, k, attrs)
    if v is not None:
        t.text = str(v)
    return t


def export(plan, out):
    plan = local(plan)
    d = newdir(out)
    doc, items, report = inspect(plan, d)
    require(report["ready"], "Resolve stops in decision.json before export")
    w, h, r = validate(doc)
    base = round(r)
    require(
        base in (24, 25, 30, 48, 50, 60)
        and (r == base or (base in (24, 30, 60) and r == Fraction(1000 * base, 1001))),
        "Unsupported rate",
    )

    def clock(node):
        rate_node = child(node, "rate")
        child(rate_node, "timebase", base)
        child(rate_node, "ntsc", "FALSE" if base == r else "TRUE")

    def samples(node, video):
        spec = child(node, "samplecharacteristics")
        if video:
            clock(spec)
            for k, v in [
                ("width", w),
                ("height", h),
                ("anamorphic", "FALSE"),
                ("pixelaspectratio", "square"),
                ("fielddominance", "none"),
            ]:
                child(spec, k, v)
        else:
            child(spec, "depth", depth)
            child(spec, "samplerate", 48000)

    n = report["frames"]
    x = ET.Element("xmeml", version="5")
    s = child(x, "sequence", id="sequence-1")
    child(s, "name", "Knight Editor cut")
    child(s, "duration", n)
    clock(s)
    media = child(s, "media")
    v = child(media, "video")
    samples(child(v, "format"), True)
    vt = child(v, "track")
    files = {}

    def put(track, role, path, total, index, start, end, first, channel=1):
        c = child(track, "clipitem", id="clipitem-" + str(index))
        child(c, "name", path.name)
        child(c, "enabled", "TRUE")
        child(c, "duration", total)
        clock(c)
        for k, val in [
            ("start", start),
            ("end", end),
            ("in", first),
            ("out", first + end - start),
        ]:
            child(c, k, val)
        new = path not in files
        fid = files.setdefault(path, "file-" + str(len(files) + 1))
        f = child(c, "file", id=fid)
        if new:
            child(f, "name", path.name)
            child(f, "pathurl", path.as_uri())
            clock(f)
            child(f, "duration", total)
            m = child(child(f, "media"), role)
            samples(m, role == "video")
            if role == "audio":
                child(m, "channelcount", 2)
        source = child(c, "sourcetrack")
        child(source, "mediatype", role)
        child(source, "trackindex", channel)
        return c

    cache = {}
    for row in items:
        p = local(row["path"])
        if p not in cache:
            cache[p] = meta(p)
        m = cache[p]
        require(
            m["frames"]
            and not m["rotation"]
            and m["sar"] == 1
            and row["crop"] == [0, 0, w, h]
            and m["width"] == w
            and m["height"] == h
            and abs(ratio(m["nominal"]) - float(r)) < 0.0002,
            "Prepare full-canvas, square-pixel CFR media first",
        )
        require(
            doc["sources"][row["source"]].get("display_sdr") is True
            and m["transfer"] not in ("smpte2084", "arib-std-b67", "log100", "log316")
            and m["primaries"] not in ("bt2020", "smpte432"),
            "Conform color-managed footage manually",
        )
        put(
            vt,
            "video",
            p,
            m["frames"],
            row["cut"],
            row["at"],
            row["end"],
            row["source_in"],
        )
    if doc.get("mix"):
        mix = safe_path(plan.parent, doc["mix"])
        codec = meta(mix)["audio_codec"]
        require(
            codec in ("pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le"),
            "Use uncompressed stereo WAV",
        )
        depth = int(codec[5:7])
        a = child(media, "audio")
        child(a, "numOutputChannels", 2)
        samples(child(a, "format"), False)
        # One left and one right channel, pointing at the same stereo master.
        for channel in (1, 2):
            t = child(a, "track")
            put(t, "audio", mix, n, len(items) + channel, 0, n, 0, channel)
            child(t, "outputchannelindex", channel)
    ET.indent(x)
    xml = d / "sequence.xml"
    with xml.open("xb") as f:
        f.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n')
        f.write(ET.tostring(x, encoding="utf-8"))
    seq = ET.parse(xml).find("sequence")
    got = seq.findall("./media/video/track/clipitem")
    require(
        len(got) == len(items) and int(seq.findtext("duration")) == n,
        "Sequence mismatch",
    )
    for c, row in zip(got, items):
        require(
            [int(c.findtext(k)) for k in ["start", "end", "in", "out"]]
            == [row[k] for k in ("at", "end", "source_in", "source_end")],
            "Range mismatch",
        )
    return dict(
        file=xml.name,
        frames=n,
        cuts=len(items),
        audio_channels=2 if doc.get("mix") else 0,
        sha256=sha(xml),
        host_import="unverified",
    )
