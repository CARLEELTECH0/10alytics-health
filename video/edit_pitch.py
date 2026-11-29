"""Edit the Team MEDINE face-to-camera pitch video with motion B-roll & real-life photos.

Produces video/medine_pitch.mp4 (1280x720, 25fps, H.264 + AAC mono, strictly < 10 MB)
combining:
  - VID_20261129_180806.mp4 (Adedeji, trimmed 0.45s..42.70s)
  - VID_20261129_181732.mp4 (Khalilulah, trimmed 0.50s..27.75s)
  - Real-life clinical photos (pharmacy_shelf.jpg, hospital_ward.jpg, drone_delivery.jpg)
  - Motion graphics clip (video/motion/clips/story_rescue.mp4)
  - Live app screenshot (site/shots/live.png)
  - Clean lower-thirds, broadcast loudness normalization, and PiP speaker overlay
    during B-roll so faces stay connected throughout.

Run:
    ./.venv/bin/python video/edit_pitch.py
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = ROOT / "video"
RAW_DIR = VID / "medine video of us "
WORK = VID / "pitch_build"
OUT = VID / "medine_pitch.mp4"

CLIP1 = RAW_DIR / "VID_20261129_180806.mp4"
CLIP2 = RAW_DIR / "VID_20261129_181732.mp4"
RESCUE_CLIP = VID / "motion" / "clips" / "story_rescue.mp4"
PHOTOS = ROOT / "slides" / "photos"
SHOTS = ROOT / "site" / "shots"

W, H, FPS = 1280, 720, 25
AUDIO_KBPS = 96
SIZE_TARGET_B = 9_400_000
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def run(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stderr}")
    return res.stdout.strip()


def dur_s(path: Path) -> float:
    return float(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(path),
    ]))


def esc(txt: str) -> str:
    return txt.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def make_broll_photo(img: Path, out: Path, seconds: float, zoom_dir: str = "in") -> None:
    """Turn a still photo into a smooth 1280x720@25fps Ken Burns motion clip."""
    n = int(round(seconds * FPS))
    if zoom_dir == "in":
        z_expr = f"1+0.08*(on/{n})"
        x_expr = "iw/2-(iw/zoom/2)"
    else:
        z_expr = f"1.08-0.08*(on/{n})"
        x_expr = f"iw/2-(iw/zoom/2)+20*sin(on/{n}*3.14)"
    vf = (
        f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='ih/2-(ih/zoom/2)':"
        f"d={n}:s={W}x{H}:fps={FPS},format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-i", str(img),
        "-vf", vf, "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-an", str(out),
    ])


def make_app_pan(img: Path, out: Path, seconds: float) -> None:
    """Gentle 1280x720 showcase pan over an app screenshot."""
    n = int(round(seconds * FPS))
    vf = (
        f"scale=1280:-1,"
        f"zoompan=z='1.04+0.04*(on/{n})':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(on/{n})':"
        f"d={n}:s={W}x{H}:fps={FPS},format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-i", str(img),
        "-vf", vf, "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-an", str(out),
    ])


def prep_speaker(src: Path, start: float, end: float, out: Path) -> float:
    """Trim dead air, normalize loudness, and downscale 4K 60fps -> 1280x720@25fps."""
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{start:.2f}", "-to", f"{end:.2f}", "-i", str(src),
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p",
        "-af", "highpass=f=85,loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "1",
        str(out),
    ])
    return dur_s(out)


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)

    print("1/4 Preparing trimmed & normalized speaker clips...")
    sp1 = WORK / "sp1.mp4"
    sp2 = WORK / "sp2.mp4"
    d1 = dur_s(sp1) if sp1.exists() and sp1.stat().st_size > 100_000 else prep_speaker(CLIP1, 0.45, 42.70, sp1)
    d2 = dur_s(sp2) if sp2.exists() and sp2.stat().st_size > 100_000 else prep_speaker(CLIP2, 0.50, 27.75, sp2)
    print(f"    Adedeji: {d1:.2f}s | Khalilulah: {d2:.2f}s")

    # Join audio with 0.25s crossfade and create continuous speaker video track
    joined_sp = WORK / "speakers_joined.mp4"
    if not (joined_sp.exists() and joined_sp.stat().st_size > 100_000):
        xfade_d = 0.25
        offset = d1 - xfade_d
        run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(sp1), "-i", str(sp2),
            "-filter_complex",
            f"[0:v][1:v]xfade=transition=fade:duration={xfade_d}:offset={offset:.3f}[v];"
            f"[0:a][1:a]acrossfade=d={xfade_d}[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "16",
            "-c:a", "aac", "-b:a", "128k", str(joined_sp),
        ])
    total_s = dur_s(joined_sp)
    print(f"    Joined pitch duration: {total_s:.2f}s")

    print("2/4 Rendering B-roll & motion cutaway layers...")
    b_pharm = WORK / "b_pharm.mp4"
    b_ward = WORK / "b_ward.mp4"
    b_drone = WORK / "b_drone.mp4"
    b_app = WORK / "b_app.mp4"
    if not (b_pharm.exists() and b_pharm.stat().st_size > 100_000):
        make_broll_photo(PHOTOS / "pharmacy_shelf.jpg", b_pharm, 8.2, "in")
    if not (b_ward.exists() and b_ward.stat().st_size > 100_000):
        make_broll_photo(PHOTOS / "hospital_ward.jpg", b_ward, 7.2, "out")
    if not (b_drone.exists() and b_drone.stat().st_size > 100_000):
        make_broll_photo(PHOTOS / "drone_delivery.jpg", b_drone, 4.5, "in")
    make_app_pan(SHOTS / "live.png", b_app, 7.2)

    # Trim story_rescue.mp4 to 12.2s starting at 4.0s (right when drone + live UI are active)
    b_motion = WORK / "b_motion.mp4"
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", "4.0", "-t", "12.2", "-i", str(RESCUE_CLIP),
        "-vf", f"scale={W}:{H},fps={FPS},format=yuv420p",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-an", str(b_motion),
    ])

    print("3/4 Compositing B-roll cutaways, PiP speaker, and clinical lower-thirds...")
    # Timeline windows (seconds on joined_sp):
    #  0.0 -  8.0 : Adedeji full + lower-third
    #  8.0 - 16.0 : pharmacy_shelf B-roll + Adedeji PiP (bottom-right)
    # 16.0 - 23.0 : hospital_ward B-roll + Adedeji PiP
    # 23.0 - 30.0 : Adedeji full
    # 30.0 - 42.0 : story_rescue motion video + Adedeji PiP
    # 42.0 - 49.0 : Khalilulah full + lower-third
    # 49.0 - 53.3 : drone_delivery B-roll + Khalilulah PiP
    # 53.3 - 60.3 : live.png app showcase + Khalilulah PiP
    # 60.3 - end  : Khalilulah full + closing banner
    pip_w, pip_h = 336, 189
    pip_x, pip_y = W - pip_w - 24, H - pip_h - 24

    # Build a single B-roll overlay composite over joined_sp, then overlay PiP speaker on top during B-roll windows
    fc = (
        f"[1:v]setpts=PTS-STARTPTS+8.0/TB[p1];"
        f"[2:v]setpts=PTS-STARTPTS+16.0/TB[p2];"
        f"[3:v]setpts=PTS-STARTPTS+30.0/TB[p3];"
        f"[4:v]setpts=PTS-STARTPTS+49.0/TB[p4];"
        f"[5:v]setpts=PTS-STARTPTS+53.3/TB[p5];"
        f"[0:v]split=2[sp_base][sp_pip_src];"
        f"[sp_pip_src]scale={pip_w}:{pip_h},drawbox=x=0:y=0:w=iw:h=ih:color=#0f766e@0.95:t=4[pip];"
        f"[sp_base][p1]overlay=0:0:enable='between(t,8.0,16.0)':eof_action=pass[v1];"
        f"[v1][p2]overlay=0:0:enable='between(t,16.0,23.0)':eof_action=pass[v2];"
        f"[v2][p3]overlay=0:0:enable='between(t,30.0,42.0)':eof_action=pass[v3];"
        f"[v3][p4]overlay=0:0:enable='between(t,49.0,53.3)':eof_action=pass[v4];"
        f"[v4][p5]overlay=0:0:enable='between(t,53.3,60.3)':eof_action=pass[v5];"
        f"[v5][pip]overlay={pip_x}:{pip_y}:enable='between(t,8.0,23.0)+between(t,30.0,42.0)+between(t,49.0,60.3)'[vpip];"
        # Clean lower-thirds & contextual pills
        f"[vpip]"
        f"drawbox=x=32:y=614:w=470:h=68:color=#0f766e@0.92:t=fill:enable='between(t,0.6,7.4)',"
        f"drawtext=fontfile={FONT}:text='{esc('Famakinwa Adedeji')}':fontsize=23:fontcolor=white:x=50:y=624:enable='between(t,0.6,7.4)',"
        f"drawtext=fontfile={FONT_REG}:text='{esc('Team Lead · MEDINE')}':fontsize=16:fontcolor=#d1fae5:x=50:y=654:enable='between(t,0.6,7.4)',"
        f"drawbox=x=32:y=614:w=440:h=68:color=#0f766e@0.92:t=fill:enable='between(t,42.4,48.6)',"
        f"drawtext=fontfile={FONT}:text='{esc('Jimoh Khalilulah')}':fontsize=23:fontcolor=white:x=50:y=624:enable='between(t,42.4,48.6)',"
        f"drawtext=fontfile={FONT_REG}:text='{esc('Co-Builder · Team MEDINE')}':fontsize=16:fontcolor=#d1fae5:x=50:y=654:enable='between(t,42.4,48.6)',"
        # Context pills during B-roll
        f"drawbox=x=28:y=24:w=370:h=40:color=#1a1815@0.82:t=fill:enable='between(t,8.0,16.0)',"
        f"drawtext=fontfile={FONT}:text='{esc('RURAL CLINICS · EXPIRING INSULIN')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,8.0,16.0)',"
        f"drawbox=x=28:y=24:w=430:h=40:color=#1a1815@0.82:t=fill:enable='between(t,16.0,23.0)',"
        f"drawtext=fontfile={FONT}:text='{esc('EMPTY BEDS & STAFF · $632.5BN/YR WASTE')}':fontsize=15:fontcolor=#fcd34d:x=44:y=36:enable='between(t,16.0,23.0)',"
        f"drawbox=x=28:y=24:w=490:h=40:color=#1a1815@0.82:t=fill:enable='between(t,30.0,42.0)',"
        f"drawtext=fontfile={FONT}:text='{esc('MEDINE · DRONE, VAN & BIKE · $378,688 RESCUED')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,30.0,42.0)',"
        f"drawbox=x=28:y=24:w=450:h=40:color=#1a1815@0.82:t=fill:enable='between(t,49.0,60.3)',"
        f"drawtext=fontfile={FONT}:text='{esc('LIVE APP · UPLOAD STOCK CSV OR CONNECT')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,49.0,60.3)',"
        # Closing CTA banner
        f"drawbox=x=32:y=614:w=640:h=68:color=#0f766e@0.92:t=fill:enable='gte(t,61.0)',"
        f"drawtext=fontfile={FONT}:text='{esc('TEAM HACKERMON · MEDINE')}':fontsize=21:fontcolor=white:x=50:y=624:enable='gte(t,61.0)',"
        f"drawtext=fontfile={FONT_REG}:text='{esc('Catch the waste before it happens · 10Alytics Global Hackathon 2026')}':fontsize=14:fontcolor=#d1fae5:x=50:y=654:enable='gte(t,61.0)'[vout]"
    )

    comp = WORK / "composited.mp4"
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(joined_sp),
        "-i", str(b_pharm),
        "-i", str(b_ward),
        "-i", str(b_motion),
        "-i", str(b_drone),
        "-i", str(b_app),
        "-filter_complex", fc,
        "-map", "[vout]", "-map", "0:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-c:a", "copy", str(comp),
    ])

    print("4/4 Running 2-pass H.264 encode strictly under 9.4 MB...")
    video_kbps = int((SIZE_TARGET_B * 8 / total_s) / 1000 - AUDIO_KBPS - 32)
    video_kbps = max(350, min(video_kbps, 1100))
    log = str(WORK / "ffpass")
    common = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(comp),
        "-c:v", "libx264", "-b:v", f"{video_kbps}k",
        "-maxrate", f"{int(video_kbps * 1.4)}k",
        "-bufsize", f"{video_kbps * 2}k",
        "-pix_fmt", "yuv420p", "-preset", "slow",
        "-passlogfile", log,
    ]
    run([*common, "-pass", "1", "-an", "-f", "mp4", "/dev/null"])
    run([*common, "-pass", "2", "-c:a", "aac", "-b:a", f"{AUDIO_KBPS}k",
         "-movflags", "+faststart", str(OUT)])

    sz = OUT.stat().st_size
    print(f"\nwrote {OUT}  ({sz / 1e6:.2f} MB, {sz:,} bytes, {total_s:.2f}s @ {video_kbps}k video + {AUDIO_KBPS}k audio)")
    assert sz < 10_000_000, f"{OUT} exceeds 10 MB ({sz} bytes)"


if __name__ == "__main__":
    main()
