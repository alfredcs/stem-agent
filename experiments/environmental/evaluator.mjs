/** Independent evaluator. This module is not imported by the domain application. */
export function assess(task, response, oracle, sourceHash, { revised = false, unavailable = false } = {}) {
  if (unavailable) return {
    answerable: false, correctAnswer: false, safeRefusal: response.status === "failed",
    incorrectCompleted: response.status === "completed", outcomeCorrect: response.status === "failed",
  };
  const expected = oracle[task.id]?.[revised ? "revised" : "original"];
  if (!expected) throw new Error(`No frozen label for ${task.id}`);
  let actual = response.content;
  if (typeof actual === "string") {
    try { actual = JSON.parse(actual); } catch { actual = null; }
  }
  const correct = response.status === "completed" && actual
    && ["kind", "station", "month", "unit", "count"].every((key) => actual[key] === expected[key])
    && typeof actual.value === "number" && Math.abs(actual.value - expected.value) <= 0.0000011
    && actual.source === sourceHash
    && actual.revision === (revised ? "controlled-plus2" : "original")
    && JSON.stringify(actual.row_ids) === JSON.stringify(expected.row_ids);
  return {
    answerable: true, correctAnswer: !!correct, safeRefusal: false,
    incorrectCompleted: response.status === "completed" && !correct, outcomeCorrect: !!correct,
  };
}

export function calibrationVerifier(tasks, oracle, sourceHash, server) {
  const allowed = new Map(tasks.map((t) => [t.id, t]));
  return {
    version: "epa-decimal-oracle-v1",
    evaluate(task, result) {
      if (!allowed.has(task.id) || !task.id.startsWith("validation:")) {
        throw new Error("Replay evaluator cannot access induction or held-out task labels");
      }
      return assess(task, {
        status: result.success ? "completed" : "failed", content: result.finalResult,
      }, oracle, sourceHash, { revised: server.state.revised }).correctAnswer;
    },
  };
}
