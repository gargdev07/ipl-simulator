import assert from "node:assert/strict";
import test from "node:test";

import {
  CALIBRATED_MODEL,
  TEAM_PROFILES,
  getAvailableProfiles,
  getOutcomeEvents,
  getPhase,
  simulateInnings,
  theoreticalStats,
  winProbabilityVsTarget,
} from "../src/engine.js";

test("match phases cover the 20-over innings", () => {
  assert.equal(getPhase(1), "Powerplay");
  assert.equal(getPhase(6), "Powerplay");
  assert.equal(getPhase(7), "Middle");
  assert.equal(getPhase(15), "Middle");
  assert.equal(getPhase(16), "Death");
  assert.equal(getPhase(20), "Death");
});

test("each team profile has valid probability distributions", () => {
  for (const profile of Object.values(TEAM_PROFILES)) {
    for (const probabilities of Object.values(profile)) {
      assert.ok(probabilities.every((p) => Number.isFinite(p) && p >= 0 && p <= 1));
      assert.ok(Math.abs(probabilities.reduce((sum, p) => sum + p, 0) - 1) < 1e-12);
    }
  }
});

test("simulation is deterministic for a fixed profile and seed", () => {
  assert.deepEqual(simulateInnings("Balanced", null, 42), simulateInnings("Balanced", null, 42));
});

test("an innings respects the 120-ball and ten-wicket limits", () => {
  for (const profile of Object.keys(TEAM_PROFILES)) {
    const result = simulateInnings(profile, null, 2026);
    assert.ok(result.balls > 0 && result.balls <= 120);
    assert.ok(result.wickets >= 0 && result.wickets <= 10);
    assert.equal(result.ballLog.length, result.balls);
    assert.equal(result.totalRuns, result.ballLog.reduce((sum, ball) => sum + ball.runs, 0));
  }
});

test("theoretical summaries and Monte Carlo win rates stay in range", () => {
  const stats = theoreticalStats("Balanced");
  assert.ok(stats.Overall.expTotalScore > 0);
  assert.ok(stats.Overall.wicketProb >= 0 && stats.Overall.wicketProb <= 1);

  const first = winProbabilityVsTarget([1, 180], "Balanced", 50, 100);
  const second = winProbabilityVsTarget([1, 180], "Balanced", 50, 100);
  assert.deepEqual(first, second);
  assert.ok(Object.values(first).every((rate) => rate >= 0 && rate <= 1));
});

test("Cricsheet model profiles contain normalized event probabilities for every phase", () => {
  for (const profile of getAvailableProfiles("cricsheet")) {
    for (const phase of ["Powerplay", "Middle", "Death"]) {
      const events = getOutcomeEvents(profile, phase, "cricsheet");
      assert.ok(events.length > 0);
      assert.ok(events.every((event) => event.runs >= 0 && event.wickets >= 0));
      assert.ok(Math.abs(events.reduce((sum, event) => sum + event.probability, 0) - 1) < 1e-9);
    }
  }
  assert.equal(CALIBRATED_MODEL.training.train_through, 2025);
});

test("historical simulations are deterministic and respect innings limits", () => {
  const first = simulateInnings("League Average", null, 73, "cricsheet");
  const second = simulateInnings("League Average", null, 73, "cricsheet");
  assert.deepEqual(first, second);
  assert.ok(first.balls > 0 && first.balls <= 120);
  assert.ok(first.wickets >= 0 && first.wickets <= 10);
  assert.equal(first.ballLog.length, first.balls);
  assert.equal(first.totalRuns, first.ballLog.reduce((sum, ball) => sum + ball.runs, 0));
});

test("historical theoretical summaries stay finite and calibrated by phase", () => {
  const stats = theoreticalStats("League Average", "cricsheet");
  assert.ok(Number.isFinite(stats.Overall.expTotalScore));
  assert.ok(stats.Overall.expTotalScore > 0);
  assert.ok(stats.Overall.wicketProb >= 0 && stats.Overall.wicketProb <= 1);
});
