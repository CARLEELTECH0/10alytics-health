"""Generate the demo-video narration with edge-tts and measure each scene.

Writes video/audio/scene_<id>.mp3 and video/narration_manifest.json, which the
recorder and the assembler both read. Run from the repo root:

    ./.venv/bin/python video/gen_narration.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = ROOT / "video"
AUD = VID / "audio"

TTS = shutil.which("edge-tts") or "edge-tts"


def tts_base() -> list[str]:
    """Prefer the venv's edge_tts module so the version is pinned and modern."""
    try:
        import edge_tts  # noqa: F401
        return [sys.executable, "-m", "edge_tts"]
    except ImportError:
        return [TTS]


def duration_ms(path: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return int(round(float(out) * 1000))


def main() -> None:
    spec = json.loads((VID / "narration.json").read_text())
    AUD.mkdir(parents=True, exist_ok=True)
    manifest = {"voice": spec["voice"], "rate": spec["rate"],
                "lead_in_ms": spec.get("lead_in_ms", 800), "scenes": []}

    for i, sc in enumerate(spec["scenes"], 1):
        mp3 = AUD / f"scene_{sc['id']}.mp3"
        if not mp3.exists() or mp3.stat().st_size < 1024:
            cmd = tts_base() + ["--voice", spec["voice"], "--rate", spec["rate"],
                                "--text", sc["text"], "--write-media", str(mp3)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if r.returncode != 0 or not mp3.exists():
                print(f"FAILED {sc['id']}: {r.stderr[-400:]}", file=sys.stderr)
                sys.exit(1)
        ms = duration_ms(mp3)
        manifest["scenes"].append({
            "id": sc["id"], "surface": sc["surface"],
            "slide": sc.get("slide"), "page": sc.get("page"),
            "scroll": sc.get("scroll", 0.0),
            "audio": str(mp3.relative_to(ROOT)), "duration_ms": ms,
        })
        print(f"{i:2d} {sc['id']:14s} {ms/1000:5.2f}s  {sc['surface']}")

    total = sum(s["duration_ms"] for s in manifest["scenes"])
    manifest["total_ms"] = total
    (VID / "narration_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\ntotal narration {total/1000:.1f}s across {len(manifest['scenes'])} scenes")
    print("wrote video/narration_manifest.json")


if __name__ == "__main__":
    main()
