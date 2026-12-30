import json
import subprocess
import tempfile
from pathlib import Path

from .agent import captions
from .core import need, put, sha


def probe(path):
    raw = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-f",
            "mov",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height:format=duration",
            "-of",
            "json",
            str(path.resolve()),
        ],
        capture_output=True,
        check=True,
        timeout=20,
    ).stdout
    obj = json.loads(raw)
    need(
        obj.get("streams") and 0 < float(obj["format"]["duration"]) <= 90,
        "Expected a short video.",
    )
    stream = obj["streams"][0]
    need(stream["height"] > stream["width"] > 0, "Expected portrait video.")
    return stream


def preview(db, name):
    if db.verified(name, "preview"):
        return db.media(name, "preview")
    job = db.job(name)
    with tempfile.TemporaryDirectory() as d:
        fx = [
            "drawbox=x=48:y=92:w=54:h=7:color=0x4FE5CA:t=fill",
            "drawtext=text='POCKET  /  STORYBOARD':fontsize=16:fontcolor=0xC1D4ED:x=48:y=130",
            "drawbox=x=48:y=824:w=444:h=4:color=0x41536C:t=fill",
        ]
        for i, s in enumerate(captions(job["lines"])):
            Path(d, str(i)).write_text(s)
            t = i * 3
            fx.extend(
                [
                    f"drawtext=text='0{i + 1}':fontsize=128:fontcolor=0x355975:x=43:y=250:enable='gte(t,{t})*lt(t,{t + 3})'",
                    f"drawtext=textfile={i}:expansion=none:fontsize=24:fontcolor=white:x=(w-tw)/2:y=470:enable='gte(t,{t})*lt(t,{t + 3})'",
                    f"drawbox=x=48:y=824:w={111 * (i + 1)}:h=4:color=0x4FE5CA:t=fill:enable='gte(t,{t})'",
                ]
            )
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=0x12253c:s=540x960:r=24:d=12",
                "-vf",
                ",".join(fx),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "out.mp4",
            ],
            cwd=d,
            capture_output=True,
            check=True,
            timeout=120,
        )
        out = Path(d, "out.mp4")
        probe(out)
        video = out.read_bytes()
    dest = db.media(name, "preview")
    put(dest, video)
    job["preview_hash"] = sha(video)
    db.checkpoint("preview", name)
    return dest
