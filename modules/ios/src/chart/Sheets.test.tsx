import { fireEvent, render, screen } from "@testing-library/react-native";
import { DrawingSheet } from "./Sheets.tsx";
import type { Drawing } from "./drawings.ts";

const FOMC: Drawing = {
  id: 4,
  symbol: "US100",
  label: "FOMC",
  color: null,
  note: "**Decyzja:** bez zmian",
  hidden: false,
  geometry: { kind: "span", start: 1796119200, end: 1796205600 },
};

describe("DrawingSheet", () => {
  it("shows a span's moments instead of prices and the note whole, and saves a rewritten note", async () => {
    const onSave = jest.fn(async () => {});
    await render(<DrawingSheet drawing={FOMC} onSave={onSave} onDelete={jest.fn(async () => {})} onClose={jest.fn()} />);

    expect(screen.getByLabelText("Początek")).toBeTruthy();
    expect(screen.getByLabelText("Koniec")).toBeTruthy();
    expect(screen.queryByLabelText("Cena")).toBeNull();
    expect(screen.getByText("Decyzja:")).toBeTruthy();

    await fireEvent.changeText(screen.getByLabelText("Notatka (Markdown)"), "Podwyżka o 25 pb");
    await fireEvent.press(screen.getByText("Zapisz"));
    expect(onSave).toHaveBeenCalledWith({ note: "Podwyżka o 25 pb" });
  });

  it("says a refused save without closing", async () => {
    const onClose = jest.fn();
    await render(
      <DrawingSheet
        drawing={FOMC}
        onSave={jest.fn(async () => Promise.reject(new Error("moduł odmówił")))}
        onDelete={jest.fn(async () => {})}
        onClose={onClose}
      />,
    );

    await fireEvent.changeText(screen.getByLabelText("Notatka (Markdown)"), "x");
    await fireEvent.press(screen.getByText("Zapisz"));
    expect(await screen.findByText("moduł odmówił")).toBeTruthy();
    expect(onClose).not.toHaveBeenCalled();
  });
});
