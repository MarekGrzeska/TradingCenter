import { fireEvent, screen } from "@testing-library/react-native";
import { ApiError } from "../api/http.ts";
import { ArchivesScreen } from "../archives/ArchivesScreen.tsx";
import { fakeHttp, renderScreen } from "../../test/render.tsx";
import { openArtifact } from "./artifactTarget.ts";
import { listPath, NO_FILTERS } from "./ArtifactsPane.tsx";
import { previewDocument, previewMayLoad } from "./preview.ts";

const ARTIFACT = { id: 5, title: "PSV US100 — 8 grudnia", kind: "html" as const, collection: "psv", summary: "Poziomy na dziś", source_url: null, symbol: "US100", chart_drawings: null, author: "agent" as const, run_id: null, automation: null, size_bytes: 120, created_at: "2026-12-08T07:00:00Z" };
const LIST = "/automations/artifacts?limit=50";
const page = { artifacts: [ARTIFACT], next_before: null };
const page404 = new ApiError(404, "Not Found");
const webview = () => (globalThis as { chartPage?: Record<string, unknown> }).chartPage ?? {};

async function openArtifacts(workbench: ReturnType<typeof fakeHttp>) {
  await renderScreen(<ArchivesScreen />, { workbench, me: { roles: ["viewer"], person: "p" } });
  await fireEvent.press(await screen.findByRole("tab", { name: "Artefakty" }));
}

describe("Artefakty", () => {
  it("lists the newest artifact and opens it in a WebView that runs nothing and keeps links out of the preview", async () => {
    await openArtifacts(fakeHttp({ "/polymarket/events": [], "/polymarket/groups": [], [LIST]: page, "/automations/artifacts/5": { artifact: ARTIFACT, body: "<h1>PSV</h1>" } }));
    await fireEvent.press(await screen.findByRole("button", { name: "PSV US100 — 8 grudnia" }));
    expect(await screen.findByText("Poziomy na dziś")).toBeTruthy();

    expect(webview()).toMatchObject({ javaScriptEnabled: false, allowFileAccess: false, originWhitelist: ["about:*"] });
    expect(webview().onMessage).toBeUndefined();
    expect(String((webview().source as { html: string }).html)).toContain("default-src 'none'");
    expect(screen.queryByRole("button", { name: /Usuń/ })).toBeNull();
  });

  it("says the automations package is not mounted instead of showing an empty list", async () => {
    await openArtifacts(fakeHttp({ "/polymarket/events": [], "/polymarket/groups": [], [LIST]: page404 }));

    expect(await screen.findByText(/Pakiet automatyzacji nie jest zamontowany/)).toBeTruthy();
  });

  it("opens the artifact a push named, and the list with a notice when it is gone", async () => {
    const http = fakeHttp({ "/polymarket/events": [], "/polymarket/groups": [], [LIST]: page, "/automations/artifacts/5": { artifact: ARTIFACT, body: "# PSV" }, "/automations/artifacts/9": page404 });
    openArtifact(5);
    await renderScreen(<ArchivesScreen />, { workbench: http });
    expect(await screen.findByText("Poziomy na dziś")).toBeTruthy();

    await fireEvent.press(screen.getByRole("button", { name: "Zamknij" }));
    openArtifact(9);
    expect(await screen.findByText(/Tego artefaktu już nie ma/)).toBeTruthy();
  });
});

describe("Artefakty: szukanie i usuwanie", () => {
  const base = { "/polymarket/events": [], "/polymarket/groups": [], "/automations/artifact-collections": { collections: [{ collection: "psv", artifacts: 1, latest: "2026-12-08T07:00:00Z" }] }, "/automations/automations": { automations: [] } };

  it("asks the package for the collection, the words and the order instead of filtering the page it has", async () => {
    const http = fakeHttp({ ...base, [LIST]: page, "/automations/artifacts?limit=50&q=FOMC&collection=psv": { artifacts: [], next_before: null } });
    await openArtifacts(http);
    await fireEvent.press(await screen.findByRole("button", { name: "psv" }));
    await fireEvent.changeText(screen.getByLabelText("Szukaj w tytule i streszczeniu"), "FOMC");
    await fireEvent(screen.getByLabelText("Szukaj w tytule i streszczeniu"), "submitEditing");

    expect(await screen.findByText("Nic nie pasuje do wyszukiwania.")).toBeTruthy();
    expect(listPath({ ...NO_FILTERS, automation: "psv-us100", order: "oldest" })).toBe("/automations/artifacts?limit=50&automation=psv-us100&order=oldest");
  });

  async function swipeToDelete(http: ReturnType<typeof fakeHttp>, confirmed: boolean) {
    const authenticate = jest.fn(async () => confirmed);
    await renderScreen(<ArchivesScreen authenticate={authenticate} />, { workbench: http });
    await fireEvent.press(await screen.findByRole("tab", { name: "Artefakty" }));
    await fireEvent.press(await screen.findByRole("button", { name: `Usuń: ${ARTIFACT.title}` }));
    return authenticate;
  }

  it("deletes after Face ID and the row leaves the list", async () => {
    let deleted = false;
    const http = fakeHttp({ ...base, [LIST]: () => (deleted ? { artifacts: [], next_before: null } : page), "DELETE /automations/artifacts/5": () => { deleted = true; return undefined; } });
    const authenticate = await swipeToDelete(http, true);

    expect(await screen.findByText(`Usunięto „${ARTIFACT.title}”.`)).toBeTruthy();
    expect(authenticate).toHaveBeenCalledWith(expect.stringContaining(ARTIFACT.title));
    expect(screen.queryByRole("button", { name: ARTIFACT.title })).toBeNull();
  });

  it("sends nothing when Face ID does not confirm, and the row stays", async () => {
    const http = fakeHttp({ ...base, [LIST]: page });
    await swipeToDelete(http, false);

    expect(await screen.findByText(/Nie potwierdzono tożsamości/)).toBeTruthy();
    expect(http.calls.some((c) => c.method === "DELETE")).toBe(false);
    expect(screen.getByRole("button", { name: ARTIFACT.title })).toBeTruthy();
  });

  it("shows the package's refusal and keeps the row", async () => {
    const http = fakeHttp({ ...base, [LIST]: page, "DELETE /automations/artifacts/5": new ApiError(403, "this caller may not delete, run or cancel in the automations package") });
    await swipeToDelete(http, true);

    expect(await screen.findByText(/Nie usunięto: this caller may not delete/)).toBeTruthy();
    expect(screen.getByRole("button", { name: ARTIFACT.title })).toBeTruthy();
  });
});

describe("the preview document", () => {
  it("puts the content policy before anything it governs, and sends a tapped link to the system instead of the preview", () => {
    expect(previewDocument("<!doctype html><html><head><style>h1{}</style></head></html>")).toMatch(/<head><meta http-equiv="Content-Security-Policy"[^>]*>.*<style>/);
    expect(previewDocument("<p>x</p>").startsWith("<meta http-equiv")).toBe(true);

    const open = jest.fn();
    expect(previewMayLoad("about:blank", open)).toBe(true);
    expect(previewMayLoad("https://comparic.pl/strategia-psv", open)).toBe(false);
    expect(previewMayLoad("file:///etc/hosts", open)).toBe(false);
    expect(open.mock.calls).toEqual([["https://comparic.pl/strategia-psv"]]);
  });
});
