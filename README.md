# IPL Match Simulator

A browser based T20 innings simulator built with React and Vite. It lets you choose a scoring profile, follow a seeded ball by ball innings, and compare theoretical score summaries with Monte Carlo outcomes.

## What it models

Each ball draws from a seven outcome distribution: dot ball, 1, 2, 3, 4, 6, or wicket. The selected profile (Aggressive, Balanced, or Conservative) and innings phase (Powerplay, Middle, or Death) determine the probabilities. The chase stops at the target, ten wickets, or 20 overs. A seeded PRNG makes a run repeatable when the same profile and seed are used.

The probability tables are hand set project assumptions. They are not estimated from historical IPL ball by ball data. The Monte Carlo charts show outcomes under those assumptions; they are not match predictions or betting advice.

## Features

- Configure batting profiles and a reproducible random seed.
- Step through ball by ball score updates and scorecards.
- Inspect phase summaries and over by over scoring.
- Estimate chase rates across target values by running repeated simulations.
- Review the simulation engine independently from the React interface.

## Stack

React, Vite, and plain JavaScript. The simulation core is in `src/engine.js`; the interface is in `src/App.jsx`.

## Run locally

Requires Node.js compatible with the locked Vite version and npm.

```bash
git clone https://github.com/gargdev07/ipl-simulator.git
cd ipl-simulator
npm ci
npm run dev
```

Open the local URL printed by Vite.

## Checks

```bash
npm test
npm run lint
npm run build
```

The Node built in test runner checks phase boundaries, probability distributions, seeded determinism, innings limits, score totals, and Monte Carlo output ranges.

## Limitations

The model does not use player statistics, batting order, strike rotation, extras, bowling matchups, or historical calibration. It treats ball outcomes as draws from fixed profile and phase distributions. Add a documented dataset and calibration method before interpreting these values as representative of real IPL matches.

## Repository layout

```text
src/
  App.jsx       React interface
  engine.js     deterministic simulation and summary functions
tests/
  engine.test.js
```

## Project status

This is an educational simulation project. Results are exploratory and depend on the selected assumptions.
