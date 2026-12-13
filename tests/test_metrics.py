import unittest
from pathlib import Path

from metrics import DataValidationError, load_delivery_data, period_kpis, sprint_metrics, snapshot_metrics


SAMPLE = Path(__file__).parents[1] / "agile_delivery_data.csv"


class MetricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.warnings = load_delivery_data(SAMPLE.read_bytes())

    def test_sample_has_expected_shape_and_unique_composite_key(self):
        self.assertEqual(len(self.data), 423)
        self.assertEqual(self.data[["issue_id", "sprint"]].duplicated().sum(), 0)

    def test_predictability_benchmarks(self):
        values = sprint_metrics(self.data)
        expected = {
            ("Phoenix", "Sprint 01"): 78.7, ("Phoenix", "Sprint 06"): 93.3,
            ("Titan", "Sprint 01"): 91.7, ("Titan", "Sprint 06"): 57.9,
            ("Nova", "Sprint 01"): 88.6, ("Nova", "Sprint 06"): 75.9,
        }
        for key, benchmark in expected.items():
            actual = values.loc[(values.team == key[0]) & (values.sprint == key[1]), "predictability"].iloc[0]
            self.assertAlmostEqual(actual, benchmark, places=1)

    def test_snapshot_wip_is_distinct_issue_count(self):
        kpis = period_kpis(self.data)
        _, aging = snapshot_metrics(self.data)
        self.assertEqual(kpis["wip"], aging.issue_id.nunique())

    def test_invalid_flag_is_rejected(self):
        broken = SAMPLE.read_text(encoding="utf-8").replace(",Yes,Yes,No,0,No,", ",Maybe,Yes,No,0,No,", 1)
        with self.assertRaises(DataValidationError):
            load_delivery_data(broken.encode())


if __name__ == "__main__":
    unittest.main()
