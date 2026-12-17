#!/usr/bin/env python3
"""Build a reproducible, phase- and batter-style event model from Cricsheet IPL data."""

from __future__ import annotations

import argparse
import json
import math
import urllib.request
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ZIP = ROOT / "data" / "ipl_json.zip"
MODEL_PATH = ROOT / "src" / "calibrated_model.json"
REPORT_PATH = ROOT / "reports" / "calibration.json"
DATA_URL = "https://cricsheet.org/downloads/ipl_json.zip"
LICENSE = "Open Data Commons Attribution License (ODC-By) 1.0"
PHASES = ("Powerplay", "Middle", "Death")
PROFILES = ("Conservative", "Balanced", "Aggressive")
OUTPUT_PROFILES = (*PROFILES, "League Average")
MIN_BATTER_BALLS = 120
PRIOR_STRENGTH = 50.0


def season_year(value: Any) -> int:
    """Return the first year in Cricsheet's season label (e.g. 2007/08 -> 2007)."""
    return int(str(value).split("/", maxsplit=1)[0])


def phase_for_over(over: int) -> str:
    if 0 <= over <= 5:
        return "Powerplay"
    if 6 <= over <= 14:
        return "Middle"
    if 15 <= over <= 19:
        return "Death"
    raise ValueError(f"over index outside a 20-over innings: {over}")


def _person_id(match: dict[str, Any], name: str) -> str:
    people = match.get("info", {}).get("registry", {}).get("people", {})
    return str(people.get(name, name))


def _delivery_wickets(delivery: dict[str, Any]) -> int:
    return sum(
        wicket.get("kind") != "retired hurt"
        for wicket in delivery.get("wickets", [])
    )


def legal_ball_events(match: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten innings into one event per legal ball.

    Runs and dismissals on wides/no-balls are attached to the next legal ball in
    the same over. If an over ends with an illegal delivery, that tail is attached
    to the over's last legal ball. This preserves six-ball over length while
    retaining the extra-delivery runs and dismissals in the sampled event.
    """
    events: list[dict[str, Any]] = []
    if match.get("info", {}).get("match_type") != "T20":
        return events
    if match.get("info", {}).get("gender") not in (None, "male"):
        return events

    for innings in match.get("innings", []):
        if innings.get("super_over"):
            continue
        for over in innings.get("overs", []):
            over_index = int(over.get("over", -1))
            if not 0 <= over_index < 20:
                continue
            pending_runs = 0
            pending_wickets = 0
            last_event_index: int | None = None

            for delivery in over.get("deliveries", []):
                runs = delivery.get("runs", {})
                extras = delivery.get("extras", {})
                wickets = _delivery_wickets(delivery)
                illegal = "wides" in extras or "noballs" in extras
                if illegal:
                    pending_runs += int(runs.get("total", 0))
                    pending_wickets += wickets
                    continue

                event_runs = pending_runs + int(runs.get("total", 0))
                event_wickets = pending_wickets + wickets
                batter = str(delivery.get("batter", "Unknown"))
                events.append(
                    {
                        "season": season_year(match.get("info", {}).get("season", "0")),
                        "phase": phase_for_over(over_index),
                        "batter": _person_id(match, batter),
                        "runs": event_runs,
                        "wickets": event_wickets,
                        "batter_runs": int(runs.get("batter", 0)),
                    }
                )
                last_event_index = len(events) - 1
                pending_runs = 0
                pending_wickets = 0

            if (pending_runs or pending_wickets) and last_event_index is not None:
                events[last_event_index]["runs"] += pending_runs
                events[last_event_index]["wickets"] += pending_wickets

    return events


def read_matches(zip_path: Path) -> list[dict[str, Any]]:
    matches: list[dict[str, Any]] = []
    with zipfile.ZipFile(zip_path) as archive:
        for name in sorted(n for n in archive.namelist() if n.lower().endswith(".json")):
            try:
                matches.append(json.loads(archive.read(name)))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise ValueError(f"invalid Cricsheet JSON: {name}") from exc
    if not matches:
        raise ValueError("the archive contains no Cricsheet match JSON files")
    return matches


def _linear_quantile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def fit_calibration(
    matches: Iterable[dict[str, Any]], train_through: int = 2022
) -> tuple[dict[str, Any], dict[str, Any]]:
    all_matches = list(matches)
    match_events: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for match in all_matches:
        events = legal_ball_events(match)
        if events:
            match_events.append((match, events))

    train: list[dict[str, Any]] = []
    test: list[dict[str, Any]] = []
    train_match_count = 0
    test_match_count = 0
    for match, events in match_events:
        year = season_year(match.get("info", {}).get("season", "0"))
        if year <= train_through:
            train.extend(events)
            train_match_count += 1
        else:
            test.extend(events)
            test_match_count += 1
    if not train or not test:
        raise ValueError("the chronological split must contain both training and test deliveries")

    batter_stats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for event in train:
        stats = batter_stats[event["batter"]]
        stats[0] += event["batter_runs"]
        stats[1] += 1

    eligible_rates = [runs * 100.0 / balls for runs, balls in batter_stats.values() if balls >= MIN_BATTER_BALLS]
    if len(eligible_rates) < 3:
        raise ValueError("not enough eligible batters to define data-based profiles")
    lower_cut = _linear_quantile(eligible_rates, 1 / 3)
    upper_cut = _linear_quantile(eligible_rates, 2 / 3)
    batter_profiles: dict[str, str] = {}
    for batter, (runs, balls) in batter_stats.items():
        if balls < MIN_BATTER_BALLS:
            batter_profiles[batter] = "Balanced"
            continue
        rate = runs * 100.0 / balls
        if rate < lower_cut:
            batter_profiles[batter] = "Conservative"
        elif rate >= upper_cut:
            batter_profiles[batter] = "Aggressive"
        else:
            batter_profiles[batter] = "Balanced"

    global_counts: dict[str, Counter[tuple[int, int]]] = {phase: Counter() for phase in PHASES}
    style_counts: dict[str, dict[str, Counter[tuple[int, int]]]] = {
        profile: {phase: Counter() for phase in PHASES} for profile in PROFILES
    }
    for event in train:
        phase = event["phase"]
        outcome = (event["runs"], event["wickets"])
        profile = batter_profiles.get(event["batter"], "Balanced")
        global_counts[phase][outcome] += 1
        style_counts[profile][phase][outcome] += 1

    profiles: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for profile in PROFILES:
        profiles[profile] = {}
        for phase in PHASES:
            outcomes = sorted(global_counts[phase])
            baseline_n = sum(global_counts[phase].values())
            group = style_counts[profile][phase]
            group_n = sum(group.values())
            entries = []
            for runs, wickets in outcomes:
                prior = global_counts[phase][(runs, wickets)] / baseline_n
                probability = (group[(runs, wickets)] + PRIOR_STRENGTH * prior) / (group_n + PRIOR_STRENGTH)
                entries.append(
                    {
                        "runs": runs,
                        "wickets": wickets,
                        "label": f"{runs}+W" if wickets else str(runs),
                        "probability": probability,
                    }
                )
            profiles[profile][phase] = entries

    profiles["League Average"] = {}
    for phase in PHASES:
        total = sum(global_counts[phase].values())
        profiles["League Average"][phase] = [
            {
                "runs": runs,
                "wickets": wickets,
                "label": f"{runs}+W" if wickets else str(runs),
                "probability": count / total,
            }
            for (runs, wickets), count in sorted(global_counts[phase].items())
        ]

    model = {
        "model_version": 1,
        "source": {
            "name": "Cricsheet Indian Premier League match data",
            "url": "https://cricsheet.org/downloads/ipl_json.zip",
            "license": LICENSE,
            "license_url": "https://cricsheet.org/licensing/",
            "data_format": "JSON",
            "source_match_count": len(all_matches),
        },
        "training": {
            "season_start": min(event["season"] for event in train),
            "season_end": max(event["season"] for event in train),
            "train_through": train_through,
            "matches": train_match_count,
            "legal_balls": len(train),
            "eligible_batters": len(eligible_rates),
            "minimum_batter_balls": MIN_BATTER_BALLS,
            "profile_cutoffs_strike_rate": {
                "conservative_below": lower_cut,
                "aggressive_at_or_above": upper_cut,
            },
            "prior_strength_deliveries": PRIOR_STRENGTH,
        },
        "phases": list(PHASES),
        "profiles": profiles,
        "method": (
            "Each model event represents one legal ball. Runs and dismissals on a wide or no-ball "
            "are attached to the next legal ball in the same over (or the final legal ball if the "
            "extra occurs at the end of an over). Batter style groups use strike-rate terciles "
            "among players with at least 120 training legal balls. Phase/style frequencies are "
            "smoothed toward the phase-wide distribution with a 50-delivery prior."
        ),
    }

    report = validate_holdout(test, batter_profiles, profiles, test_match_count, train_through)
    return model, report


def validate_holdout(
    events: list[dict[str, Any]],
    batter_profiles: dict[str, str],
    model_profiles: dict[str, dict[str, list[dict[str, Any]]]],
    match_count: int,
    train_through: int,
) -> dict[str, Any]:
    validation_groups = (*PROFILES, "Unclassified", "League Average")
    counts: dict[str, dict[str, Counter[tuple[int, int]]]] = {
        profile: {phase: Counter() for phase in PHASES} for profile in validation_groups
    }
    known_profile_balls = 0
    for event in events:
        profile = batter_profiles.get(event["batter"])
        if profile is None:
            profile = "Unclassified"
        else:
            known_profile_balls += 1
        counts[profile][event["phase"]][(event["runs"], event["wickets"])] += 1
        counts["League Average"][event["phase"]][(event["runs"], event["wickets"])] += 1

    metrics: dict[str, dict[str, dict[str, float | int]]] = {}
    for profile in validation_groups:
        metrics[profile] = {}
        for phase in PHASES:
            observed = counts[profile][phase]
            n = sum(observed.values())
            observed_runs = sum(runs * count for (runs, _), count in observed.items()) / n if n else 0.0
            observed_wickets = sum(wickets * count for (_, wickets), count in observed.items()) / n if n else 0.0
            row: dict[str, float | int | None] = {
                "legal_balls": n,
                "observed_runs_per_legal_ball": round(observed_runs, 6),
                "observed_wickets_per_legal_ball": round(observed_wickets, 6),
            }
            if profile != "Unclassified":
                expected = model_profiles[profile][phase]
                predicted_runs = sum(item["runs"] * item["probability"] for item in expected)
                predicted_wickets = sum(item["wickets"] * item["probability"] for item in expected)
                row.update(
                    {
                        "model_runs_per_legal_ball": round(predicted_runs, 6),
                        "runs_per_ball_absolute_error": round(abs(observed_runs - predicted_runs), 6),
                        "model_wickets_per_legal_ball": round(predicted_wickets, 6),
                        "wicket_rate_absolute_error": round(abs(observed_wickets - predicted_wickets), 6),
                    }
                )
            else:
                row.update(
                    {
                        "model_runs_per_legal_ball": None,
                        "runs_per_ball_absolute_error": None,
                        "model_wickets_per_legal_ball": None,
                        "wicket_rate_absolute_error": None,
                    }
                )
            metrics[profile][phase] = row

    seasons = sorted({event["season"] for event in events})
    return {
        "validation_method": "Chronological holdout by season; the selected model only uses seasons through train_through.",
        "train_through": train_through,
        "holdout_seasons": seasons,
        "holdout_matches": match_count,
        "holdout_legal_balls": len(events),
        "holdout_profile_coverage": {
            "known_training_batters_legal_balls": known_profile_balls,
            "known_training_batters_fraction": round(known_profile_balls / len(events), 6),
            "unseen_training_batters_legal_balls": len(events) - known_profile_balls,
        },
        "metrics_by_batter_style_and_phase": metrics,
        "limitations": [
            "The test set is a historical temporal holdout, not a live prospective evaluation.",
            "Batter style is a broad strike-rate grouping, not a player-specific or situation-aware model.",
            "Independent event sampling ignores batter/bowler matchups, changing score pressure, strike rotation, and team composition.",
            "The event bundling rule preserves legal-ball count but approximates where extra-delivery runs occur.",
        ],
    }


def download_data(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(DATA_URL, headers={"User-Agent": "ipl-simulator-research/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response, path.open("wb") as output:
        output.write(response.read())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP, help="Cricsheet IPL JSON zip path")
    parser.add_argument("--download", action="store_true", help="download the current Cricsheet IPL JSON archive")
    parser.add_argument("--train-through", type=int, default=2025, help="last season label used for model fitting")
    parser.add_argument("--model-output", type=Path, default=MODEL_PATH)
    parser.add_argument("--report-output", type=Path, default=REPORT_PATH)
    args = parser.parse_args()

    if args.download or not args.zip.exists():
        print(f"Downloading Cricsheet IPL JSON to {args.zip}")
        download_data(args.zip)
    if not zipfile.is_zipfile(args.zip):
        raise SystemExit(f"Not a valid ZIP archive: {args.zip}")

    matches = read_matches(args.zip)
    model, report = fit_calibration(matches, args.train_through)
    model["generated_on"] = date.today().isoformat()
    args.model_output.parent.mkdir(parents=True, exist_ok=True)
    args.report_output.parent.mkdir(parents=True, exist_ok=True)
    args.model_output.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    args.report_output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"Generated model from {model['training']['legal_balls']:,} legal balls "
        f"in {model['training']['matches']:,} training matches; "
        f"validated on {report['holdout_legal_balls']:,} legal balls "
        f"in {report['holdout_matches']:,} matches from seasons {report['holdout_seasons']}."
    )


if __name__ == "__main__":
    main()
