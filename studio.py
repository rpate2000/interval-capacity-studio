"""Deterministic synthetic contact-centre demand, backtest and staffing plan."""
import argparse
import base64
import csv
import gzip
import json
import math
import random
import statistics
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

START = date(2025, 8, 4)
TRAIN, CAL, DAYS, SITES, SLOTS = 70, 84, 112, 72, 48
COHORTS = ("Account Care", "Card Support", "Digital Desk", "Service Desk")
AHT = (360, 420, 475, 300)
SEED = 2127
OCCUPANCY, SHRINKAGE = 0.83, 0.27
POLICIES = ("Last week", "Calendar forecast", "Buffered forecast")


def campaign(day, group):
    """A launch scheduled and available at planning time; not a future outcome."""
    return day % 23 in (9, 10) and group in (1, 2)


def distribution(seed=SEED):
    rng = random.Random(seed)
    sites = [rng.uniform(.70, 1.25) for _ in range(SITES)]
    # Shared unplanned spikes add correlated error across the footprint.
    shocks = [rng.gauss(1, .08) + (.20 if rng.random() < .075 else 0)
              for _ in range(DAYS)]
    for d in range(DAYS):
        for site, scale in enumerate(sites):
            group = site % len(COHORTS)
            weekend = .66 if d % 7 >= 5 else 1
            event = campaign(d, group)
            for interval in range(SLOTS):
                hr = interval / 2
                shift = (-.7, .3, 1.8, -.25)[group]
                morning = math.exp(-((hr - 10.5 - shift) / 3.2) ** 2)
                afternoon = .77 * math.exp(-((hr - 15 - shift) / 3.7) ** 2)
                weight = 1 + .014 * d / 7
                level = (4 + (28 + group * 4) * (morning + afternoon)) * scale
                boost = 1.44 if event else 1
                expected = level * weight * weekend * boost * shocks[d]
                arrived = max(0, round(rng.gauss(expected, max(1, expected ** .53))))
                seconds = max(80, round(rng.gauss(AHT[group] + (35 if event else 0), 35)))
                yield d, site, interval, int(event), arrived, seconds


def percentile(xs, quantile):
    """Nearest-rank quantile."""
    ordered = sorted(xs)
    return ordered[max(0, math.ceil(quantile * len(ordered)) - 1)]


def seats(work_seconds):
    """Rostered seats required by a workload rule, not a queue SLA model."""
    return math.ceil(work_seconds / (1800 * OCCUPANCY * (1 - SHRINKAGE)))


def fit_lift(history):
    """Estimate forecast-visible campaign multipliers using only the first 70 days."""
    pairs = defaultdict(lambda: [0, 0])
    for (d, site, interval), (n, _, event) in history.items():
        if event and d >= 7:
            lag, _, previous_event = history[d - 7, site, interval]
            if not previous_event:
                group = site % len(COHORTS)
                pairs[group][0] += n
                pairs[group][1] += lag
    return [round(pairs[g][0] / pairs[g][1], 3) if pairs[g][1] else 1.0 for g in range(4)]


def forecast(history, day, site, interval, event, uplift):
    # Unadjusted observed volume from exactly seven days earlier.
    baseline = history[day - 7, site, interval][0]
    # Use four completed same weekdays, adjust known campaign uplift before
    # taking the median, then reapply current known uplift.
    samples = []
    for week in range(1, 5):
        n, _, old_event = history[day - week * 7, site, interval]
        samples.append(n / (uplift if old_event else 1))
    return baseline, max(0, round(statistics.median(samples) * (uplift if event else 1)))


def evaluate(raw_path=None):
    history, residuals = {}, defaultdict(list)
    daily, total = defaultdict(lambda: [[0] * 8 for _ in POLICIES]), defaultdict(lambda: [[0] * 8 for _ in POLICIES])
    curve = defaultdict(lambda: [0] * 8)
    site_evidence = [bytearray() for _ in COHORTS]
    buffers, uplift = None, None
    raw = gzip.open(raw_path, "wt", newline="") if raw_path else None
    writer = csv.writer(raw) if raw else None
    if writer:
        writer.writerow(("date", "site", "cohort", "interval", "campaign_planned", "arrivals", "actual_aht_seconds"))
    rows = 0
    try:
        for d, site, i, event, actual, actual_aht in distribution():
            group = site % len(COHORTS)
            slot = (group, i // 12)
            if writer:
                writer.writerow((START + timedelta(days=d), site + 1, COHORTS[group], i, event, actual, actual_aht))
            rows += 1
            if d >= TRAIN:
                if uplift is None:
                    uplift = fit_lift(history)
                b, f = forecast(history, d, site, i, event, uplift[group])
                if d < CAL:
                    residuals[slot].append(actual - f)
                else:
                    if buffers is None:
                        buffers = {k: max(0, percentile(v, .80)) for k, v in residuals.items()}
                    buffered = f + buffers[slot]
                    demand_seats = seats(actual * actual_aht)
                    site_evidence[group].extend((b, f, demand_seats))
                    staffing = [seats(pred * (AHT[group] + (35 if event else 0))) for pred in (b, f, buffered)]
                    cc = curve[d, group, i]
                    increments = (actual, b, f, staffing[0], staffing[1], staffing[2], demand_seats, buffered)
                    for j, v in enumerate(increments):
                        cc[j] += v
                    for j, (pred, roster) in enumerate(zip((b, f, buffered), staffing)):
                        inc = (actual, abs(pred - actual), pred - actual, int(roster < demand_seats),
                               max(0, demand_seats - roster), max(0, roster - demand_seats), 1, roster)
                        for table in (total[group][j], total[4][j], daily[d, group][j]):
                            for n, v in enumerate(inc):
                                table[n] += v
            history[d, site, i] = (actual, actual_aht, event)
    finally:
        if raw:
            raw.close()
    return {"observations": rows, "training": TRAIN * SITES * SLOTS, "calibration": (CAL - TRAIN) * SITES * SLOTS,
            "holdout": (DAYS - CAL) * SITES * SLOTS,
            "dates": [str(START + timedelta(days=d)) for d in range(CAL, DAYS)],
            "cohorts": COHORTS, "policies": POLICIES, "totals": [total[g] for g in range(5)],
            "curves": [[[curve[d, g, i] for i in range(SLOTS)] for g in range(4)] for d in range(CAL, DAYS)],
            "daily": [[daily[d, g] for g in range(4)] for d in range(CAL, DAYS)],
            "campaign": [[campaign(d, g) for g in range(4)] for d in range(CAL, DAYS)],
            "uplift": uplift, "planned_aht": AHT, "sites_per_cohort": SITES // len(COHORTS),
            "site_evidence": [base64.b64encode(x).decode("ascii") for x in site_evidence], "buffers": [[buffers[g, block] for block in range(4)] for g in range(4)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", metavar="PATH", help="also generate the full observation CSV.gz")
    parser.add_argument("--output", default="evidence.js", help="browser artifact")
    args = parser.parse_args()
    data = evaluate(args.raw)
    Path(args.output).write_text("const STUDIO = " + json.dumps(data, separators=(",", ":")) + ";\n")
    for label, m in zip(data["policies"], data["totals"][4]):
        n, ae, bias, bad, short, excess, intervals, roster = m
        print(f"{label:18} WAPE={ae/n:6.1%} bias={bias/n:+6.1%} short intervals={bad/intervals:6.1%} "
              f"short seat-hours={short/2:8,.0f} excess seat-hours={excess/2:8,.0f}")
    print(f"Rows: {data['observations']:,}; holdout: {data['holdout']:,}")


if __name__ == "__main__":
    main()
