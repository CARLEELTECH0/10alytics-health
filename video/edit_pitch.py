"""Edit the Team Hackermon (MEDINE) face-to-camera pitch video with synced subtitles and topic-matched B-roll.

Produces video/medine_pitch.mp4 (1280x720, 25fps, H.264 + AAC mono, strictly < 10 MB)
with burned-in subtitles and B-roll visuals matched to every spoken beat:
  - 0.00 -  3.55s : Adedeji intro + lower-third
  - 3.55 - 14.00s : rural_insulin.jpg (expiring insulin at rural clinic vs hospital shortage)
  - 14.00 - 20.60s : empty_beds.jpg (idle beds & off-duty clinicians)
  - 20.60 - 27.00s : Adedeji full ("Healthcare doesn't lack medicine or beds — it has a routing problem. So we built MEDINE.")
  - 27.00 - 35.40s : courier_dispatch.jpg (drone, van, courier vehicles)
  - 35.40 - 42.05s : story_rescue.mp4 ($378,000+ medicine rescued)
  - 42.05 - 44.30s : Khalilulah intro + lower-third
  - 44.30 - 50.60s : app_upload.png (upload stock CSV + live transfers, even offline)
  - 50.60 - 55.10s : app_beds.png (extra beds & doctors available)
  - 55.10 - 64.30s : regional_network.jpg (32 countries, 212 regions, $632B waste/yr)
  - 64.30 - 69.36s : Khalilulah closing + Team Hackermon CTA banner

Run:
    ./.venv/bin/python video/edit_pitch.py
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VID = ROOT / "video"
RAW_DIR = VID / "medine video of us "
BROLL = VID / "broll"
WORK = VID / "pitch_build"
OUT = VID / "medine_pitch.mp4"
ASS_PATH = VID / "pitch.ass"

CLIP1 = RAW_DIR / "VID_20261129_180806.mp4"
CLIP2 = RAW_DIR / "VID_20261129_181732.mp4"
RESCUE_CLIP = VID / "motion" / "clips" / "story_rescue.mp4"

W, H, FPS = 1280, 720, 25
AUDIO_KBPS = 96
SIZE_TARGET_B = 9_400_000
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

# Exact spoken-phrase subtitle segments (matched to silencedetect boundaries)
SUBTITLES: list[tuple[float, float, str]] = [
    (0.05, 3.30, "Hi everyone, I am Adedeji from Team Hackermon."),
    (3.55, 6.00, "Imagine a rural clinic throwing away insulin tonight,"),
    (6.05, 10.20, "while 20 minutes away there's a hospital turning away patients"),
    (10.20, 13.95, "because they don't have enough insulin."),
    (14.20, 18.60, "At the same time, hospital beds and off-duty officers"),
    (18.60, 20.55, "sit by nearby without doing anything."),
    (20.80, 24.95, "Healthcare doesn't lack medicine or beds."),
    (24.95, 26.75, "It has a routing problem."),
    (26.85, 30.40, "So we built MEDINE."),
    (30.55, 34.10, "Every day it spots medicine before it expires"),
    (34.15, 37.80, "and automatically tells the clinic where to send it"),
    (37.85, 40.15, "using drone, van, or courier vehicles."),
    (40.25, 42.10, "During our demo, we saved $378,000 of medicine alone."),
    (42.20, 44.30, "I'm Khalilulah."),
    (44.40, 47.20, "With MEDINE, any hospital or pharmacy can open our app,"),
    (47.25, 50.70, "upload their current stock list, and immediately see what to ship,"),
    (50.75, 55.20, "what to accept, and where extra beds or doctors are available — even offline."),
    (55.25, 58.30, "Across 32 countries and 212 regions,"),
    (58.35, 64.35, "small smart transfers like this can cut into $632 billion of wasted healthcare a year."),
    (64.45, 67.00, "We are Team Hackermon."),
    (67.05, 69.25, "Vote for us to catch medical waste before it happens."),
]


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


def ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(path: Path) -> None:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,26,&H00FFFFFF,&H000000FF,&H000F172A,&HB80F172A,-1,0,0,0,100,100,0,0,4,10,0,2,80,80,22,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for st, en, txt in SUBTITLES:
        lines.append(f"Dialogue: 0,{ass_time(st)},{ass_time(en)},Default,,0,0,0,,{txt}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_broll_photo(img: Path, out: Path, seconds: float, zoom_dir: str = "in") -> None:
    """Turn a still photo into a smooth 1280x720@25fps Ken Burns motion clip."""
    n = int(round(seconds * FPS))
    if zoom_dir == "in":
        z_expr = f"1+0.08*(on/{n})"
        x_expr = "iw/2-(iw/zoom/2)"
    else:
        z_expr = f"1.08-0.08*(on/{n})"
        x_expr = f"iw/2-(iw/zoom/2)+18*sin(on/{n}*3.14)"
    vf = (
        f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='ih/2-(ih/zoom/2)':"
        f"d={n}:s={W}x{H}:fps={FPS},format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-i", str(img),
        "-vf", vf, "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-an", str(out),
    ])


def make_app_pan(img: Path, out: Path, seconds: float) -> None:
    """Gentle 1280x720 showcase zoom over a 1280x720 app screenshot."""
    n = int(round(seconds * FPS))
    vf = (
        f"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
        f"zoompan=z='1.02+0.05*(on/{n})':x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*0.35':"
        f"d={n}:s={W}x{H}:fps={FPS},format=yuv420p"
    )
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-i", str(img),
        "-vf", vf, "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-an", str(out),
    ])


def prep_speaker(src: Path, start: float, end: float, out: Path) -> float:
    """Trim dead air, normalize loudness, and downscale 4K 60fps -> 1280x720@25fps."""
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", f"{start:.2f}", "-to", f"{end:.2f}", "-i", str(src),
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p",
        "-af", "highpass=f=85,loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "1",
        str(out),
    ])
    return dur_s(out)


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    write_ass(ASS_PATH)

    print("1/4 Preparing trimmed & normalized speaker clips...")
    sp1 = WORK / "sp1.mp4"
    sp2 = WORK / "sp2.mp4"
    d1 = dur_s(sp1) if sp1.exists() and sp1.stat().st_size > 100_000 else prep_speaker(CLIP1, 0.45, 42.70, sp1)
    d2 = dur_s(sp2) if sp2.exists() and sp2.stat().st_size > 100_000 else prep_speaker(CLIP2, 0.50, 27.75, sp2)
    print(f"    Adedeji: {d1:.2f}s | Khalilulah: {d2:.2f}s")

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
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
            "-c:a", "aac", "-b:a", "128k", str(joined_sp),
        ])
    total_s = dur_s(joined_sp)
    print(f"    Joined pitch duration: {total_s:.2f}s")

    print("2/4 Rendering topic-matched B-roll & app showcase layers...")
    b_ins = WORK / "b_ins.mp4"
    b_beds = WORK / "b_beds.mp4"
    b_cour = WORK / "b_cour.mp4"
    b_resc = WORK / "b_resc.mp4"
    b_up = WORK / "b_up.mp4"
    b_apbd = WORK / "b_apbd.mp4"
    b_net = WORK / "b_net.mp4"

    make_broll_photo(BROLL / "rural_insulin.jpg", b_ins, 10.6, "in")       # 3.55..14.00
    make_broll_photo(BROLL / "empty_beds.jpg", b_beds, 6.8, "out")         # 14.00..20.60
    make_broll_photo(BROLL / "courier_dispatch.jpg", b_cour, 8.6, "in")    # 27.00..35.40
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-ss", "4.0", "-t", "6.8", "-i", str(RESCUE_CLIP),
        "-vf", f"scale={W}:{H},fps={FPS},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-an", str(b_resc),
    ])                                                                      # 35.40..42.05
    make_app_pan(BROLL / "app_upload.png", b_up, 6.5)                      # 44.30..50.60
    make_app_pan(BROLL / "app_beds.png", b_apbd, 4.7)                      # 50.60..55.10
    make_broll_photo(BROLL / "regional_network.jpg", b_net, 9.4, "out")    # 55.10..64.30

    print("3/4 Compositing B-roll, PiP, lower-thirds, context pills, and subtitles...")
    pip_w, pip_h = 312, 176
    pip_x, pip_y = W - pip_w - 24, H - pip_h - 88  # sits cleanly above bottom subtitle band

    ass_escaped = str(ASS_PATH).replace("\\", "\\\\").replace(":", "\\:")
    fc = (
        f"[1:v]setpts=PTS-STARTPTS+3.55/TB[p1];"
        f"[2:v]setpts=PTS-STARTPTS+14.00/TB[p2];"
        f"[3:v]setpts=PTS-STARTPTS+27.00/TB[p3];"
        f"[4:v]setpts=PTS-STARTPTS+35.40/TB[p4];"
        f"[5:v]setpts=PTS-STARTPTS+44.30/TB[p5];"
        f"[6:v]setpts=PTS-STARTPTS+50.60/TB[p6];"
        f"[7:v]setpts=PTS-STARTPTS+55.10/TB[p7];"
        f"[0:v]split=2[sp_base][sp_pip_src];"
        f"[sp_pip_src]scale={pip_w}:{pip_h},drawbox=x=0:y=0:w=iw:h=ih:color=#0f766e@0.95:t=4[pip];"
        f"[sp_base][p1]overlay=0:0:enable='between(t,3.55,14.00)':eof_action=pass[v1];"
        f"[v1][p2]overlay=0:0:enable='between(t,14.00,20.60)':eof_action=pass[v2];"
        f"[v2][p3]overlay=0:0:enable='between(t,27.00,35.40)':eof_action=pass[v3];"
        f"[v3][p4]overlay=0:0:enable='between(t,35.40,42.05)':eof_action=pass[v4];"
        f"[v4][p5]overlay=0:0:enable='between(t,44.30,50.60)':eof_action=pass[v5];"
        f"[v5][p6]overlay=0:0:enable='between(t,50.60,55.10)':eof_action=pass[v6];"
        f"[v6][p7]overlay=0:0:enable='between(t,55.10,64.30)':eof_action=pass[v7];"
        f"[v7][pip]overlay={pip_x}:{pip_y}:enable='between(t,3.55,20.60)+between(t,27.00,42.05)+between(t,44.30,64.30)'[vpip];"
        f"[vpip]"
        # Speaker lower-thirds placed top-left so they never collide with bottom subtitles
        f"drawbox=x=28:y=24:w=440:h=64:color=#0f766e@0.92:t=fill:enable='between(t,0.3,3.4)',"
        f"drawtext=fontfile={FONT}:text='{esc('Famakinwa Adedeji')}':fontsize=22:fontcolor=white:x=44:y=33:enable='between(t,0.3,3.4)',"
        f"drawtext=fontfile={FONT_REG}:text='{esc('Team Lead · Team Hackermon (MEDINE)')}':fontsize=15:fontcolor=#d1fae5:x=44:y=61:enable='between(t,0.3,3.4)',"
        f"drawbox=x=28:y=24:w=420:h=64:color=#0f766e@0.92:t=fill:enable='between(t,42.1,44.25)',"
        f"drawtext=fontfile={FONT}:text='{esc('Jimoh Khalilulah')}':fontsize=22:fontcolor=white:x=44:y=33:enable='between(t,42.1,44.25)',"
        f"drawtext=fontfile={FONT_REG}:text='{esc('Co-Builder · Team Hackermon (MEDINE)')}':fontsize=15:fontcolor=#d1fae5:x=44:y=61:enable='between(t,42.1,44.25)',"
        # Context pills synced to exact spoken topic
        f"drawbox=x=28:y=24:w=360:h=40:color=#0f172a@0.85:t=fill:enable='between(t,3.55,14.00)',"
        f"drawtext=fontfile={FONT}:text='{esc('RURAL CLINIC · EXPIRING INSULIN')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,3.55,14.00)',"
        f"drawbox=x=28:y=24:w=390:h=40:color=#0f172a@0.85:t=fill:enable='between(t,14.00,20.60)',"
        f"drawtext=fontfile={FONT}:text='{esc('IDLE BEDS & OFF-DUTY CLINICIANS')}':fontsize=15:fontcolor=#fcd34d:x=44:y=36:enable='between(t,14.00,20.60)',"
        f"drawbox=x=28:y=24:w=380:h=40:color=#0f172a@0.85:t=fill:enable='between(t,27.00,35.40)',"
        f"drawtext=fontfile={FONT}:text='{esc('MEDINE · DRONE, VAN & COURIER')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,27.00,35.40)',"
        f"drawbox=x=28:y=24:w=420:h=40:color=#0f172a@0.85:t=fill:enable='between(t,35.40,42.05)',"
        f"drawtext=fontfile={FONT}:text='{esc('$378,688 MEDICINE RESCUED · 148 ORDERS')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,35.40,42.05)',"
        f"drawbox=x=28:y=24:w=460:h=40:color=#0f172a@0.85:t=fill:enable='between(t,44.30,50.60)',"
        f"drawtext=fontfile={FONT}:text='{esc('LIVE APP · UPLOAD STOCK CSV · OFFLINE READY')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,44.30,50.60)',"
        f"drawbox=x=28:y=24:w=400:h=40:color=#0f172a@0.85:t=fill:enable='between(t,50.60,55.10)',"
        f"drawtext=fontfile={FONT}:text='{esc('LIVE APP · BEDS & DOCTOR AVAILABILITY')}':fontsize=15:fontcolor=#5eead4:x=44:y=36:enable='between(t,50.60,55.10)',"
        f"drawbox=x=28:y=24:w=460:h=40:color=#0f172a@0.85:t=fill:enable='between(t,55.10,64.30)',"
        f"drawtext=fontfile={FONT}:text='{esc('32 COUNTRIES · 212 REGIONS · $632B WASTE/YR')}':fontsize=15:fontcolor=#fcd34d:x=44:y=36:enable='between(t,55.10,64.30)',"
        # Closing CTA top-left badge
        f"drawbox=x=28:y=24:w=520:h=64:color=#0f766e@0.92:t=fill:enable='gte(t,64.30)',"
        f"drawtext=fontfile={FONT}:text='{esc('TEAM HACKERMON · MEDINE')}':fontsize=21:fontcolor=white:x=44:y=33:enable='gte(t,64.30)',"
        f"drawtext=fontfile={FONT_REG}:text='{esc('10Alytics Global Hackathon 2026 · Health Track')}':fontsize=14:fontcolor=#d1fae5:x=44:y=61:enable='gte(t,64.30)',"
        f"ass='{ass_escaped}'[vout]"
    )

    comp = WORK / "composited.mp4"
    run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(joined_sp),
        "-i", str(b_ins),
        "-i", str(b_beds),
        "-i", str(b_cour),
        "-i", str(b_resc),
        "-i", str(b_up),
        "-i", str(b_apbd),
        "-i", str(b_net),
        "-filter_complex", fc,
        "-map", "[vout]", "-map", "0:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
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
