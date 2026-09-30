import type { NewsItem } from "./api";

const ORIGIN = { feed: "from the feed", api: "from the source's API", page: "from the article page" } as const;

/** What the card says about the article beside its text: where it came from, that it is coming, or why it will not. */
export function bodyNote(item: Pick<NewsItem, "bodyStatus" | "bodySource" | "bodyReason">): string {
  switch (item.bodyStatus) {
    case "fetched":
      return item.bodySource === null ? "Full text." : `Full text ${ORIGIN[item.bodySource]}.`;
    case "pending":
      return "The full text is on its way.";
    case "failed":
      return `No full text${item.bodyReason ? `: ${item.bodyReason}` : ""}.`;
    case "not_applicable":
      return `The full text is at the source${item.bodyReason ? ` (${item.bodyReason})` : ""}.`;
  }
}
