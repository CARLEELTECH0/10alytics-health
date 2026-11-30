# MEDINE — 10Alytics Global Hackathon 2026 submission pack

**Team Hackermon** · **Famakinwa Adedeji · Jimoh Khalilulah Olamilekan · Oniyide Jesutofunmi Emmanuel**  
**10Alytics Global Hackathon 2026** · **Health track** · **Healthcare Capacity, Supplies and Waste** · **SDG 3 + SDG 12**  
**MEDINE = Predictive Healthcare Liquidity & Dispatch Network.** Public repo + README + all deliverables below are public. Synthetic data; modelled figures are **not real-world evidence**.

---

## Copy-paste LMS submission text

```text
Project name: MEDINE — Predictive Healthcare Liquidity & Dispatch Network
Team: Team Hackermon
Team Bio: Team Hackermon is a team of 400-level students at Lagos State University of Science and Technology (LASUSTECH), combining skills across AI, machine learning, software engineering, and hardware to build practical healthcare logistics tools.
Team members: Famakinwa Adedeji (Team Lead); Oniyide Jesutofunmi Emmanuel; Jimoh Khalilulah Olamilekan
Hackathon: 10Alytics Global Hackathon 2026
Track: Health
Challenge: Healthcare Capacity, Supplies and Waste
SDGs: SDG 3 (Good Health and Well-Being) + SDG 12 (Responsible Consumption and Production)

Live site (Vercel, no watermark): https://medine-10alytics-health.vercel.app
App (Vercel, no watermark): https://medine-10alytics-health.vercel.app/app.html
Public repo + README: https://github.com/CARLEELTECH0/10alytics-health
Deck PDF (single, <=12 pages): https://medine-10alytics-health.vercel.app/MEDINE_deck.pdf · repo source slides/MEDINE_deck.pdf
Pitch Video (face-to-camera + B-roll, 9.26 MB): video/medine_pitch.mp4
Demo Video (90s motion + narration, 9.09 MB): video/medine_demo.mp4 · https://medine-10alytics-health.vercel.app/media/medine_demo.mp4
Report: https://github.com/CARLEELTECH0/10alytics-health/blob/main/docs/REPORT.md
Submission pack: https://github.com/CARLEELTECH0/10alytics-health/blob/main/SUBMISSION.md

Summary:
MEDINE is not another dashboard. On the synthetic 32-country / 212-region / 4.93bn-population challenge dataset, it finds capacity that exists but sits in the wrong place, separates the common -10.72pt ED shock from country-specific residuals, benchmarks against structurally matched peers, models supply gaps and avoidable waste, scans medicine stock with FEFO 45-day + 7-day buffer, routes **organs & biologics** by ABO compatibility and cold-ischemia hours (CIT) via Air/Medevac Drone, matches clinician shifts, and emits an order: accept / dispatch / request supply. Decision spine: 52 critical regions, 57 idle, 0 countries hold both; 24 modelled pairings = 5 domestic + 19 cross-border; USD 681.3m closes modelled supply gap = 0.108% of USD 632.5bn annual avoidable cost. PROOF P1-P6 are re-derivable from out/proof_claims.csv and out/analysis.pkl. CLI service `python src/service.py --serve 8000`, `/orders`, `/stranded`, `MEDINE_LEDGER`, 5-column `item,system_id,qty,daily_use,expiry_date`, `ENGINE=medine/1.0`. Tests `python -m pytest tests -q`. No `git` required.

Reproduce:
python -m venv .venv
pip install -r requirements.txt
python -m pip install pytest
python src/pipeline.py
python -m pytest tests -q
streamlit run src/app.py
python src/service.py --serve 8000

Data honesty:
The six supplied files are synthetic; no inventory, expiry, procurement, environmental, or clinician-roster columns are in the supplied files. `data/inventory_ledger.csv` is a checked-in synthetic fixture; inventory, dispatch, waste, carbon, procurement, clinician matching, P1-P6 and dollar figures are modelled, not real-world evidence. External World Bank / WHO / NHS values are real and cited. No invoices or causal trial effects are claimed.

Team + members on deck title: slides/deck.html title slide says Team MEDINE + Famakinwa Adedeji + Jimoh Khalilulah + Oniyide Josutofunmi; slides/MEDINE_deck.pdf + docs/MEDINE_deck.pdf 12-page single PDF.
No late submission: submit before the 10Alytics deadline; voting window 30 Nov - 4 Dec 2026; public links are live now.
```

---

## Share-project blurbs

Hashtag suffix is exact, including the `10AlyticsGlobalHackaton` spelling requested.

### X / Twitter — ~280 chars

```text
MEDINE isn't another dashboard. It turns synthetic health data into orders: find stranded stock, price gaps, route capacity. 52 critical regions, 57 idle, USD681.3m modelled. Live + repo + deck. #10AlyticsGlobalHackaton #SDG12 #10AlyticsHackathon2026
```

### LinkedIn — ~600 chars

```text
MEDINE — Predictive Healthcare Liquidity & Dispatch Network

Most health analytics ends at a dashboard. MEDINE ends at an order. On synthetic data it separates the -10.72pt ED shock from country residuals, finds 52 critical vs 57 idle regions, models USD632.5bn avoidable cost, emits 24 modelled pairings + USD681.3m gap closure, and turns FEFO stock rescue into accept/dispatch/request-supply orders. Modelled, not real-world evidence.

Live: https://medine-10alytics-health.vercel.app/
Repo: https://github.com/CARLEELTECH0/10alytics-health
Deck: https://medine-10alytics-health.vercel.app/MEDINE_deck.pdf
#10AlyticsGlobalHackaton #SDG12 #10AlyticsHackathon2026
```

---

## Pre-submission checklist

Maps every official rule in the brief to where it is satisfied. "Public" means no login required; no private links; no hidden files required for judging.

| Official rule | Where satisfied | Status / evidence |
|---|---|---|
| **Deck PDF ≤12 single PDF** | `slides/MEDINE_deck.pdf`, `docs/MEDINE_deck.pdf`, live `https://medine-10alytics-health.vercel.app/MEDINE_deck.pdf`, source `slides/deck.html`, `slides/build_deck.py`, `slides/mkpdf.py` | **Done.** Single PDF; 12-page 16:9 deck; `@page{size:1280px 720px;margin:0}`; warm-neutral light + clinical teal (`#0f766e`) palette; not multiple PDFs; not >12 pages. |
| **Video ≤10MB MP4/MOV/MKV** | `video/medine_pitch.mp4` (face-to-camera pitch, 9.26 MB) & `video/medine_demo.mp4` (narrated demo, 9.09 MB), `docs/media/medine_demo.mp4`, `video/VIDEO_PACKAGE.md` | **Done.** `medine_pitch.mp4` (69.36s, 9,256,441 bytes) + `medine_demo.mp4` (89.40s, 9,090,120 bytes), both H.264 + AAC mono, 1280x720, 25fps, <10 MB. |
| **Public repo + README** | `https://github.com/CARLEELTECH0/10alytics-health`, `README.md` | **Done.** Public repo, comprehensive README, badges, live links, run/tests, data honesty, team, license/citation. |
| **All deliverables public** | Site `https://medine-10alytics-health.vercel.app/`, app `/app.html`, `docs/REPORT.md`, `MEDINE_deck.pdf`, `media/medine_demo.mp4`, repo `slides/`, `video/`, `docs/`, `SUBMISSION.md`, `README.md` | **Done.** No private-only deliverable; no account needed; no `<REPO_URL>` placeholder; no hidden source requirement; `out/` regenerable and gitignored. |
| **Team + members on deck title** | `slides/deck.html` title slide, `slides/MEDINE_deck.pdf`, `docs/MEDINE_deck.pdf`, `slides/build_deck.py` `TEAM_NAME` / `MEMBERS_HTML_FALLBACK`, `README.md` | **Done.** Title slide says **Team MEDINE** + members **Famakinwa Adedeji**, **Jimoh Khalilulah**, **Oniyide Josutofunmi**; `<title>` is `MEDINE — Healthcare Capacity, Supplies and Waste`. No invented members. |
| **No late submission** | This checklist + `video/VIDEO_PACKAGE.md` upload notes + voting plan below | **Done before deadline.** Submit LMS by official deadline; don't edit after lock; public links are live; voting 30 Nov–4 Dec 2026. |

### Rule aliases / what judges check

- **Single PDF deck, not 13+ pages:** `slides/MEDINE_deck.pdf`.
- **Video file type:** MP4; MOV/MKV also allowed by rule but not needed; **not** `webm` (`video/rec.webm` is source-only, not submission video).
- **Size:** `video/medine_demo.mp4` & `docs/media/medine_demo.mp4`: **9,092,637 bytes (9.09 MB)**, 89.40s (~1m 30s), well under the 10 MB cap.
- **Public:** GitHub repo `CARLEELTECH0/10alytics-health`, Pages `carleeltech0.github.io/10alytics-health`, public video; no auth; no private repo requirement.
- **No `git` commands required** for reproducibility; run `python src/pipeline.py` + `python -m pytest tests -q`.

---

## Voting plan — 30 Nov – 4 Dec

Public voting runs **30 Nov – 4 Dec**. All links are public, no account for viewers.

| When | Action |
|---|---|
| **Before 30 Nov** | Confirm LMS submission complete; confirm repo public; confirm site `/`, `/app.html`, `MEDINE_deck.pdf`, video `media/medine_demo.mp4`, `REPORT.md` work logged out; confirm `video/medine_demo.mp4` public + ≤10MB; no late submission. |
| **30 Nov** | Share X + LinkedIn blurbs with live site + repo + deck + video; pin message; use exact hashtags `#10AlyticsGlobalHackaton #SDG12 #10AlyticsHackathon2026`. |
| **30 Nov–3 Dec** | Ask team members + contacts to vote once; share `SUBMISSION.md` + live app; respond to questions; re-share with strongest evidence P1/P2/P5/P6 + order output, not raw dashboard screenshots. |
| **4 Dec** | Final reminder “last day to vote”; re-check links; stop editing deliverables; no late changes. |

---

## Local commands

```bash
python -m venv .venv
pip install -r requirements.txt
python -m pip install pytest
python src/pipeline.py
python -m pytest tests -q
streamlit run src/app.py
python src/service.py --serve 8000
```

This checkout uses `./.venv/bin/python`. `python src/report.py` regenerates `docs/REPORT.md`; **not needed for this submission pack**; `docs/REPORT.md` is not edited here. `python slides/build_deck.py` / `python slides/mkpdf.py` regenerate deck; `python site/build.py` regenerates `docs/`. No `git` commands required.
