import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.calibrate_model import fit_calibration, legal_ball_events, phase_for_over, season_year


def make_match(season: int, runs: list[int], batter: str = "Player") -> dict:
    deliveries = []
    for index, total in enumerate(runs):
        deliveries.append(
            {
                "batter": batter,
                "runs": {"batter": total, "extras": 0, "total": total},
            }
        )
    return {
        "info": {
            "gender": "male",
            "match_type": "T20",
            "season": str(season),
            "registry": {"people": {batter: f"id-{batter}"}},
        },
        "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": deliveries}]}],
    }


def make_profile_match(season: int) -> dict:
    innings = []
    patterns = {
        "Slow": [0, 1, 0, 1],
        "Middle": [0, 1, 2, 1],
        "Fast": [0, 4, 6, 1],
    }
    for batter, pattern in patterns.items():
        overs = []
        for over_index in (0, 6, 15):
            deliveries = []
            for index in range(120):
                runs = pattern[index % len(pattern)]
                deliveries.append({
                    "batter": batter,
                    "runs": {"batter": runs, "extras": 0, "total": runs},
                })
            overs.append({"over": over_index, "deliveries": deliveries})
        innings.append({"team": batter, "overs": overs})
    return {
        "info": {
            "gender": "male",
            "match_type": "T20",
            "season": str(season),
            "registry": {"people": {name: f"id-{name}" for name in patterns}},
        },
        "innings": innings,
    }


class CalibrationTests(unittest.TestCase):
    def test_phase_boundaries_and_season_labels(self):
        self.assertEqual([phase_for_over(x) for x in (0, 5, 6, 14, 15, 19)], [
            "Powerplay", "Powerplay", "Middle", "Middle", "Death", "Death"
        ])
        self.assertEqual(season_year("2007/08"), 2007)

    def test_illegal_delivery_runs_are_bundled_into_a_legal_ball(self):
        match = make_match(2022, [0])
        match["innings"][0]["overs"][0]["deliveries"] = [
            {"batter": "Player", "extras": {"wides": 1}, "runs": {"batter": 0, "extras": 1, "total": 1}},
            {"batter": "Player", "runs": {"batter": 2, "extras": 0, "total": 2}},
        ]
        events = legal_ball_events(match)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["runs"], 3)

    def test_super_overs_and_non_t20_are_excluded(self):
        match = make_match(2022, [1])
        match["innings"].append({"super_over": True, "overs": [{"over": 0, "deliveries": []}]})
        self.assertEqual(len(legal_ball_events(match)), 1)
        match["info"]["match_type"] = "ODI"
        self.assertEqual(legal_ball_events(match), [])

    def test_retired_hurt_is_not_counted_as_a_wicket(self):
        match = make_match(2022, [0])
        match["innings"][0]["overs"][0]["deliveries"][0]["wickets"] = [
            {"kind": "retired hurt", "player_out": "Player"}
        ]
        self.assertEqual(legal_ball_events(match)[0]["wickets"], 0)

    def test_model_is_smoothed_and_temporally_split(self):
        matches = [make_profile_match(2022), make_profile_match(2023)]
        model, report = fit_calibration(matches, train_through=2022)
        self.assertEqual(model["training"]["matches"], 1)
        self.assertEqual(report["holdout_matches"], 1)
        for profile in ("Conservative", "Balanced", "Aggressive"):
            for phase in ("Powerplay", "Middle", "Death"):
                probabilities = [item["probability"] for item in model["profiles"][profile][phase]]
                self.assertAlmostEqual(sum(probabilities), 1.0)
                self.assertTrue(all(value > 0 for value in probabilities))

    def test_zip_reader_rejects_no_match_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty.zip"
            with zipfile.ZipFile(path, "w"):
                pass
            with self.assertRaises(ValueError):
                from scripts.calibrate_model import read_matches

                read_matches(path)


if __name__ == "__main__":
    unittest.main()
