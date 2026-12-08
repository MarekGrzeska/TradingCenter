// Archiwa: what the four archives hold, for reading — Polymarket's tracked events and their prices, the news headlines, the
// posts of the accounts followed, and the artifacts runs saved. A viewer may read all three; only an admin is offered writes: managing the Polymarket observations (as the pocket does) and keeping a headline.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { Linking, Text } from "react-native";
import { useApp } from "../app-context.tsx";
import type { Http } from "../api/http.ts";
import { canWrite } from "../access/roles.ts";
import { useArtifactTarget } from "../artifacts/artifactTarget.ts";
import { ArtifactsPane } from "../artifacts/ArtifactsPane.tsx";
import { Reading, Row, Segmented, SectionTitle, useRead } from "../components/lists.tsx";
import { Page } from "../components/ui.tsx";
import { PolymarketPane } from "../polymarket/PolymarketPane.tsx";
import type { components as Social } from "../data/contract.social.generated.ts";
import { writeErrorText } from "../query.ts";
import { dayAndClock } from "../signals/format.ts";
import { colors, type } from "../theme.ts";

type News = Social["schemas"]["NewsOut"];
type Posts = Social["schemas"]["PostsOut"];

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

type Pane = "polymarket" | "news" | "social" | "artifacts";

export function ArchivesScreen() {
  const { workbench, me } = useApp();
  const [pane, setPane] = useState<Pane>("polymarket");
  const [wanted, setWanted] = useState<number | null>(null);
  useArtifactTarget(
    useCallback((artifactId: number | null) => {
      setPane("artifacts");
      setWanted(artifactId);
    }, []),
  );
  const opened = useCallback(() => setWanted(null), []);
  return (
    <Page style={{ padding: 0, gap: 0 }}>
      <Segmented<Pane> value={pane} onChange={setPane} options={[{ value: "polymarket", label: "Polymarket" }, { value: "news", label: "News" }, { value: "social", label: "Social" }, { value: "artifacts", label: "Artefakty" }]} />
      {pane === "polymarket" ? <PolymarketPane http={workbench} writable={canWrite(me.roles)} /> : pane === "news" ? <NewsPane http={workbench} writable={canWrite(me.roles)} /> : pane === "social" ? <SocialPane http={workbench} /> : <ArtifactsPane http={workbench} wanted={wanted} onOpened={opened} />}
    </Page>
  );
}
