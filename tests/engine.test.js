import assert from "node:assert/strict";
import test from "node:test";

import {
  TEAM_PROFILES,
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
