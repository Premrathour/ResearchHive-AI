import assert from "node:assert/strict";
import test from "node:test";
import { stages } from "../lib/agents.ts";
import { safeUrl } from "../lib/api.ts";

const run = { status: "running", execution: { source_types: ["web", "pdf"] } };
const event = (agent, event_type) => ({ agent, event_type });

test("the architecture page has no simulated activity", () => {
  assert.deepEqual([...new Set(Object.values(stages()))], ["idle"]);
});
test("disabled branches stay skipped while selected tools run in parallel", () => {
  const result = stages(run, [
    event("web", "agent_started"),
    event("pdf", "agent_started"),
  ]);
  assert.equal(result.academic, "skipped");
  assert.equal(result.web, "running");
  assert.equal(result.pdf, "running");
  assert.equal(result.report, "pending");
});
test("replay recognizes a second round without re-running the planner", () => {
  const result = stages(run, [
    event("planner", "agent_completed"),
    event("pdf", "agent_completed"),
    event("supervisor", "additional_research_requested"),
    event("web", "agent_failed"),
  ]);
  assert.equal(result.planner, "completed");
  assert.equal(result.web, "failed");
  assert.equal(result.academic, "skipped");
  assert.equal(result.pdf, "pending");
});
test("cancellation stops active stages without overwriting earlier results", () => {
  const result = stages(run, [
    event("pdf", "agent_completed"),
    event("web", "agent_started"),
    event("supervisor", "research_cancelled"),
  ]);
  assert.equal(result.pdf, "completed");
  assert.equal(result.web, "cancelled");
  assert.equal(result.report, "cancelled");
});
test("unexecuted steps are skipped in a partial report", () => {
  const result = stages(run, [
    event("supervisor", "evidence_retrieved"),
    event("report", "agent_completed"),
    event("supervisor", "research_completed"),
  ]);
  assert.equal(result.aggregate, "completed");
  assert.equal(result.analysis, "skipped");
  assert.equal(result.report, "completed");
});
test("citation links reject active content and inline credentials", () => {
  for (const url of [
    "javascript:alert(1)",
    "file:///tmp/example",
    "data:text/html,unsafe",
    "https://user:secret@example.org/",
  ])
    assert.equal(safeUrl(url), null);
  assert.equal(
    safeUrl("https://example.org/paper"),
    "https://example.org/paper",
  );
});
