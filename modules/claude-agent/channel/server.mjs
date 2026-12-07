// The tc-chat channel (`agent-claude-code`): an MCP server Claude Code starts as a channel, which waits on the
// workbench's `/claude-code/mcp` for what the operator writes to Claude Code in the terminal or the iPhone app, pushes
// each message into the session, and carries the session's `reply` back. It reaches the workbench only through Caddy,
// with the agent's own token from the same helper the session's MCP servers use; it opens no port.
import { execFile } from "node:child_process";
import { promisify } from "node:util";

import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { CallToolRequestSchema, ListToolsRequestSchema } from "@modelcontextprotocol/sdk/types.js";

import { backoffSeconds, messagesOf, notificationFor, parseHeaders, splitCommand } from "./relay.mjs";

const RELAY_URL = process.env.TC_CHAT_RELAY_URL;
const HEADERS_COMMAND = process.env.TC_CHAT_HEADERS_COMMAND;
// Well under the token's hour; the helper refreshes silently from its cache.
const HEADERS_TTL_MS = 10 * 60 * 1000;
const WAIT_SECONDS = 25;

const log = (line) => process.stderr.write(`tc-chat channel: ${line}\n`);
const run = promisify(execFile);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

let cached = null;
async function headers() {
  if (cached !== null && Date.now() - cached.at < HEADERS_TTL_MS) return cached.headers;
  const { file, args } = splitCommand(HEADERS_COMMAND);
  const { stdout } = await run(file, args, { timeout: 20_000 });
  cached = { at: Date.now(), headers: parseHeaders(stdout) };
  return cached.headers;
}

async function connect() {
  if (!RELAY_URL) throw new Error("TC_CHAT_RELAY_URL is not set");
  const transport = new StreamableHTTPClientTransport(new URL(RELAY_URL), {
    fetch: async (url, init) => {
      const merged = new Headers(init?.headers);
      for (const [name, value] of Object.entries(await headers())) merged.set(name, value);
      return fetch(url, { ...init, headers: merged });
    },
  });
  const client = new Client({ name: "tc-chat-channel", version: "1.0.0" });
  await client.connect(transport);
  return client;
}

let workbench = null;

const session = new Server(
  { name: "tc-chat", version: "1.0.0" },
  {
    capabilities: { tools: {}, experimental: { "claude/channel": {} } },
    instructions: [
      "The operator reads the terminal or the iPhone app, not this session: anything meant for them goes through this server's reply tool.",
      "",
      'Messages arrive as <channel source="tc-chat" session_id="..." message_id="...">. Answer with reply, passing session_id back. ' +
        "Put the whole answer in one reply with final=true; for a long piece of work you may send a short reply with final=false first, then the answer with final=true. " +
        "The operator's screen waits until a reply with final=true arrives.",
      "",
      "This is the same operator as on Telegram, in another window. Write in Polish; the screen renders Markdown.",
    ].join("\n"),
  },
);

session.setRequestHandler(ListToolsRequestSchema, async () => ({
  tools: [
    {
      name: "reply",
      description:
        "Answer the operator in the terminal or iPhone app conversation session_id (from the inbound <channel> tag). final=true on the last part of the answer.",
      inputSchema: {
        type: "object",
        properties: {
          session_id: { type: "string", description: "session_id from the inbound <channel> tag" },
          text: { type: "string", description: "the answer, in Markdown" },
          final: { type: "boolean", description: "true on the last part of the answer (default true)" },
        },
        required: ["session_id", "text"],
      },
    },
  ],
}));

session.setRequestHandler(CallToolRequestSchema, async (request) => {
  if (request.params.name !== "reply") {
    return { isError: true, content: [{ type: "text", text: `unknown tool ${request.params.name}` }] };
  }
  const { session_id: sessionId, text, final = true } = request.params.arguments ?? {};
  try {
    const client = workbench ?? (workbench = await connect());
    const result = await client.callTool({
      name: "reply",
      arguments: { session_id: Number(sessionId), text: String(text ?? ""), final: final !== false },
    });
    return { isError: Boolean(result.isError), content: result.content ?? [] };
  } catch (error) {
    workbench = null;
    return { isError: true, content: [{ type: "text", text: `the workbench did not take the reply: ${error.message}` }] };
  }
});

async function pump() {
  let failures = 0;
  for (;;) {
    try {
      workbench = workbench ?? (await connect());
      if (failures > 0) log("connected again");
      failures = 0;
      for (;;) {
        const result = await workbench.callTool(
          { name: "wait_for_operator_messages", arguments: { wait_seconds: WAIT_SECONDS } },
          undefined,
          { timeout: (WAIT_SECONDS + 35) * 1000 },
        );
        for (const message of messagesOf(result)) await session.notification(notificationFor(message));
      }
    } catch (error) {
      failures += 1;
      // A 401 is most often an expired cache entry; the next attempt asks the helper again.
      cached = null;
      const client = workbench;
      workbench = null;
      await client?.close().catch(() => undefined);
      const wait = backoffSeconds(failures);
      log(`${error.message}; again in ${wait}s`);
      await sleep(wait * 1000);
    }
  }
}

process.on("unhandledRejection", (error) => log(`unhandled rejection: ${error}`));
await session.connect(new StdioServerTransport());
void pump();
