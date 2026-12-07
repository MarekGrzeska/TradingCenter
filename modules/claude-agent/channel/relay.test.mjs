import assert from "node:assert/strict";
import { test } from "node:test";

import { backoffSeconds, messagesOf, notificationFor, parseHeaders, splitCommand } from "./relay.mjs";

const message = (over = {}) => ({ message_id: 7, session_id: 12, session_title: null, text: "pozycje?", context: [], ...over });

test("a message reaches the session tagged with its conversation, its text as the body", () => {
  assert.deepEqual(notificationFor(message()), {
    method: "notifications/claude/channel",
    params: { content: "pozycje?", meta: { session_id: "12", message_id: "7" } },
  });
});

test("a title still derived from the message is not said twice; one the operator gave is", () => {
  assert.equal(notificationFor(message({ session_title: "pozycje?" })).params.content, "pozycje?");
  assert.equal(notificationFor(message({ session_title: "Demo" })).params.content, "Conversation: Demo\n\npozycje?");
});

test("a conversation switched from the API brings what was said before it", () => {
  const { content } = notificationFor(
    message({ session_title: "US100", context: [{ role: "operator", text: "co z US100?" }, { role: "agent", text: "rośnie" }] }),
  ).params;
  assert.equal(
    content,
    [
      "Conversation: US100",
      "Earlier in this conversation, before it was switched to you:",
      "[operator] co z US100?",
      "[agent (another model)] rośnie",
      "",
      "The operator now writes:",
      "",
      "pozycje?",
    ].join("\n"),
  );
});

test("the tool's answer is read structured or as its JSON text, and a refusal is an error", () => {
  assert.deepEqual(messagesOf({ structuredContent: { messages: [message()] } }), [message()]);
  assert.deepEqual(messagesOf({ content: [{ type: "text", text: JSON.stringify({ messages: [] }) }] }), []);
  assert.throws(() => messagesOf({ isError: true, content: [{ type: "text", text: "not authenticated" }] }), /not authenticated/);
});

test("the helper's headers are taken only from a JSON object", () => {
  assert.deepEqual(parseHeaders('{"Authorization": "Bearer t", "n": 1}'), { Authorization: "Bearer t" });
  assert.throws(() => parseHeaders("mcp_token: run login"), /not JSON/);
  assert.throws(() => splitCommand(""), /not set/);
  assert.deepEqual(splitCommand("python helper.py headers --api workbench"), { file: "python", args: ["helper.py", "headers", "--api", "workbench"] });
});

test("reconnecting backs off to at most a minute", () => {
  assert.deepEqual([1, 2, 3, 10].map(backoffSeconds), [2, 4, 8, 60]);
});
