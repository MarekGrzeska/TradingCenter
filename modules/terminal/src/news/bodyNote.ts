import type { NewsItem } from "./newsApi";

const ORIGIN = { feed: "z feedu", api: "z API źródła", page: "ze strony artykułu" } as const;

/** What the card says about the article beside its text: where it came from, that it is coming, or why it will not. */
export function bodyNote(item: Pick<NewsItem, "bodyStatus" | "bodySource" | "bodyReason">): string {
  switch (item.bodyStatus) {
    case "fetched":
      return item.bodySource === null ? "Pełny tekst." : `Pełny tekst ${ORIGIN[item.bodySource]}.`;
    case "pending":
      return "Pełny tekst przyjdzie.";
    case "failed":
      return `Pełnego tekstu nie będzie${item.bodyReason ? `: ${item.bodyReason}` : ""}.`;
    case "not_applicable":
      return `Pełny tekst jest u źródła${item.bodyReason ? ` (${item.bodyReason})` : ""}.`;
  }
}
