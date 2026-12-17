# IPL Match Simulator

An interactive T20 innings simulator with a historical probability model, a hand-set teaching baseline, seeded simulations, phase analysis, and Monte Carlo score and chase experiments.

**Live demo:** [ipl-simulator-virid.vercel.app](https://ipl-simulator-virid.vercel.app)

The default branch includes the historical calibration and retains the original hand-set model as a selectable teaching baseline. The hosted simulator is deployed on Vercel.

## What it does

- Simulates seeded 20-over innings and target chases.
- Compares a league-average baseline with lower, middle, and upper batter strike-rate groups.
- Shows expected scoring and wicket rates by powerplay, middle overs, and death overs.
- Runs Monte Carlo score, profile, and chase scenarios.
- Retains the original hand-set probability model as a separate educational baseline.

## Historical model

The historical model is derived from the [Cricsheet IPL JSON archive](https://cricsheet.org/downloads/ipl_json.zip). The archive contained 1,243 matches when calibrated. The model uses 1,169 matches and 267,801 legal balls through the 2025 season; 74 matches and 16,664 legal balls from 2026 were held out for temporal validation.

For each legal ball, a joint event records team runs and wickets. A wide or no-ball and its runs or dismissal are bundled with the next legal ball in the same over; if an over ends with an extra delivery, it is attached to the last legal ball. Powerplay, middle-over, and death-over distributions are fit separately. Batter styles are strike-rate terciles among players with at least 120 training legal balls. A 50-delivery empirical prior smooths each style and phase distribution toward that phase’s league-wide rate.

### 2026 temporal holdout

The training model underpredicted the 2026 league-average run rate. This is visible in the results, so the app describes the historical model as a scenario generator rather than a match predictor.

| Phase | Holdout legal balls | Model runs per ball | Observed runs per ball | Absolute error |
|---|---:|---:|---:|---:|
| Powerplay | 5,278 | 1.327 | 1.684 | 0.357 |
| Middle | 7,755 | 1.311 | 1.552 | 0.241 |
| Death | 3,631 | 1.669 | 1.798 | 0.129 |

The 2026 scoring shift means this model should not be used to make forecasts. Updating it with 2026 data would require a new later-season holdout before making claims about performance.

![Model and observed runs per legal ball by phase](docs/holdout-comparison.svg)

The chart is generated from `reports/calibration.json` with `python scripts/plot_holdout.py`.

## Application preview

![Hosted simulator after a seeded match](docs/simulator-match.png)

Captured from the hosted simulator with the historical model and seed 42. Results are simulated scenarios.

## Reproduce the model

Requires Python 3.10+ and Node.js 24+ with npm.

```bash
git clone https://github.com/gargdev07/ipl-simulator.git
cd ipl-simulator
npm ci
python scripts/calibrate_model.py --download
```

The calibration script downloads the current Cricsheet ZIP into an ignored local data path, writes the event probabilities to `src/calibrated_model.json`, and writes a chronological holdout report to `reports/calibration.json`. To choose another training cutoff, pass `--train-through YEAR`; both training and holdout seasons are recorded in the outputs.

To launch the app:

```bash
npm run dev
```

## Checks

```bash
npm test
npm run lint
npm run build
python -m unittest discover -s tests -p 'test_calibration.py' -v
```

GitHub Actions runs the JavaScript tests, lint, production build, and Python calibration-pipeline tests.

## Data attribution and license

Cricsheet’s JSON match data is available under the [Open Data Commons Attribution License (ODC-By) 1.0](https://cricsheet.org/licensing/). The generated model is a derived data product; the attribution and license notice are included in `data/` and model metadata. Raw match files are not committed. This repository does not currently declare a license for the original application code.

## Limits

The model samples events independently. It does not model batter/bowler matchups, strike rotation, batting order, changing score pressure, team composition, or player-specific match context. Extra-delivery outcomes are bundled to preserve legal-ball counts, which approximates their placement within an over. These limits and the 2026 holdout error make the output unsuitable as a real-match prediction.

## Stack and checks

React, Vite, plain JavaScript, Python standard library, and Node’s built-in test runner. The simulation engine is separated from the interface in `src/engine.js`; `scripts/calibrate_model.py` builds the model and validation report without third-party Python packages.
