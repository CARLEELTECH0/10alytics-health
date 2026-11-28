# Submission pack — MEDINE

10Alytics Global Hackathon 2026 · Track 1: Health · SDG 3 & SDG 12

## Deliverables

| Deliverable | Artefact | Status |
|---|---|---|
| Analysis report | `docs/REPORT.md` (388 lines, generated from the pipeline) | done |
| Live demo | Streamlit app, 6 pages (`src/app.py`) | runs locally; **needs a public URL** |
| Slides | `slides/deck.html` + `slides/MEDINE_deck.pdf` (12 pages) | done |
| Video | `video/medine_demo.mp4` (3:24) + upload copy in `video/VIDEO_PACKAGE.md` | done; **needs a public URL** |
| Code | this repository | done, private |

## Paste-ready answers

**One-line pitch**

> Every dashboard shows what is already wasted; MEDINE shows what is about to be
> wasted, and where to send it.

**What we built**

> A 6-page decision app over the synthetic 32-country / 212-region challenge
> dataset, plus a reproducible pipeline (DuckDB → metrics → 10 algorithms →
> report). It separates the pandemic shock every country shared from the
> country-specific residual that a board can actually act on, benchmarks
> countries only against structurally matched peers using real World Bank / WHO
> covariates, models supply availability and procurement because the dataset has
> no inventory columns at all, prices avoidable waste and carbon with published
> NHS emission factors, and ends in a constrained allocation optimiser that turns
> a budget into a costed line-by-line plan.

**Why it is different**

> Most submissions average the shared shock and the country-specific effect into
> one number and rank a league table. That mix is why the ranking is unstable and
> why the advice is generic. We split them first: the common ED shock is −10.72
> points in every country, and the residual SD of 2.68 is the only actionable
> part. Then we refuse to rank countries against each other unless they are
> structurally similar — 11 of 32 are genuinely behind on ED care, 13 on elective
> waiting, and the two verdicts disagree for 22 countries. Finally we check
> whether capacity is missing or merely misplaced: 52 regions are critically
> stressed while 57 sit idle, and **no country contains both**, which is the
> finding that moves the recommendation from "build more" to "move what exists".

**External data (cited, not asserted)**

> World Bank / WHO Indicators: GDP per capita, 65+ share, urbanisation, health
> spend, physicians — 32 countries × 6 indicators, 383 values, zero gaps, every
> value carrying source, URL, year and retrieval date in `external/SOURCES.md`.
> Emission factors: 37.9 kgCO2e (low-intensity bed-day) and 89.5 kgCO2e
> (high-intensity) from the ERM/CSPM *Inpatient Bed Day Module* for the NHS
> Sustainable Development Unit, Oct 2015, pp. 15–16.

**Honesty statement**

> The dataset is synthetic. Every output carries that footer. Waste and carbon
> are an explicitly stated model — the dataset has no procurement, stock, batch,
> expiry or environmental columns — so we publish the assumptions and the
> sensitivity, and never present the figures as measured. Capacity indices are
> constructed, with ICU beds assumed at 5% of total beds (WHO range 3–8%) exposed
> as a user control.

## Before submitting

1. **Publish the video** — `video/medine_demo.mp4` plus the copy in
   `video/VIDEO_PACKAGE.md`. Public, not unlisted.
2. **Publish the app** — `Dockerfile` + `render.yaml` are ready, so Render (or
   Railway / Cloud Run / Hugging Face Spaces) deploys from this private repo
   with no code changes. Streamlit Community Cloud is the shortest click path
   but only deploys from a *public* repository.
3. **Decide repo visibility** — private protects the approach until the deadline;
   public unlocks Streamlit Cloud, and lets judges and voters read the report,
   the slides and every citation.
4. Replace `<REPO_URL>` in the video description once step 3 is settled.

## Local commands

```bash
./.venv/bin/python src/pipeline.py          # rebuild out/ from data/
./.venv/bin/python src/report.py            # regenerate docs/REPORT.md
./.venv/bin/streamlit run src/app.py        # the app
./.venv/bin/python video/gen_narration.py   # re-voice the video
./.venv/bin/python video/record.py          # record the screen take
./.venv/bin/python video/assemble.py        # cut to narration, mux the MP4
```