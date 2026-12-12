# Interval Capacity Studio

**Better forecasts can still produce worse shift coverage.** This synthetic contact-center case follows demand through arrival forecasting, headcount planning, and coverage diagnostics. It is a workforce planning project, not a settlement queue or a payment exception dashboard.

[Open the interactive studio](https://rpate2000.github.io/interval-capacity-studio/) · [Read the model](studio.py) · [Review the independent SQL audit](audit.sql)


## Technical skills demonstrated

| Skill | Working evidence |
| --- | --- |
| Forecasting and temporal backtesting | [Calendar and last-week forecasts](studio.py), [tests](test_studio.py) |
| SQL analytics and independent parity | [Audit query](audit.sql) and [parity checks](audit.py) |
| Workforce analytics and dashboard design | [Interval drill-down and CSV export](view.js) |

## Decision and findings

A workforce lead needs a next-day staffing plan at 30-minute resolution. The decision is not simply which model has the least error: a missed peak and an idle seat have different consequences. The out-of-time evaluation covers **96,768** site intervals. All figures below are simulated.

| Policy | Arrival WAPE | Signed volume bias | Site intervals understaffed | Short seat-hours | Excess seat-hours |
|:--|--:|--:|--:|--:|--:|
| Last week | 27.5% | −0.9% | 41.1% | 56,481 | 52,294.5 |
| Calendar forecast | 20.6% | −5.2% | 43.0% | 51,133 | 31,174 |
| Buffered forecast | 28.4%* | +22.2% | 13.8% | 14,357.5 | 95,658.5 |

*The buffered forecast is a conservative staffing input, not a competing point forecast.*

- **Pick the calendar model for the point forecast, not for the whole staffing policy.** It cuts large misses and improves WAPE, but its negative bias spreads smaller shortages across more site intervals than the prior-week rule.
- **The blanket buffer buys coverage at a cost in seat time.** Relative to calendar-only, it cuts modeled shortage by about 36,775 seat-hours and adds about 64,484 excess seat-hours. In this model that is about 1.75 extra seat-hours per shortage seat-hour avoided. Neither quantity is a payroll cost or SLA.
- **Pilot the buffer where service sensitivity is highest.** Review cohort bias, launch timing, and forecast residuals using rolling holdouts. Before using this for actual schedules, add queueing, multi-skill routing, break and shift constraints, and an explicit loss function tied to service levels and cost.

## What to try

1. The studio opens on a synthetic launch day for Digital Desk, using the unbuffered calendar model.
2. Toggle the roster policy with the selected date and cohort held fixed. The curves show required versus rostered seats; the slot ribbon is clickable and supports arrow keys.
3. Inspect short and excess seat-hours under the chart. These are summed by **site**, whereas curves and the ribbon **pool** seats for display and may mask shortages at individual sites.
4. Change occupancy, shrinkage and planned handle time together. The chart, short/excess site seat-hours, and full 28-day comparison recalculate instantly from site-level records. The actual workload reference stays at 83% occupancy and 27% shrinkage; WAPE is unchanged because the levers edit planned capacity, not the arrival forecast.
5. Export the selected day's 48 half-hours, including your current assumptions and reference inputs. Reset returns to the reference planning case.

## Data, split, and model

- **387,072 observations:** 72 fictional sites × 112 days × 48 half-hours; four demand cohorts with site variation, differing intraday profiles, weekends, drift, scheduled launches, correlated shocks, arrival variation, and realized handling-time variation. Data are fictional and not from any employer or client.
- **Days 1–70 (241,920 rows):** Estimate cohort campaign uplift from matched observed launch and non-launch intervals one week apart. No realized launch impact is used as an input on the planning day.
- **Days 71–84 (48,384 rows):** Freeze the nonnegative 80th-percentile point-forecast residual by cohort and six-hour block. This is not a guarantee of 80% coverage or a full prediction interval.
- **Days 85–112 (96,768 rows):** Compare day-minus-seven arrivals; a median of the prior four same weekdays with the learned campaign adjustment; and that median plus the frozen buffer. This is a rolling one-day-ahead evaluation: prior observed days in the test window can become lag inputs, but thresholds are not refitted. Results are descriptive, and intervals share common day shocks.
- **Roster rule:** Round planned offered workload (planned arrivals × assumed average handling seconds) up to whole seats after allowing for 83% occupancy and 27% shrinkage. For comparison, compute required seats from observed arrivals and realized handling time using the same formula. A shortage or surplus of one seat for one interval counts for 0.5 seat-hours. No queue simulation, service-level prediction, transfers, abandonment, or shift feasibility. The browser extract encodes three one-byte inputs per site interval (last-week demand, calendar demand, fixed observed seats), allowing exact whole-seat recalculation per site before pooling. The holdout summaries above are for default assumptions.

## Run from a fresh clone

Python 3.10+; standard library only. Open `index.html` directly or run:

```sh
python studio.py --raw intervals.csv.gz
python audit.py intervals.csv.gz
python -m unittest -v
python -m http.server 8000
```

`intervals.csv.gz` is generated locally, not committed. `evidence.js` is the checked-in compact browser extract. `audit.py` imports the generated raw observations into a constrained SQLite table and runs a standalone point-in-time SQL backtest for the last-week baseline; compare its four cohort totals with the model output. The work demonstrates workforce planning, time-based validation, cohort and KPI design, Python analysis, SQL evidence checks, an interactive analytical interface, and UAT discipline.
