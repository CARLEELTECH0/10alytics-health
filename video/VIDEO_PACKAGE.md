# MEDINE demo video — upload package

**14 scenes · ~306s (manifest `total_ms=305952`; rendered `video/medine_demo.mp4` duration 305.96s) · 1280x720 · 25fps · H.264 + AAC mono · ≤9.4MB.**  
**Submission file:** `video/medine_demo.mp4` (MP4; **9,076,946 bytes**; <10MB; <9.4MB). **Public embed copy:** `docs/media/medine_demo.mp4`. **Source manifest:** `video/narration_manifest.json`. **Do not upload** `video/rec.webm` or `video/audio/*.mp3`; `video/motion/` and `video/build/` are source/intermediate, not submission video. This document does not edit the manifest or video files.

MEDINE = **Predictive Healthcare Liquidity & Dispatch Network** · 10Alytics Global Hackathon 2026 · Health track · **Healthcare Capacity, Supplies and Waste** · **SDG 3 + SDG 12** · **Team MEDINE: Famakinwa Adedeji · Jimoh Khalilulah · Oniyide Josutofunmi**. Synthetic data; modelled not real evidence.

---

## File

| | |
|---|---|
| **Video (submission)** | `video/medine_demo.mp4` |
| **Video (public live embed)** | `docs/media/medine_demo.mp4`; `https://carleeltech0.github.io/10alytics-health/media/medine_demo.mp4` |
| **Thumbnail** | `video/thumbnail.png` |
| **Slides (PDF)** | `slides/MEDINE_deck.pdf`; `docs/MEDINE_deck.pdf`; `https://carleeltech0.github.io/10alytics-health/MEDINE_deck.pdf` |
| **Slides (HTML)** | `slides/deck.html` |
| **Narration manifest** | `video/narration_manifest.json` |
| **Narration audio** | `video/audio/scene_*.mp3` (per-scene; source, not standalone upload) |
| **Site** | `https://carleeltech0.github.io/10alytics-health/` |
| **App** | `https://carleeltech0.github.io/10alytics-health/app.html` |
| **Repo** | `https://github.com/CARLEELTECH0/10alytics-health` |
| **Report** | `docs/REPORT.md`; `https://carleeltech0.github.io/10alytics-health/REPORT.md` |

## Output profile

| Property | Required / actual |
|---|---|
| Scenes | **14** (see table; not old 12-scene or 3:24 package) |
| Duration | **~306s**; manifest `total_ms=305952`; rendered `video/medine_demo.mp4` **305.96s**; `lead_in_ms=900`; sum scene `duration_ms`=305,952 |
| Resolution | **1280x720** (16:9) |
| Frame rate | **25 fps** (`25/1`) |
| Video codec | **H.264** (`codec_name=h264`; allowed MP4/MOV/MKV upload; submission is MP4) |
| Audio codec | **AAC** (`codec_name=aac`) |
| Audio channels | **mono** (`channels=1`) |
| Container | **MP4** for `video/medine_demo.mp4` |
| Size | **≤9.4MB** target; actual `video/medine_demo.mp4` **9,076,946 bytes**; <10MB official cap |
| Narration voice | `en-GB-RyanNeural`, `rate=+10%` from manifest |
| Source truth | `video/narration_manifest.json` scene list; no extra scene invented |

**Honesty note:** `video/medine_demo.mp4` in this checkout measures 305.96s, 1280x720, 25fps, H.264+AAC mono, 9,076,946 bytes. `docs/media/medine_demo.mp4` is a separate public live embed already in `docs/`; it is not edited in this task. Use `video/medine_demo.mp4` for the 14-scene submission profile above. Re-render with your tool if your upload needs exactly `docs/media` asset; don't claim the public embed has 14 scenes unless you re-render it.

## Scene list — read from `video/narration_manifest.json`

**14 scenes.** `surface`: `slide` uses `slide` index; `app` uses `page`. `scroll=0.0` for all scenes. `audio` is relative repo path. Timestamps are cumulative `duration_ms`; total **305,952ms = 305.952s ~306s**. `lead_in_ms=900`. **Corrected scene list** reflects manifest exactly; old `VIDEO_PACKAGE.md` 3:24 / 1920x1080 / 8.9MB values are removed. App page names are manifest strings; `app_live` repeats `Live board`; `app_drug` and `app_int` are on `Live board`; `app_pharmacy` page is `Pharmacy`. `close` uses slide 11. `app` pages `Executive summary`, `Method & sources`, etc. not in manifest are not scenes.

| # | start | id | surface | slide | page | duration_ms | audio | scroll |
|---:|---|---|---|---:|---|---:|---|---:|
| 1 | 0:00 | `title` | `slide` | 0 | — | 11,280 | `video/audio/scene_title.mp3` | 0.0 |
| 2 | 0:11 | `problem` | `slide` | 1 | — | 16,536 | `video/audio/scene_problem.mp3` | 0.0 |
| 3 | 0:27 | `app_live` | `app` | — | `Live board` | 28,584 | `video/audio/scene_app_live.mp3` | 0.0 |
| 4 | 0:56 | `app_drug` | `app` | — | `Live board` | 20,880 | `video/audio/scene_app_drug.mp3` | 0.0 |
| 5 | 1:17 | `app_int` | `app` | — | `Live board` | 35,424 | `video/audio/scene_app_int.mp3` | 0.0 |
| 6 | 1:52 | `insight` | `slide` | 2 | — | 29,928 | `video/audio/scene_insight.mp3` | 0.0 |
| 7 | 2:22 | `method` | `slide` | 3 | — | 17,592 | `video/audio/scene_method.mp3` | 0.0 |
| 8 | 2:40 | `peers` | `slide` | 4 | — | 25,944 | `video/audio/scene_peers.mp3` | 0.0 |
| 9 | 3:06 | `app_capacity` | `app` | — | `Capacity & shock` | 12,456 | `video/audio/scene_app_capacity.mp3` | 0.0 |
| 10 | 3:18 | `app_supply` | `app` | — | `Supply & procurement` | 25,896 | `video/audio/scene_app_supply.mp3` | 0.0 |
| 11 | 3:44 | `app_waste` | `app` | — | `Waste & environment` | 16,392 | `video/audio/scene_app_waste.mp3` | 0.0 |
| 12 | 4:00 | `app_budget` | `app` | — | `Budget simulator` | 16,392 | `video/audio/scene_app_budget.mp3` | 0.0 |
| 13 | 4:17 | `app_pharmacy` | `app` | — | `Pharmacy` | 32,472 | `video/audio/scene_app_pharmacy.mp3` | 0.0 |
| 14 | 4:49 | `close` | `slide` | 11 | — | 16,176 | `video/audio/scene_close.mp3` | 0.0 |

**Total:** sum `duration_ms` = **305,952**; `total_ms` = **305952**; ~**306s**; not `3:24`. `page` em dash means `null`. `slide` em dash means `null`.

## Title

Pick one. Keep public links; no `<REPO_URL>` placeholder.

1. `MEDINE — separating the unavoidable from the fixable in health capacity`
2. `MEDINE: healthcare capacity, supplies and waste turned into a decision`
3. `One shock, not 32: a dispatch model for health capacity (MEDINE demo)`
4. `MEDINE — Predictive Healthcare Liquidity & Dispatch Network (14-scene demo)`

Suggested title: `MEDINE — Predictive Healthcare Liquidity & Dispatch Network · 10Alytics 2026`

## Description

```text
MEDINE — Predictive Healthcare Liquidity & Dispatch Network.
10Alytics Global Hackathon 2026 · Health track · Healthcare Capacity, Supplies and Waste · SDG 3 + SDG 12.
Team MEDINE: Famakinwa Adedeji · Jimoh Khalilulah · Oniyide Josutofunmi.

Every dashboard shows what is already wasted. MEDINE shows what is about to be wasted, and where to send it. Hospitals don't mainly have shortage; they have placement. MEDINE produces an order: accept / dispatch / request supply, not another dashboard.

14 scenes · ~306s · 1280x720 · 25fps · H.264 + AAC mono · ≤9.4MB.

THE PROBLEM
Synthetic 32-country / 212-region / 4.93bn-population health dataset. ED 4-hour compliance fell by a common -10.72 points in every country. The shock is unavoidable; the country-specific residual is not. 52 regions are critically short, 57 idle, 0 countries hold both. 23/32 persistent backlog. P1 r=-0.049 n=5936; P4 r=+0.580 n=1484; residual SD 2.68.

THE METHOD
DETECT -> PRICE -> ROUTE -> PROVE.
1. Shock/residual decomposition: common shock = cross-country median; residual = own change minus shock.
2. Peer benchmarking against structurally matched peers (k=6, z-scored World Bank/WHO covariates; GDP logged); 11 behind ED, 13 behind elective waiting in existing report, not invented.
3. Z-scored pull index `pull_z = level_z + surge_z`, within clinical family; regions are planning unit; same country first, same income group second; universal items route to highest pull.
4. Greedy + budget-constrained allocation; marginal patients per dollar; geometric diminishing returns; observational not causal.
5. FEFO 45-day horizon + 7-day safety buffer; `must_move_by=expiry-7`; rescuable `days_to_expiry>=7`; `HORIZON_DAYS=45`; `SAFETY_DAYS=7`.

WHAT IT FINDS
• 790,584,137 avoidable bed-days / year; USD 632,467,309,600 = USD 632.5bn modelled cost / year
• 29,963,138.8–70,757,280.3 t CO2e = 30.0–70.8 Mt; NHS SDU 37.9 / 89.5 kgCO2e per bed-day
• 52 / 57 / 0 critical / idle / both; 24 modelled pairings = 5 domestic + 19 cross-border; `dispatch_matches=5` domestic headline
• USD 681,297,509.59 = USD 681.3m closes modelled supply gap = 0.108% of USD 632.5bn
• Stock fixture 967 batches, 16 meds, 212 regions; 724 Healthy / 111 At risk / 63 Critical / 69 Expired; at risk 174 USD456,690.63; expired 69 USD889,563.66; rescuable 148 USD378,688.10; USD5.35m; hospital pharmacy 486/105,831/84/USD344,563 + community 481/45,357/93/USD234,468
• Clinicians modelled 9,893,946 total / 4,157,538 off duty / 747,925 shifts / 10->10 / 31 shifts / 45-min; drone `B171-FIL-11` Filgrastim 300mcg 2346 vials 9d USD75,072 TR-R03->TR-R01 41min
• PROOF P1 P1b P2 P3 P4 P5 P6 in `out/proof_claims.csv`, `out/analysis.pkl`, `docs/REPORT.md`

THE ORDER
`src/service.py`, `ENGINE=medine/1.0`, `REQUIRED=item,system_id,qty,daily_use`, `EXPIRY_KEYS=expiry_date|days_to_expiry`, `MEDINE_LEDGER`, 5-col `item,system_id,qty,daily_use,expiry_date`, `python src/service.py --serve 8000`, `/orders`, `/stranded`, `/health`, `/radar`, `/doctors`, `/orders?limit=5`, `/stranded?horizon=45`, `must_move_by`, `priority=CRITICAL|HIGH|NORMAL`, `route=same country|same income group`. Nothing dispatched silently; human accepts.

APP / SCENES
Live board; Capacity & shock; Supply & procurement; Waste & environment; Budget simulator; Pharmacy; hospital + community pharmacy; drone last-mile; clinician network. `app_capacity`, `app_supply`, `app_waste`, `app_budget`, `app_pharmacy` scenes match `video/narration_manifest.json`.

PROVENANCE
Synthetic 10Alytics challenge dataset 2018-2024; 32 countries; 212 fictional regions; no inventory/expiry/roster in six supplied files; checked-in synthetic `data/inventory_ledger.csv`; modelled figures not real-world evidence; external World Bank/WHO/NHS real and cited `external/SOURCES.md`; no invoices/causal trial claims.

LIVE
Site https://carleeltech0.github.io/10alytics-health/
App https://carleeltech0.github.io/10alytics-health/app.html
Deck https://carleeltech0.github.io/10alytics-health/MEDINE_deck.pdf
Video https://carleeltech0.github.io/10alytics-health/media/medine_demo.mp4
Repo https://github.com/CARLEELTECH0/10alytics-health
Report https://carleeltech0.github.io/10alytics-health/REPORT.md
Submission https://github.com/CARLEELTECH0/10alytics-health/blob/main/SUBMISSION.md
README https://github.com/CARLEELTECH0/10alytics-health/blob/main/README.md

CHAPTERS (14 scenes, ~306s; timestamps from `narration_manifest.json`)
0:00 title
0:11 problem
0:27 app_live
0:56 app_drug
1:17 app_int
1:52 insight
2:22 method
2:40 peers
3:06 app_capacity
3:18 app_supply
3:44 app_waste
4:00 app_budget
4:17 app_pharmacy
4:49 close
```

## Tags / hashtags

```text
health hackathon, healthcare analytics, health systems, capacity planning, dispatch, healthcare liquidity, healthcare waste, SDG 3, SDG 12, healthcare waste, carbon footprint, procurement optimisation, resource allocation, FEFO, pharmacy, community pharmacy, clinician matching, Python, Streamlit, DuckDB, data science, synthetic data, 10Alytics, MEDINE, 10AlyticsGlobalHackaton, 10AlyticsHackathon2026
#10AlyticsGlobalHackaton #SDG12 #10AlyticsHackathon2026 #SDG3 #healthcare #HealthcareCapacity #MEDINE
```

## Upload instructions

1. **Render/submit `video/medine_demo.mp4`.** Do not submit `docs/media/medine_demo.mp4` if you need the 14-scene ~306s profile; public embed is separate and not edited. Required profile: **MP4 (or MOV/MKV per official rule), H.264 video + AAC mono audio, 1280x720, 25fps, ~306s, ≤9.4MB, <10MB**. This checkout's `video/medine_demo.mp4` is **9,076,946 bytes** and measured **305.96s, 1280x720, 25fps, H.264+AAC mono**. Check size `≤9.4MB` before upload.
2. **Do not upload `video/rec.webm`** (source), `video/audio/*.mp3`, `video/motion/`, `video/build/`, `video/rec/`, `video/streamlit.log`. MP4/MOV/MKV only for final.
3. **Public, not Unlisted.** Public voting runs **30 Nov – 4 Dec 2026**; links work without account. No `<REPO_URL>`; use `https://github.com/CARLEELTECH0/10alytics-health`, `https://carleeltech0.github.io/10alytics-health/`, `https://carleeltech0.github.io/10alytics-health/app.html`, `https://carleeltech0.github.io/10alytics-health/MEDINE_deck.pdf`, `https://carleeltech0.github.io/10alytics-health/REPORT.md`.
4. **Title + description + chapters + tags.** Paste description above including 14-scene chapter block. Chapter timestamps from manifest. `0:00 title`, `0:11 problem`, `0:27 app_live`, `0:56 app_drug`, `1:17 app_int`, `1:52 insight`, `2:22 method`, `2:40 peers`, `3:06 app_capacity`, `3:18 app_supply`, `3:44 app_waste`, `4:00 app_budget`, `4:17 app_pharmacy`, `4:49 close`.
5. **Thumbnail.** Set manually `video/thumbnail.png`. Not use `docs/media/og.png` unless intended; cannot edit.
6. **Audio.** AAC mono. Per-scene narration `video/audio/scene_*.mp3`, `en-GB-RyanNeural`, `rate=+10%`, `lead_in_ms=900`. Final muxed file already contains narration; don't add separate MP3 tracks.
7. **Synthetic honesty.** Keep synthetic-data notice; no real-world evidence; modelled not measured; no invoices; external cited factors real. Team + members on deck title; video references `slides/MEDINE_deck.pdf`.
8. **Size + no late.** Recheck final MP4 ≤10MB official, ≤9.4MB package target; no late submission; voting 30 Nov–4 Dec.

### Rebuild (do not run in docs-only ownership; commands for video owners)

```bash
./.venv/bin/python video/gen_narration.py   # re-voice; requires extra video deps
./.venv/bin/python video/record.py          # record source
./.venv/bin/python video/assemble.py        # cut/mux
# final check target: 1280x720 25fps H264+AAC mono <=9.4MB
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,channels -show_entries format=duration -of default=noprint_wrappers=1 video/medine_demo.mp4
```

`video/VIDEO_PACKAGE.md` itself only needs updating; `video/narration_manifest.json`, `video/medine_demo.mp4`, `docs/media/medine_demo.mp4`, `video/motion*`, `video/audio`, `site/`, `slides/`, `src/`, `docs/REPORT.md`, `docs/app.html`, `docs/index.html` are not edited.
