"""Knight Editor. Tested with Python 3.13. Arguments follow the subcommand."""

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

from common import exe, newdir, reference, require, run, table, write


def doctor(a):
    from importlib.metadata import version

    r = {}
    for k in (
        "numpy",
        "av",
        "opencv-python",
        "Pillow",
        "scipy",
        "soundfile",
        "click",
        "librosa",
        "pysubs2",
        "scenedetect",
    ):
        try:
            r[k] = version(k)
        except Exception:
            r[k] = "check import"
    for k in ("ffmpeg", "ffprobe"):
        try:
            r[k] = run([exe(k), "-version"]).decode().splitlines()[0]
        except Exception as e:
            r[k] = str(e)
    return dict(python=sys.version.split()[0], tools=r, references=len(reference(None)))


def storage(a):
    import stat

    paths = [Path(p).resolve(strict=True) for p in a.root]
    out = Path(a.out).resolve()
    require(
        not any(p == out or p in out.parents for p in paths),
        "Place report outside scanned roots",
    )
    d = newdir(out)
    files = []
    seen = {}
    issues = []
    skipped = []
    if os.name == "nt":
        import ctypes as ct
        import ctypes.wintypes as wt

        k = ct.WinDLL("kernel32", use_last_error=True)
        op = k.CreateFileW
        op.argtypes = [
            wt.LPCWSTR,
            wt.DWORD,
            wt.DWORD,
            ct.c_void_p,
            wt.DWORD,
            wt.DWORD,
            wt.HANDLE,
        ]
        op.restype = wt.HANDLE
        info = k.GetFileInformationByHandleEx
        info.argtypes = [wt.HANDLE, ct.c_int, ct.c_void_p, wt.DWORD]
        k.CloseHandle.argtypes = [wt.HANDLE]

        class Std(ct.Structure):
            _fields_ = [
                ("alloc", ct.c_longlong),
                ("size", ct.c_longlong),
                ("links", wt.DWORD),
                ("delete", ct.c_ubyte),
                ("directory", ct.c_ubyte),
            ]

        def allocated(p, st):
            h = op(str(p), 0x80, 7, None, 3, 0x02000000, None)
            if h == ct.c_void_p(-1).value:
                raise ct.WinError(ct.get_last_error())
            try:
                z = Std()
                if not info(h, 1, ct.byref(z), ct.sizeof(z)):
                    raise ct.WinError(ct.get_last_error())
                if z.size != st.st_size:
                    raise OSError("size changed during scan")
                return z.alloc
            finally:
                k.CloseHandle(h)
    else:

        def allocated(p, st):
            return st.st_blocks * 512

    visited = set()

    def walk(p):
        if p in visited:
            return
        visited.add(p)
        try:
            s = p.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & (
                1024 | 4096
            ):
                skipped.append(str(p))
                return
            if stat.S_ISDIR(s.st_mode):
                for f in p.iterdir():
                    walk(f)
            elif stat.S_ISREG(s.st_mode):
                key = (s.st_dev, s.st_ino) if s.st_ino else str(p)
                alias = seen.get(key, "")
                usage = 0 if alias else allocated(p, s)
                files.append(
                    dict(
                        path=str(p),
                        drive=p.anchor,
                        allocated=usage,
                        length=s.st_size,
                        alias=alias,
                        links=s.st_nlink,
                    )
                )
                seen.setdefault(key, str(p))
        except OSError as e:
            issues.append([str(p), str(e)])

    for p in paths:
        walk(p)
    table(
        d / "size.csv",
        ["drive", "allocated", "length", "links", "alias", "path"],
        sorted(files, key=lambda f: -f["allocated"]),
    )
    sums = Counter()
    for f in files:
        sums[f["drive"]] += f["allocated"]
    result = dict(
        paths=len(files),
        distinct=len(seen),
        allocated_bytes=sum(sums.values()),
        decimal_gb=round(sum(sums.values()) / 1e9, 4),
        by_drive=dict(sums),
        skipped=skipped,
        errors=issues,
    )
    write(d / "size.json", result)
    return result


def run_cli():
    main = argparse.ArgumentParser(description=__doc__)
    subs = main.add_subparsers(dest="cmd", required=True)

    def sub(name, help_, *pos, out=True):
        p = subs.add_parser(name, help=help_, description=help_)
        for k in pos:
            p.add_argument(k)
        if out:
            p.add_argument("--out", required=True, help="New report directory")
        return p

    sub("doctor", "Report dependencies and resolved versions", out=False)
    p = sub(
        "library",
        "Browse pinned projects and inspect untrusted source as data",
        out=False,
    )
    p.add_argument("key", nargs="?")
    p.add_argument("query", nargs="?")
    p = sub(
        "survey",
        "Decode local source files or a manifest with id,path,role,title",
        "source",
    )
    p.add_argument("--step", type=float, default=2.0)
    p.add_argument("--metadata-only", action="store_true")
    p = sub("plan", "Check source ranges, coverage and composition", "plan")
    p.add_argument("--proof", action="store_true")
    sub(
        "prepare",
        "Prepare SDR review cut and individual shot media from a plan",
        "plan",
    )
    sub(
        "compare",
        "Compare shot lists and revision scopes",
        "first",
        "second",
        out=False,
    )
    p = sub(
        "resolve",
        "Check a simple native Resolve conform. Creation requires --create",
        "plan",
    )
    p.add_argument("--name", required=True)
    p.add_argument("--create", action="store_true")
    p.add_argument("--lab-render", action="store_true")
    sub(
        "premiere",
        "Write a cuts-only Final Cut Pro XML sequence for Premiere import",
        "plan",
    )
    sub("state", "Read active Resolve project and track counts only", out=False)
    p = sub("beats", "Estimate beat positions in a supplied recording", "source")
    p.add_argument("--fps", default="24")
    p.add_argument("--bpm", type=float, default=120)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--length", type=float, default=120)
    p = sub(
        "sync",
        "Estimate offset of a camera against a local master recording",
        "master",
        "camera",
        out=False,
    )
    p.add_argument("--search-start", type=float, default=0)
    p.add_argument("--length", type=float, default=600)
    p.add_argument("--window", type=float, default=6)
    p = sub(
        "bridge",
        "Audition a tempo ramp between two supplied recordings",
        "outgoing",
        "incoming",
    )
    for name in ["from-bpm", "to-bpm", "out-cue", "in-cue"]:
        p.add_argument("--" + name, type=float, required=True)
    p.add_argument("--beats", type=int, default=8)
    for k, v in [("lead", 4), ("tail", 4), ("gain-a", 0), ("gain-b", 0)]:
        p.add_argument("--" + k, type=float, default=v)
    p = sub(
        "captions", "Review timed text, lengths, collisions and reading speed", "source"
    )
    for name, val in [("chars", 38), ("lines", 2), ("cps", 18)]:
        p.add_argument("--" + name, type=int, default=val)
    p.add_argument("--length", type=float)
    p.add_argument("--srt", action="store_true")
    p = sub("qc", "Decode and check one master", "video")
    p.add_argument("--fps")
    p.add_argument("--frames", type=int)
    p.add_argument("--size")
    p.add_argument("--audio", type=int)
    p.add_argument("--reference")
    for k, v in [("gap", 0.35), ("hold", 0.25), ("peak", -1), ("floor", -55)]:
        p.add_argument("--" + k, type=float, default=v)
    p.add_argument("--loop", action="store_true")
    p.add_argument("--clean-tags", action="store_true")
    p.add_argument("--strict", action="store_true")
    sub(
        "clean",
        "Copy streams to a new H.264 MP4 and verify payloads without descriptive tags",
        "source",
        "dest",
        out=False,
    )
    p = sub("storage", "Read file allocation, resolve aliases and list skipped entries")
    p.add_argument("root", nargs="+")
    a = main.parse_args()
    if a.cmd == "doctor":
        res = doctor(a)
    elif a.cmd == "library":
        res = reference(a.key, a.query)
    elif a.cmd == "storage":
        res = storage(a)
    elif a.cmd in ("qc", "survey", "clean"):
        from review import clean, qc, survey

        res = (
            clean(a.source, a.dest)
            if a.cmd == "clean"
            else (survey(a) if a.cmd == "survey" else qc(a))
        )
    elif a.cmd in ("plan", "prepare", "compare"):
        from cut import compare, plan_report, prepare

        res = dict(plan=plan_report, prepare=prepare, compare=compare)[a.cmd](a)
    elif a.cmd == "premiere":
        from interchange import export

        res = export(a.plan, a.out)
    elif a.cmd in ("resolve", "state"):
        from resolve_bridge import conform, state

        res = state() if a.cmd == "state" else conform(a)
    else:
        from sound import beats, bridge, captions, sync

        res = dict(beats=beats, sync=sync, bridge=bridge, captions=captions)[a.cmd](a)
    print(json.dumps(res, ensure_ascii=False, indent=2, allow_nan=False))
    if (
        a.cmd == "plan"
        and not res["ready"]
        or a.cmd == "qc"
        and a.strict
        and res["alerts"]
    ):
        sys.exit(2)


if __name__ == "__main__":
    try:
        run_cli()
    except (
        ValueError,
        FileNotFoundError,
        RuntimeError,
        KeyError,
        ImportError,
        FileExistsError,
    ) as err:
        print("Stopped. " + str(err), file=sys.stderr)
        sys.exit(1)
