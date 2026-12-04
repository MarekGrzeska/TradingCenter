// Archiwa: what the three archives hold, for reading — Polymarket's tracked events and their prices, the news headlines, the
// posts of the accounts followed. A viewer may read all three; only an admin is offered the one write here, keeping a headline.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Linking, Text } from "react-native";
import { useApp } from "../app-context.tsx";
import type { Http } from "../api/http.ts";
import { canWrite } from "../access/roles.ts";
import { Reading, Row, Segmented, SectionTitle, useRead } from "../components/lists.tsx";
import { Page } from "../components/ui.tsx";
import type { components as Poly } from "../data/contract.polymarket.generated.ts";
import type { components as Social } from "../data/contract.social.generated.ts";
import { writeErrorText } from "../query.ts";
import { dayAndClock } from "../signals/format.ts";
import { colors, type } from "../theme.ts";

type Event = Poly["schemas"]["TrackedEventOut"];
type News = Social["schemas"]["NewsOut"];
type Posts = Social["schemas"]["PostsOut"];

/** A probability on 0..1 as a percentage. */
export const asPercent = (p: number | null): string => (p === null ? "—" : `${Math.round(p * 100)}%`);

function PolymarketPane({ http }: { http: Http }) {
  const events = useRead<Event[]>(http, "/polymarket/events");
  return (
    <Reading query={events}>
      {(list) =>
        list.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Brak śledzonych wydarzeń.</Text> : list.map((event) => (
          <Row
            key={event.id}
            title={event.title}
            meta={event.markets.slice(0, 3).map((m) => `${m.label ?? m.question}: ${m.outcomes.map((o) => `${o.name} ${asPercent(o.price)}`).join(" / ")}`).join("\n")}
          />
        ))
      }
    </Reading>
  );
}

function NewsPane({ http, writable }: { http: Http; writable: boolean }) {
  const client = useQueryClient();
  const news = useRead<News>(http, "/social/news?hours=24&limit=100");
  const keep = useMutation({
    mutationFn: ({ source, external_id, keep }: { source: string; external_id: string; keep: boolean }) => http.json<unknown>("/social/news/keep", { method: "PUT", body: { source, external_id, keep } }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["read", http.base, "/social/news?hours=24&limit=100"] }),
  });
  return (
    <Reading query={news}>
      {(page) => (
        <>
          {keep.isError ? <Text accessibilityRole="alert" style={{ color: colors.down }}>{writeErrorText(keep.error)}</Text> : null}
          {page.items.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Brak wiadomości z ostatniej doby.</Text> : null}
          {page.items.map((item) => (
            <Row
              key={`${item.source}-${item.external_id}`}
              title={item.title}
              meta={`${item.publisher} · ${dayAndClock(item.published_at ?? item.first_seen_at)}`}
              onPress={item.url === null ? undefined : () => void Linking.openURL(item.url as string)}
              right={writable ? <Text accessibilityRole="button" accessibilityLabel={item.kept_at === null ? "Zachowaj" : "Nie zachowuj"} onPress={() => keep.mutate({ source: item.source, external_id: item.external_id, keep: item.kept_at === null })} style={{ color: colors.accent, padding: 8 }}>{item.kept_at === null ? "☆" : "★"}</Text> : undefined}
            />
          ))}
        </>
      )}
    </Reading>
  );
}

function SocialPane({ http }: { http: Http }) {
  const posts = useRead<Posts>(http, "/social/posts?hours=24&limit=100");
  return (
    <Reading query={posts}>
      {(page) => (
        <>
          <SectionTitle>Ostatnie 24 godziny</SectionTitle>
          {page.posts.length === 0 ? <Text style={{ ...type.body, color: colors.muted }}>Brak wpisów.</Text> : null}
          {page.posts.map((post) => (
            <Row key={`${post.source}-${post.external_id}`} title={post.translated_content ?? post.content} meta={`${post.author} · ${dayAndClock(post.published_at)}${post.impact_score === null ? "" : ` · wpływ ${post.impact_score}`}`} />
          ))}
        </>
      )}
    </Reading>
  );
}

export function ArchivesScreen() {
  const { workbench, me } = useApp();
  const [pane, setPane] = useState<"polymarket" | "news" | "social">("polymarket");
  return (
    <Page style={{ padding: 0, gap: 0 }}>
      <Segmented<"polymarket" | "news" | "social"> value={pane} onChange={setPane} options={[{ value: "polymarket", label: "Polymarket" }, { value: "news", label: "News" }, { value: "social", label: "Social" }]} />
      {pane === "polymarket" ? <PolymarketPane http={workbench} /> : pane === "news" ? <NewsPane http={workbench} writable={canWrite(me.roles)} /> : <SocialPane http={workbench} />}
    </Page>
  );
}
