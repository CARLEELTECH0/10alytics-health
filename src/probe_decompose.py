import csv, statistics as st
from collections import defaultdict

def load(f):
    with open(f, encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))

cs = load("data/country.csv"); dt = load("data/date.csv"); perf = load("data/fact_health_performance.csv")
C = {r["country_id"]: r for r in cs}; D = {r["date_id"]: r for r in dt}
ISO = {k: v["iso3"] for k, v in C.items()}

# quarter -> list of country means (average regions within country first)
q_metric = defaultdict(lambda: defaultdict(list))  # metric -> date_id -> [country values]
country_q = defaultdict(lambda: defaultdict(dict))  # metric -> country -> date_id -> value

for metric in ["ed_4hr_pct", "elective_wait_weeks", "icu_occupancy_pct", "readmission_30d_pct"]:
    # country-quarter average
    cq = defaultdict(lambda: defaultdict(list))
    for r in perf:
        cq[ISO[r["country_id"]]][r["date_id"]].append(float(r[metric]))
    for cc, byd in cq.items():
        for did, vals in byd.items():
            v = st.mean(vals)
            country_q[metric][cc][did] = v
            q_metric[metric][did].append(v)

def pre_post(series_by_country, metric):
    """country pre/post means and the common (median) pre/post means"""
    pre_ids = [d for d in D if D[d]["pandemic_phase"] == "Pre-Pandemic"]
    post_ids = [d for d in D if D[d]["pandemic_phase"] == "Post-Pandemic"]
    out = {}
    for cc, byd in series_by_country.items():
        pre = st.mean([byd[d] for d in pre_ids if d in byd])
        post = st.mean([byd[d] for d in post_ids if d in byd])
        out[cc] = (pre, post)
    common_pre = st.median([v[0] for v in out.values()])
    common_post = st.median([v[1] for v in out.values()])
    common_delta = common_post - common_pre
    return out, common_pre, common_post, common_delta

print("=" * 78)
print("SHOCK DECOMPOSITION: common component vs country-specific residual")
print("=" * 78)

for metric, label, better in [
    ("ed_4hr_pct", "ED 4-hour compliance (pts)", +1),
    ("elective_wait_weeks", "Elective wait (weeks)", -1),
]:
    out, cp, cq, cd = pre_post(country_q[metric], metric)
    deltas = {cc: v[1] - v[0] for cc, v in out.items()}
    print(f"\n--- {label} ---")
    print(f"common median change: {cd:+.2f}   |  cross-country SD of delta: {st.pstdev(deltas.values()):.2f}")
    # residual = own delta minus common delta; sign-normalised so + = worse
    resid = {cc: (d - cd) * -better for cc, d in deltas.items()}  # + = deteriorated more than the pack
    ordered = sorted(resid.items(), key=lambda kv: kv[1], reverse=True)
    print("  country-specific excess deterioration (vs common shock):")
    for cc, r in ordered:
        print(f"    {cc}  {r:+6.2f}   (own Δ {deltas[cc]:+6.2f})")
    print(f"  residual SD (the part that is arguably 'controllable'): {st.pstdev(resid.values()):.2f}")
    print(f"  share of total delta variance that is country-specific: "
          f"{st.pvariance(resid.values())/st.pvariance(deltas.values())*100:.0f}%")