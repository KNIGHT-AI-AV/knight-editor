"""Local Resolve scripting only. No auto-launch, overwrite, deletes or project switching from populated projects."""

import os
import re
import sys
from pathlib import Path

from common import local, meta, newdir, ratio, require, sha, write
from cut import inspect, validate


def connect():
    base = (
        Path(os.getenv("PROGRAMDATA", "C:/ProgramData"))
        / "Blackmagic Design/DaVinci Resolve/Support/Developer/Scripting"
    )
    mod = Path(os.getenv("RESOLVE_SCRIPT_API", base)) / "Modules"
    if mod.exists():
        sys.path.insert(0, str(mod))
    import DaVinciResolveScript as api

    r = api.scriptapp("Resolve")
    require(r, "Resolve local scripting is unavailable")
    pm = r.GetProjectManager()
    p = pm.GetCurrentProject()
    require(p, "No current project")
    return r, pm, p


def state():
    r, pm, p = connect()
    tl = p.GetCurrentTimeline()
    info = dict(
        application=r.GetProductName(),
        version=r.GetVersionString(),
        project=p.GetName(),
        timelines=p.GetTimelineCount(),
        busy=p.IsRenderingInProgress(),
        settings={
            key: p.GetSetting(key)
            for key in [
                "timelineFrameRate",
                "colorScienceMode",
                "colorSpaceTimeline",
                "colorSpaceOutput",
            ]
        },
    )
    if tl:
        info.update(
            timeline=tl.GetName(),
            start=tl.GetStartFrame(),
            end=tl.GetEndFrame(),
            tracks={},
        )
        for role in ["video", "audio", "subtitle"]:
            info["tracks"][role] = [
                dict(
                    index=i,
                    name=tl.GetTrackName(role, i),
                    enabled=tl.GetIsTrackEnabled(role, i),
                    items=len(tl.GetItemListInTrack(role, i) or []),
                )
                for i in range(1, tl.GetTrackCount(role) + 1)
            ]
    return info


def conform(a):
    import time

    d = newdir(a.out)
    plan = local(a.plan)
    doc, items, stats = inspect(plan, d)
    W, H, fps = validate(doc)
    require(stats["ready"], "Stop flags in decision.json")
    require(
        re.fullmatch(r"[A-Za-z0-9 _.-]{3,75}", a.name) and a.name.strip() == a.name,
        "Choose a plain project name",
    )
    require(
        fps.denominator == 1 and int(fps) in (24, 25, 30, 48, 50, 60),
        "For fractional timebases use the native settings and manual conform guide",
    )
    files = list(dict.fromkeys(i["path"] for i in items))
    mix = str(safe_mix(plan, doc)) if doc.get("mix") else None
    checked = []
    for p in files:
        m = meta(p)
        require(
            [m["width"], m["height"]] == [W, H]
            and m["rotation"] == 0
            and m["sar"] == 1
            and abs(ratio(m["nominal"]) - float(fps)) < 0.0001,
            "Native bridge expects full-canvas CFR sources at the timeline fps",
        )
        require(
            all(i["crop"] == [0, 0, W, H] for i in items if i["path"] == p),
            "Render custom framing via prepare first or work in the Inspector",
        )
        require(
            m["frames"] > 0
            and m["transfer"] not in ("smpte2084", "arib-std-b67", "log100", "log316")
            and m["primaries"] not in ("bt2020", "smpte432"),
            "Use the native color-managed workflow for RAW, log and HDR",
        )
        require(
            all(
                doc["sources"][i["source"]].get("display_sdr") is True
                for i in items
                if i["path"] == p
            ),
            "Check source SDR interpretation first",
        )
        checked.append(dict(file=p, sha256=sha(p), frames=m["frames"]))
    require(
        len(set(Path(p).name.lower() for p in files)) == len(files),
        "Avoid conflicting media names",
    )
    if mix:
        checked.append(dict(file=mix, sha256=sha(mix)))
    write(d / "inputs.json", checked)
    if not a.create:
        return dict(dry_run=True, cuts=len(items), sources=len(files), mix=bool(mix))
    r, pm, old = connect()
    root = old.GetMediaPool().GetRootFolder()
    require(
        not old.IsRenderingInProgress()
        and old.GetName() == "Untitled Project"
        and old.GetTimelineCount() == 0
        and not root.GetClipList()
        and not root.GetSubFolderList(),
        "Open an empty untitled workspace first. Existing project stays untouched.",
    )
    require(a.name not in pm.GetProjectListInCurrentFolder(), "Name already in library")
    p = pm.CreateProject(a.name)
    require(p and p.GetName() == a.name, "Could not create isolated project")
    for key, val in [
        ("timelineFrameRate", int(fps)),
        ("timelineResolutionWidth", W),
        ("timelineResolutionHeight", H),
    ]:
        if float(p.GetSetting(key)) != val:
            require(p.SetSetting(key, str(val)), key)
        require(float(p.GetSetting(key)) == val, "Setting rejected " + key)
    pool = p.GetMediaPool()
    media = {}
    for fp in files + ([mix] if mix else []):
        obj = pool.ImportMedia([fp])
        require(obj and len(obj) == 1, "Import failed " + fp)
        require(
            Path(obj[0].GetClipProperty("File Path")).resolve() == Path(fp),
            "Wrong resolved file",
        )
        media[fp] = obj[0]
    tl = pool.CreateEmptyTimeline("Cut 01")
    require(tl and p.SetCurrentTimeline(tl), "Timeline creation")
    origin = tl.GetStartFrame()
    chunks = []
    for row in items:
        source = media[row["path"]]
        require(
            row["source_end"] <= int(source.GetClipProperty("Frames")),
            "Range exceeds source",
        )
        chunks.append(
            dict(
                mediaPoolItem=source,
                startFrame=row["source_in"],
                endFrame=row["source_end"],
                mediaType=1,
                trackIndex=1,
                recordFrame=origin + row["at"],
            )
        )
    for j in range(0, len(chunks), 24):
        group = chunks[j : j + 24]
        clips = pool.AppendToTimeline(group)
        require(clips and len(clips) == len(group), "Incomplete picture assembly")
        for c, row in zip(clips, items[j : j + len(group)]):
            c.SetName(f"{row['cut']:03d}  {row['subject'] or row['source']}")
    if mix:
        aitems = pool.AppendToTimeline(
            [
                dict(
                    mediaPoolItem=media[mix],
                    mediaType=2,
                    trackIndex=1,
                    recordFrame=origin,
                )
            ]
        )
        require(aitems and len(aitems) == 1, "Mix import failed")
    chapter = None
    markers = {}
    for row in items:
        ch = row["chapter"]
        if ch and ch != chapter:
            require(
                tl.AddMarker(row["at"], "Blue", ch, row["reason"], 1), "Marker rejected"
            )
            markers[row["at"]] = ch
        chapter = ch
    expected = stats["frames"]

    def verify(t):
        require(t.GetEndFrame() - t.GetStartFrame() == expected, "Runtime differs")
        require(
            t.GetTrackCount("video") == 1 and t.GetTrackCount("audio") == 1,
            "Track count differs",
        )
        v = t.GetItemListInTrack("video", 1) or []
        aud = t.GetItemListInTrack("audio", 1) or []
        require(
            len(v) == len(items) and len(aud) == int(bool(mix)),
            "Missing picture or unexpected audio",
        )
        for c, q in zip(v, items):
            require(
                (
                    c.GetStart() - t.GetStartFrame(),
                    c.GetDuration(),
                    c.GetSourceStartFrame(),
                )
                == (q["at"], q["frames"], q["source_in"]),
                "Timing mismatch at " + str(q["cut"]),
            )
            require(
                Path(c.GetMediaPoolItem().GetClipProperty("File Path")).resolve()
                == Path(q["path"]),
                "Wrong picture source",
            )
        if mix:
            require(
                aud[0].GetStart() == t.GetStartFrame()
                and aud[0].GetDuration() == expected
                and Path(
                    aud[0].GetMediaPoolItem().GetClipProperty("File Path")
                ).resolve()
                == Path(mix),
                "Wrong mix or duration",
            )
        require(
            {int(k): v["name"] for k, v in (t.GetMarkers() or {}).items()} == markers,
            "Chapter markers differ",
        )

    verify(tl)
    require(pm.SaveProject(), "Project save failed")
    export = d / (a.name + ".drp")
    require(
        pm.ExportProject(a.name, str(export), True) and export.stat().st_size > 0,
        "Project backup failed",
    )
    result = state()
    result.update(cuts=len(items), timeline_frames=expected, drp_sha256=sha(export))
    if a.lab_render:
        require(
            a.name.startswith("DRM_LAB_"), "Render switch is for isolated fixture runs"
        )
        require(
            p.SetCurrentRenderMode(1)
            and p.SetCurrentRenderFormatAndCodec("mp4", "H264_NVIDIA"),
            "Choose an available render preset manually",
        )
        for k, v in dict(
            SelectAllFrames=True,
            TargetDir=str(d),
            CustomName="lab-check",
            FormatWidth=W,
            FormatHeight=H,
            FrameRate=int(fps),
            ExportVideo=True,
            ExportAudio=bool(mix),
        ).items():
            require(p.SetRenderSettings({k: v}), "Render setting " + k)
        job = p.AddRenderJob()
        require(job and p.StartRendering([job], False), "Render start")
        while p.IsRenderingInProgress():
            time.sleep(1)
        require(p.GetRenderJobStatus(job)["JobStatus"] == "Complete", "Render failure")
        actual = meta(d / "lab-check.mp4")
        require(
            (
                actual["frames"],
                actual["width"],
                actual["height"],
                actual["audio_tracks"],
            )
            == (expected, W, H, int(bool(mix))),
            "Lab render disagrees",
        )
        result["render"] = actual
        require(pm.SaveProject(), "After-render save")
        require(pm.CloseProject(p), "Close isolated lab")
        p = pm.LoadProject(a.name)
        require(p and p.GetName() == a.name, "Lab reload")
        verify(p.GetCurrentTimeline())
        result["reopened"] = True
    write(d / "verified.json", result)
    return result


def safe_mix(plan, doc):
    return local(plan.parent / doc["mix"])
