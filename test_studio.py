import base64
import unittest
from studio import CAL, DAYS, SITES, SLOTS, TRAIN, evaluate, fit_lift, forecast, percentile, seats


class TestStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = evaluate()

    def test_observations_and_temporal_split(self):
        self.assertEqual(self.d["observations"], DAYS*SITES*SLOTS)
        self.assertEqual(self.d["training"], TRAIN*SITES*SLOTS)
        self.assertEqual(self.d["calibration"], (CAL-TRAIN)*SITES*SLOTS)
        self.assertEqual(self.d["holdout"], 96768)
        self.assertEqual(self.d["dates"][0], "2025-10-27")
        self.assertEqual(self.d["dates"][-1], "2025-11-23")

    def test_forecast_no_lookahead(self):
        hist = {(x, 1, 1): (v, 300, e) for x, v, e in
                [(63, 14, 1), (56, 11, 0), (49, 9, 0), (42, 12, 0), (70, 999, 0)]}
        self.assertEqual(forecast(hist, 70, 1, 1, True, 1.4), (14, 15))
        hist[70, 1, 1] = 0, 300, 0
        self.assertEqual(forecast(hist, 70, 1, 1, True, 1.4), (14, 15))

    def test_calibrated_policy_cannot_reduce_roster(self):
        for day in self.d["curves"]:
            for cohort in day:
                for row in cohort:
                    self.assertGreaterEqual(row[5], row[4])
                    self.assertGreaterEqual(row[7], row[2])

    def test_pooled_rollup_reconciles_to_site_rollup(self):
        for t, day in enumerate(self.d["curves"]):
            for g, rows in enumerate(day):
                for p in range(3):
                    m = self.d["daily"][t][g][p]
                    self.assertEqual(m[0], sum(r[0] for r in rows))
                    self.assertEqual(m[7], sum(r[3+p] for r in rows))
                    self.assertEqual(m[4] - m[5], sum(r[6] - r[3+p] for r in rows))

    def test_holdout_totals_reconcile(self):
        for p in range(3):
            for k in range(8):
                self.assertEqual(sum(self.d["totals"][cohort][p][k] for cohort in range(4)), self.d["totals"][4][p][k])

    def test_model_can_win_accuracy_but_lose_coverage(self):
        baseline, calendar, buffered = self.d["totals"][4]
        self.assertLess(calendar[1], baseline[1])
        self.assertGreater(calendar[3], baseline[3])
        self.assertLess(buffered[3], calendar[3])
        self.assertGreater(buffered[5], calendar[5])

    def test_site_extract_reconstructs_default_roster(self):
        for g, encoded in enumerate(self.d["site_evidence"]):
            raw = base64.b64decode(encoded, validate=True)
            per_day = self.d["sites_per_cohort"] * SLOTS * 3
            self.assertEqual(len(raw), (DAYS-CAL) * per_day)
            for j, dates in enumerate(self.d["curves"]):
                rows = [[0] * 4 for _ in range(SLOTS)]
                close = [[0] * 3 for _ in range(3)]
                seconds = self.d["planned_aht"][g] + (35 if self.d["campaign"][j][g] else 0)
                for site in range(self.d["sites_per_cohort"]):
                    for i in range(SLOTS):
                        offset = j * per_day + (site * SLOTS + i) * 3
                        baseline, calendar, required = raw[offset:offset+3]
                        rows[i][3] += required
                        buffered = calendar + self.d["buffers"][g][i//12]
                        for policy, pred in enumerate((baseline, calendar, buffered)):
                            estimate = seats(pred * seconds)
                            rows[i][policy] += estimate
                            close[policy][0] += int(estimate < required)
                            close[policy][1] += max(0, required-estimate)
                            close[policy][2] += max(0, estimate-required)
                self.assertEqual(rows, [row[3:7] for row in dates[g]])
                self.assertEqual(close, [m[3:6] for m in self.d["daily"][j][g]])

    def test_formula_and_nearest_rank(self):
        self.assertEqual(seats(0), 0)
        self.assertEqual(seats(1091), 2)
        self.assertEqual(percentile([9, -1, 3, 6, 1], .8), 6)

    def test_campaign_lift_is_learned(self):
        self.assertEqual(fit_lift({(7, 1, 0): (27, 300, 1), (0, 1, 0): (20, 300, 0)})[1], 1.35)
        self.assertEqual(self.d["uplift"][0], 1)
        self.assertGreater(self.d["uplift"][2], 1.2)


if __name__ == "__main__":
    unittest.main()
