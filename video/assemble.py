"""Assemble the MEDINE demo video: picture cut to the narration, then muxed.

``record.py`` produces one continuous take plus ``timeline.json`` saying when
each scene was actually on screen. This trims every scene to the exact length
of its narration clip, joins them in order, delays the voice by the intro beat
and muxes a final H.264/AAC MP4. Because the voice is the ruler, picture and
narration cannot drift apart.

    ./.venv/bin/python video/assemble.py

Writes video/medine_demo.mp4.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = ROOT / "video"
WORK = VID / "build"          # ignores into .gitignore via video/build
OUT = VID / "medine_demo.mp4"

FPS = 25
W, H = 1280, 720               # 720p: the rule is a hard 10 MB cap, not a resolution
XFADE = 0.5                    # seconds of fade in/out on picture

# The submission rule is "strictly capped at 10MB". We target below it with room
# to spare, and hit the target with a two-pass encode rather than guessing a CRF.
SIZE_TARGET_B = 9_400_000
AUDIO_KBPS = 72                # narration is speech; mono 72k is transparent here


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FAILED:", " ".join(cmd[:8]), "...", file=sys.stderr)
        print(r.stderr[-1500:], file=sys.stderr)
        sys.exit(1)


def main() -> None:
    timeline = json.loads((VID / "timeline.json").read_text())
    manifest = json.loads((VID / "narration_manifest.json").read_text())
    by_id = {s["id"]: s for s in manifest["scenes"]}
    lead_s = manifest.get("lead_in_ms", 900) / 1000.0

    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)
    src = VID / "rec.webm"

    clips: list[Path] = []

    # --- intro beat: hold the first frame for `lead_s` so the voice lands ---
    first_start = timeline[0]["start_ms"] / 1000.0
    lead_png = WORK / "lead.png"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{first_start:.3f}", "-i", str(src),
         "-frames:v", "1", "-vf", f"scale={W}:{H}", str(lead_png)])
    lead_clip = WORK / "clip_lead.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{lead_s:.3f}", "-i", str(lead_png),
         "-vf", f"fps={FPS},scale={W}:{H},format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", str(lead_clip)])
    clips.append(lead_clip)

    # --- one clip per scene, cut to the narration length --------------------
    for i, t in enumerate(timeline):
        want_ms = by_id[t["id"]]["duration_ms"]
        want_s = want_ms / 1000.0
        seg_s = (t["end_ms"] - t["start_ms"]) / 1000.0
        pad_s = max(0.0, want_s - seg_s)
        start_s = t["start_ms"] / 1000.0

        vf = f"fps={FPS},scale={W}:{H}"
        if pad_s > 0.001:
            vf += f",tpad=stop_mode=clone:stop_duration={pad_s:.3f}"
        vf += f",trim=duration={want_s:.3f},setpts=PTS-STARTPTS,format=yuv420p"

        # a gentle fade on the very first and very last picture beat
        if i == 0:
            vf += f",fade=t=in:st=0:d={XFADE}"
        if i == len(timeline) - 1:
            vf += f",fade=t=out:st={max(want_s - XFADE, 0):.3f}:d={XFADE}"

        clip = WORK / f"clip_{i:02d}.mp4"
        run(["ffmpeg", "-y", "-v", "error",
             "-ss", f"{start_s:.3f}", "-t", f"{seg_s:.3f}", "-i", str(src),
             "-vf", vf, "-an",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
             "-r", str(FPS), str(clip)])
        clips.append(clip)
        print(f"{t['id']:14s} cut {want_s:6.2f}s  (took {seg_s:5.2f}s, pad {pad_s:.2f}s)")

    # --- join the picture --------------------------------------------------
    listfile = WORK / "video_list.txt"
    listfile.write_text("".join(f"file '{c.name}'\n" for c in clips))
    silent = WORK / "silent.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", str(listfile), "-c", "copy", str(silent)])

    # --- build the voice track: intro silence, then narration in order -----
    audio_files = [ROOT / by_id[t["id"]]["audio"] for t in timeline]
    total_s = sum(by_id[t["id"]]["duration_ms"] for t in timeline) / 1000.0
    total_s += lead_s

    inputs: list[str] = []
    for a in audio_files:
        inputs += ["-i", str(a)]
    n = len(audio_files)
    chain = "".join(f"[{k}:a]" for k in range(n))
    fc = (f"{chain}concat=n={n}:v=0:a=1[narr];"
          f"[narr]adelay={int(lead_s*1000)}:all=1,"
          f"apad,atrim=duration={total_s:.3f},asetpts=PTS-STARTPTS,"
          f"loudnorm=I=-16:TP=-1.5:LRA=11,"
          f"afade=t=out:st={max(total_s - 1.2, 0):.3f}:d=1.2[out]")

    muxed = WORK / "voice.m4a"
    run(["ffmpeg", "-y", "-v", "error", *inputs,
         "-filter_complex", fc, "-map", "[out]",
         "-ar", "48000", "-ac", "1", "-c:a", "aac", "-b:a", "96k", str(muxed)])

    # --- single raw mux, then a size-targeted two-pass encode --------------
    raw = WORK / "muxed_raw.mp4"
    run(["ffmpeg", "-y", "-v", "error",
         "-i", str(silent), "-i", str(muxed),
         "-c:v", "copy", "-c:a", "copy", "-shortest", str(raw)])

    talk_kbps = SIZE_TARGET_B * 8 / total_s / 1000.0
    video_kbps = max(110, int(talk_kbps - AUDIO_KBPS - 6))
    log = WORK / "ffpass"

    enc = ["-c:v", "libx264", "-preset", "slow", "-profile:v", "high",
           "-b:v", f"{video_kbps}k",
           "-maxrate", f"{int(video_kbps * 1.7)}k",
           "-bufsize", f"{int(video_kbps * 3)}k",
           "-pix_fmt", "yuv420p", "-g", str(FPS * 5),
           "-passlogfile", str(log)]
    run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-an",
         *enc, "-pass", "1", "-f", "null", "/dev/null"])
    run(["ffmpeg", "-y", "-v", "error", "-i", str(raw),
         *enc, "-pass", "2",
         "-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k", "-ac", "1",
         "-movflags", "+faststart", str(OUT)])

    dur = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration,size",
         "-of", "default=nw=1", str(OUT)], capture_output=True, text=True).stdout
    mb = OUT.stat().st_size / 1e6
    print(f"\nnarration {total_s:.1f}s across {n} scenes")
    print(f"video {video_kbps} kbps + audio {AUDIO_KBPS} kbps  ->  {mb:.2f} MB "
          f"({SIZE_TARGET_B / 1e6:.1f} MB budget, {OUT.name})")
    print(dur.strip())
    if OUT.stat().st_size > 10_000_000:
        print("!! OVER THE 10 MB RULE — lower SIZE_TARGET_B", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
