import calibratedModel from "./calibrated_model.json" with { type: "json" };

// The hand-set model is retained as a transparent educational baseline.
 
export const OUTCOMES = [0, 1, 2, 3, 4, 6, "W"];
export const OUTCOME_RUNS = [0, 1, 2, 3, 4, 6, 0];
 
export const TEAM_PROFILES = {
  Aggressive: {
    Powerplay:    [0.28, 0.22, 0.08, 0.03, 0.19, 0.12, 0.08],
    Middle:       [0.30, 0.24, 0.09, 0.02, 0.17, 0.11, 0.07],
    Death:        [0.18, 0.14, 0.06, 0.02, 0.24, 0.24, 0.12],
  },
  Conservative: {
    Powerplay:    [0.38, 0.30, 0.10, 0.03, 0.12, 0.04, 0.03],
    Middle:       [0.40, 0.32, 0.10, 0.02, 0.10, 0.03, 0.03],
    Death:        [0.28, 0.24, 0.09, 0.02, 0.20, 0.12, 0.05],
  },
  Balanced: {
    Powerplay:    [0.33, 0.26, 0.09, 0.03, 0.16, 0.07, 0.06],
    Middle:       [0.35, 0.28, 0.10, 0.02, 0.14, 0.07, 0.04],
    Death:        [0.22, 0.18, 0.07, 0.02, 0.23, 0.18, 0.10],
  },
};

export const CALIBRATED_MODEL = calibratedModel;
export const MODEL_MODES = {
  cricsheet: "Cricsheet historical model",
  hand_set: "Hand-set educational model",
};
const CRICSHEET_PROFILES = Object.freeze(Object.keys(CALIBRATED_MODEL.profiles));
const HAND_SET_PROFILES = Object.freeze(Object.keys(TEAM_PROFILES));

export function getAvailableProfiles(model = "cricsheet") {
  return model === "cricsheet"
    ? CRICSHEET_PROFILES
    : HAND_SET_PROFILES;
}

export function getOutcomeEvents(profile, phase, model = "hand_set") {
  if (model === "cricsheet") {
    const events = CALIBRATED_MODEL.profiles[profile]?.[phase];
    if (!events) throw new Error(`Unknown historical profile or phase: ${profile}/${phase}`);
    return events;
  }
  const probabilities = TEAM_PROFILES[profile]?.[phase];
  if (!probabilities) throw new Error(`Unknown hand-set profile or phase: ${profile}/${phase}`);
  return probabilities.map((probability, index) => ({
    runs: OUTCOME_RUNS[index],
    wickets: OUTCOMES[index] === "W" ? 1 : 0,
    label: String(OUTCOMES[index]),
    probability,
  }));
}
 
export function getPhase(over) {
  if (over <= 6) return "Powerplay";
  if (over <= 15) return "Middle";
  return "Death";
}
 
// Seeded RNG (mulberry32)
export function makeRng(seed) {
  let s = seed >>> 0;
  return () => {
    s += 0x6d2b79f5;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t ^= t + Math.imul(t ^ (t >>> 7), 61 | t);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
 
export function weightedChoice(probs, rng) {
  const r = rng();
  let cum = 0;
  for (let i = 0; i < probs.length; i++) {
    cum += probs[i];
    if (r < cum) return i;
  }
  return probs.length - 1;
}
 
export function simulateInnings(profile, target = null, seed = 42, model = "hand_set") {
  const rng = makeRng(seed);
  let totalRuns = 0, wickets = 0, totalBalls = 0;
  const phaseRuns = { Powerplay: 0, Middle: 0, Death: 0 };
  const phaseWickets = { Powerplay: 0, Middle: 0, Death: 0 };
  const phaseBalls = { Powerplay: 0, Middle: 0, Death: 0 };
  const overByOver = [];
  const ballLog = [];
 
  for (let over = 1; over <= 20; over++) {
    const phase = getPhase(over);
    const events = getOutcomeEvents(profile, phase, model);
    const probs = events.map((event) => event.probability);
    let runsThisOver = 0;
 
    for (let ball = 1; ball <= 6; ball++) {
      const idx = weightedChoice(probs, rng);
      const event = events[idx];
      const outcome = event.label;
      const runs = event.runs;
 
      totalRuns += runs;
      totalBalls++;
      runsThisOver += runs;
      phaseRuns[phase] += runs;
      phaseBalls[phase]++;
 
      if (event.wickets > 0) {
        wickets = Math.min(10, wickets + event.wickets);
        phaseWickets[phase] += event.wickets;
      }
 
      const ballsSoFar = (over - 1) * 6 + ball;
      const runRate = (totalRuns / ballsSoFar) * 6;
 
      ballLog.push({
        over, ball, phase,
        outcome: String(outcome), runs,
        totalRuns, wickets,
        runRate: Math.round(runRate * 100) / 100,
      });
 
      if (wickets >= 10) {
        overByOver.push(runsThisOver);
        const oversStr = ball < 6 ? `${over - 1}.${ball}` : `${over}.0`;
        return { profile, totalRuns, wickets, balls: totalBalls, oversStr, runRate: Math.round(runRate * 100) / 100, phaseRuns, phaseWickets, phaseBalls, ballLog, overByOver, allOut: true };
      }
      if (target !== null && totalRuns >= target) {
        overByOver.push(runsThisOver);
        const oversStr = ball < 6 ? `${over - 1}.${ball}` : `${over}.0`;
        return { profile, totalRuns, wickets, balls: totalBalls, oversStr, runRate: Math.round(runRate * 100) / 100, phaseRuns, phaseWickets, phaseBalls, ballLog, overByOver, allOut: false };
      }
    }
    overByOver.push(runsThisOver);
  }
 
  const runRate = Math.round((totalRuns / 120) * 600) / 100;
  return { profile, totalRuns, wickets, balls: 120, oversStr: "20.0", runRate, phaseRuns, phaseWickets, phaseBalls, ballLog, overByOver, allOut: false };
}
 
export function theoreticalStats(profile, model = "hand_set") {
  const weight = { Powerplay: 36, Middle: 54, Death: 30 };
  const total = 120;
  let overallRpb = 0, overallWp = 0, overallWicketProb = 0;
  const results = {};
  for (const phase of ["Powerplay", "Middle", "Death"]) {
    const events = getOutcomeEvents(profile, phase, model);
    const expRuns = events.reduce((sum, event) => sum + event.runs * event.probability, 0);
    const wicketP = events.reduce((sum, event) => sum + (event.wickets > 0 ? event.probability : 0), 0);
    const expWickets = events.reduce((sum, event) => sum + event.wickets * event.probability, 0);
    const expRunsOnWicket = events.reduce((sum, event) => sum + (event.wickets > 0 ? event.runs * event.probability : 0), 0);
    results[phase] = { expRunsPerBall: expRuns, wicketProb: wicketP, expWicketsPerBall: expWickets, expRunsOnWicket, expRunRate: expRuns * 6 };
    overallRpb += expRuns * (weight[phase] / total);
    overallWp += expWickets * (weight[phase] / total);
    overallWicketProb += wicketP * (weight[phase] / total);
  }
  results.Overall = { expRunsPerBall: overallRpb, wicketProb: overallWicketProb, expWicketsPerBall: overallWp, expTotalScore: overallRpb * 120, expWickets: overallWp * 120 };
  return results;
}
 
export function winProbabilityVsTarget(targets, chasingProfile, nSims, baseSeed, model = "hand_set") {
  const result = {};
  for (const target of targets) {
    let wins = 0;
    for (let i = 0; i < nSims; i++) {
      const inn = simulateInnings(chasingProfile, target, baseSeed + i, model);
      if (inn.totalRuns >= target) wins++;
    }
    result[target] = wins / nSims;
  }
  return result;
}
 
