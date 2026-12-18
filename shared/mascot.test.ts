import assert from "node:assert/strict";
import { test } from "node:test";
import { nextState, type MascotEvent, type MascotState } from "./mascot.ts";

const run = (events: MascotEvent[], from: MascotState = "idle") =>
  events.reduce(nextState, from);

test("a question goes listening, thinking, answering, then idle", () => {
  let state: MascotState = nextState("unsure", { type: "app_opened" });
  assert.equal(state, "idle");
  state = nextState(state, { type: "input_started" });
  assert.equal(state, "listening");
  state = nextState(state, { type: "question_sent" });
  assert.equal(state, "thinking");
  state = nextState(state, { type: "final", state: "answering" });
  assert.equal(state, "answering");
  state = nextState(state, { type: "answer_timeout" });
  assert.equal(state, "idle");
});

test("the first token ends thinking", () => {
  assert.equal(run([{ type: "question_sent" }, { type: "first_token" }]), "answering");
});

test("a follow-up, a referral or an error makes Faris unsure", () => {
  assert.equal(run([{ type: "final", state: "unsure" }], "thinking"), "unsure");
  assert.equal(run([{ type: "failed" }], "thinking"), "unsure");
});

test("typing does not interrupt thinking", () => {
  assert.equal(nextState("thinking", { type: "input_started" }), "thinking");
});

test("clearing the box or ending push-to-talk stops listening", () => {
  assert.equal(nextState("listening", { type: "input_cleared" }), "idle");
  assert.equal(nextState("listening", { type: "talk_ended" }), "idle");
  assert.equal(nextState("answering", { type: "input_cleared" }), "answering");
});

test("the idle timer only ends an answer", () => {
  assert.equal(nextState("listening", { type: "answer_timeout" }), "listening");
  assert.equal(nextState("unsure", { type: "answer_timeout" }), "unsure");
});
