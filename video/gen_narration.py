"""Generate the demo-video narration using ElevenLabs (or edge-tts fallback) and measure each scene.

Writes video/audio/scene_<id>.mp3 and video/narration_manifest.json, which the
motion renderer reads. Run from the repo root:

    ./.venv/bin/python video/gen_narration.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = ROOT / "video"
AUD = VID / "audio"


def duration_ms(path: Path) -> int:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return int(round(float(out) * 1000))


def synthesize_elevenlabs(text: str, out_mp3: Path, voice_id: str, model_id: str, api_key: str) -> None:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = json.dumps({
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": 0.55,
            "similarity_boost": 0.80,
            "style": 0.15,
            "use_speaker_boost": True,
        },
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        out_mp3.write_bytes(resp.read())


def main() -> None:
    spec = json.loads((VID / "narration.json").read_text())
    AUD.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("ELEVENLABS_DEFAULT_VOICE") or spec.get("voice_id", "eGKRMk9MJ06jWeNOUX6I")
    model_id = spec.get("model_id", "eleven_multilingual_v2")
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY is not set in environment")

    manifest = {
        "provider": "elevenlabs",
        "voice_id": voice_id,
        "model_id": model_id,
        "lead_in_ms": spec.get("lead_in_ms", 500),
        "scenes": [],
    }

    for i, sc in enumerate(spec["scenes"], 1):
        mp3 = AUD / f"scene_{sc['id']}.mp3"
        if not mp3.exists() or mp3.stat().st_size < 1024:
            synthesize_elevenlabs(sc["text"], mp3, voice_id, model_id, api_key)
        ms = duration_ms(mp3)
        manifest["scenes"].append({
            "id": sc["id"],
            "surface": sc["surface"],
            "slide": sc.get("slide"),
            "page": sc.get("page"),
            "scroll": sc.get("scroll", 0.0),
            "audio": str(mp3.relative_to(ROOT)),
            "duration_ms": ms,
        })
        print(f"{i:2d} {sc['id']:14s} {ms/1000:5.2f}s  {sc['surface']}")

    total = sum(s["duration_ms"] for s in manifest["scenes"])
    manifest["total_ms"] = total
    (VID / "narration_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\ntotal narration {total/1000:.1f}s across {len(manifest['scenes'])} scenes")
    print("wrote video/narration_manifest.json")


if __name__ == "__main__":
    main()
