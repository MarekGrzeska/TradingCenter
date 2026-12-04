import { parseSseFrame, readAgentStream, splitSseFrames } from "./stream.ts";

const bodyOf = (...chunks: string[]): ReadableStream<Uint8Array> => {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
};
const collect = async (body: ReadableStream<Uint8Array>) => {
  const out = [];
  for await (const event of readAgentStream(body)) out.push(event);
  return out;
};

describe("the turn's stream", () => {
  it("hands back the piece that is not a whole frame yet", () => {
    expect(splitSseFrames("event: a\ndata: 1\n\nevent: b\ndata: 2")).toEqual({ frames: ["event: a\ndata: 1"], remainder: "event: b\ndata: 2" });
  });

  it("reads fragments split across chunks and stops at the first terminal event", async () => {
    const events = await collect(bodyOf('event: fragment\ndata: {"text":"Wit', 'aj"}\n\n: keepalive\n\nevent: complete\ndata: {"incomplete":false}\n\nevent: fragment\ndata: {"text":"x"}\n\n'));

    expect(events).toEqual([{ kind: "fragment", text: "Witaj" }, { kind: "complete", incomplete: false }]);
  });

  it("ends without a terminal event when the body just stops, which is how a lost turn looks", async () => {
    const events = await collect(bodyOf('event: fragment\ndata: {"text":"a"}\n\n'));

    expect(events).toEqual([{ kind: "fragment", text: "a" }]);
  });

  it("ignores an event name it does not know", () => {
    expect(parseSseFrame("event: surprise\ndata: {}")).toBeNull();
  });
});
