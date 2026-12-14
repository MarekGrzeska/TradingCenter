import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { MarketDataError } from "../data/types";
import { ArtifactsView } from "./ArtifactsView";
import type { ArtifactItem, ArtifactsApi } from "./artifactsApi";

/** The tab from the operator's seat: opened from a link, a package that is not there, and a frame that runs nothing. */

function item(overrides: Partial<ArtifactItem> = {}): ArtifactItem {
  return {
    id: 7,
    title: "Analiza US100 8.12",
    kind: "html",
    collection: "psv-us100",
    summary: "poziomy z artykułu",
    sourceUrl: "https://comparic.pl/strategia-psv/",
    symbol: "US100",
    author: "run",
    automation: "PSV rano",
    runId: null,
    sizeBytes: 48_000,
    createdAt: new Date("2026-12-08T05:09:00Z"),
    ...overrides,
  };
}

function api(overrides: Partial<ArtifactsApi> = {}): ArtifactsApi {
  return {
    list: vi.fn(async () => ({ present: true, items: [item()], nextBefore: null })),
    collections: vi.fn(async () => [{ collection: "psv-us100", artifacts: 1 }]),
    automations: vi.fn(async () => ["PSV rano"]),
    read: vi.fn(async () => ({ item: item(), body: "<h1>Analiza</h1><script>alert(1)</script>" })),
    remove: vi.fn(async () => undefined),
    ...overrides,
  };
}

function at(path: string, client: ArtifactsApi) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ArtifactsView api={client} />
    </MemoryRouter>,
  );
}

describe("ArtifactsView", () => {
  it("opens the artifact its address names, in a frame that runs no script and reaches nothing of the terminal", async () => {
    const client = api();
    at("/artifacts?id=7", client);

    const frame = await screen.findByTitle("Analiza US100 8.12");
    const sandbox = frame.getAttribute("sandbox") ?? "";

    expect(client.read).toHaveBeenCalledWith(7, expect.anything());
    expect(sandbox).not.toContain("allow-scripts");
    expect(sandbox).not.toContain("allow-same-origin");
    expect(frame.getAttribute("srcdoc")).toContain("default-src 'none'");
  });

  it("asks the package for the words and the automation rather than filtering the page", async () => {
    const client = api();
    at("/artifacts", client);

    await userEvent.selectOptions(await screen.findByRole("combobox", { name: "Automation" }), "PSV rano");
    await userEvent.type(screen.getByRole("searchbox", { name: "Search titles and summaries" }), "FOMC{Enter}");

    await waitFor(() =>
      expect(client.list).toHaveBeenLastCalledWith({ q: "FOMC", collection: null, automation: "PSV rano", before: null }, expect.anything()),
    );
  });

  it("deletes after the operator confirms", async () => {
    const client = api();
    at("/artifacts?id=7", client);

    await userEvent.click(await screen.findByRole("button", { name: "Delete" }));
    await userEvent.click(confirmInDialog());

    expect(client.remove).toHaveBeenCalledWith(7, expect.anything());
  });

  it("says the package is not there rather than showing an empty list", async () => {
    at("/artifacts", api({ list: vi.fn(async () => ({ present: false, items: [], nextBefore: null })) }));

    expect(await screen.findByText(/no automations package/)).toBeInTheDocument();
  });

  it("tells a failed read from an empty list", async () => {
    const down = vi.fn(async () => {
      throw new MarketDataError("unreachable", "the automations package is not reachable");
    });
    at("/artifacts", api({ list: down }));

    expect(await screen.findByText(/could not be read: the automations package is not reachable/)).toBeInTheDocument();
  });
});

function confirmInDialog(): HTMLElement {
  const buttons = screen.getAllByRole("button", { name: "Delete" });
  return buttons[buttons.length - 1];
}
