"""Exercise the installed SDK over stdio and verify the interchange, including its audio routing."""

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

from mcp import Client, StdioServerParameters


async def run(plan):
    code = str(Path(__file__).with_name("editor_mcp.py").resolve())
    with tempfile.TemporaryDirectory() as d:
        for writing in (False, True):
            args = ["-B", code, str(plan)] + (["--exports", d] if writing else [])
            async with Client(
                StdioServerParameters(command=sys.executable, args=args)
            ) as client:
                names = {t.name for t in (await client.list_tools()).tools}
                assert names == {"inspect_cuts", "editor_notes", "check_edit"} | (
                    {"premiere_sequence"} if writing else set()
                )

                async def call(tool, opts=None):
                    response = await client.call_tool(tool, opts or {})
                    assert not response.is_error, response.content
                    return response.structured_content or json.loads(
                        response.content[0].text
                    )

                assert (await call("editor_notes"))["fps"] == "24"
                rep = await call("check_edit")
                assert rep["ready"] and rep["frames"] == 96
                cuts = (await call("inspect_cuts", dict(first=2, count=1)))["cuts"]
                assert len(cuts) == 1 and cuts[0]["at"] == 36 and "path" not in cuts[0]
                assert (await client.call_tool("inspect_cuts", {"count": 51})).is_error
                if writing:
                    r = await call("premiere_sequence")
                    f = Path(d) / r["directory"] / r["file"]
                    root = ET.parse(f).getroot()
                    assert root.tag == "xmeml" and r["cuts"] == 3
                    clips = root.findall("./sequence/media/video/track/clipitem")
                    assert [int(c.findtext("start")) for c in clips] == [0, 36, 65]
                    assert [int(c.findtext("out")) for c in clips] == [41, 41, 75]
                    assert len(root.findall(".//file/pathurl")) == 3
                    channels = root.findall("./sequence/media/audio/track/clipitem")
                    assert [c.findtext("sourcetrack/trackindex") for c in channels] == [
                        "1",
                        "2",
                    ]
                    assert all(c.findtext("end") == "96" for c in channels)
                print(
                    "PASS",
                    "export and XML readback" if writing else "read only",
                    sorted(names),
                )


if __name__ == "__main__":
    asyncio.run(run(Path(sys.argv[1]).resolve(strict=True)))
