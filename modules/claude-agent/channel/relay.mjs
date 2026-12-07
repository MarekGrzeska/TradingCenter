// What the channel decides, apart from the wiring in server.mjs: how a message from the workbench reads in the session,
// and how the token helper's command line and answer are read. Pure, so `node --test` holds it without a network.

/** The helper's command line, split on spaces: the rendered settings never quote, and no shell ever reads it. */
export function splitCommand(line) {
  const parts = (line ?? "").trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) throw new Error("TC_CHAT_HEADERS_COMMAND is not set");
  return { file: parts[0], args: parts.slice(1) };
}

/** The helper prints one JSON object of headers; anything else is a refusal to name, never a header to send. */
export function parseHeaders(stdout) {
  let parsed;
  try {
    parsed = JSON.parse(stdout);
  } catch {
    throw new Error("the token helper printed something that is not JSON");
  }
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new Error("the token helper printed no headers");
  }
  return Object.fromEntries(Object.entries(parsed).filter(([, value]) => typeof value === "string"));
}

/** The tool's answer: structured when the server sends it so, else the same JSON as text. */
export function messagesOf(result) {
  if (result?.isError) {
    const text = result.content?.find((part) => part.type === "text")?.text ?? "the workbench refused";
    throw new Error(text);
  }
  const structured = result?.structuredContent;
  if (structured && Array.isArray(structured.messages)) return structured.messages;
  const text = result?.content?.find((part) => part.type === "text")?.text;
  if (text === undefined) return [];
  const parsed = JSON.parse(text);
  return Array.isArray(parsed.messages) ? parsed.messages : [];
}

const collapse = (text) => (text ?? "").split(/\s+/).filter(Boolean).join(" ");

const SPEAKERS = { operator: "operator", agent: "agent (another model)" };

/** One `notifications/claude/channel` per message: the conversation it belongs to in the tag, its text as the body. */
export function notificationFor(message) {
  const lines = [];
  // A title still derived from the first message says nothing the message itself does not.
  if (message.session_title && !collapse(message.text).startsWith(collapse(message.session_title).replace(/…$/, ""))) {
    lines.push(`Conversation: ${message.session_title}`);
  }
  if (Array.isArray(message.context) && message.context.length > 0) {
    lines.push("Earlier in this conversation, before it was switched to you:");
    for (const line of message.context) lines.push(`[${SPEAKERS[line.role] ?? line.role}] ${line.text}`);
    lines.push("", "The operator now writes:");
  }
  if (lines.length > 0) lines.push("");
  lines.push(message.text);
  return {
    method: "notifications/claude/channel",
    params: {
      content: lines.join("\n"),
      meta: { session_id: String(message.session_id), message_id: String(message.message_id) },
    },
  };
}

/** Seconds to wait before reconnecting after the n-th failure in a row: 2, 4, 8 … at most a minute. */
export function backoffSeconds(failures) {
  return Math.min(60, 2 ** Math.max(1, failures));
}
