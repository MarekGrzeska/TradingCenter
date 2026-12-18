import { useState } from "react";
import type { AgentChartDrawing, AgentDrawingPatch } from "../agent/agentApi";
import { warsawDateTimeEpochSeconds, warsawDateTimeInput } from "../ui/formatTime";
import { priceFields, timeFields } from "./drawingFields";
import { Button } from "../ui/Button";

/** The agent's drawing palette, in the order the chart cycles it for a drawing with no colour of its own. */
const PALETTE = ["--color-drawing-1", "--color-drawing-2", "--color-drawing-3", "--color-drawing-4"];

/** The module's own limit, said here so a long note is refused before the round trip rather than after it. */
const MAX_NOTE_CHARS = 4000;

/** Only the shape's own fields, since a field that can only be refused is a form that lies. One component for the
 *  list, the card and the note dialog, because "Save" has to mean the same thing in all three. */
export function DrawingEditor({
  drawing,
  busy,
  onSubmit,
  noteFirst = false,
}: {
  drawing: AgentChartDrawing;
  busy: boolean;
  onSubmit(patch: AgentDrawingPatch): Promise<void>;
  /** Opened to write a note: the note field takes the focus and comes first. */
  noteFirst?: boolean;
}) {
  const fields = priceFields(drawing);
  const moments = timeFields(drawing);
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(fields.map((field) => [field.role, String(field.value)])),
  );
  const [times, setTimes] = useState<Record<string, string>>(() =>
    Object.fromEntries(moments.map((field) => [field.role, warsawDateTimeInput(field.value)])),
  );
  const [label, setLabel] = useState(drawing.label ?? "");
  const [note, setNote] = useState(drawing.note ?? "");
  const standingColor = drawing.color ?? PALETTE[Math.abs(Math.trunc(drawing.id)) % PALETTE.length];
  const [color, setColor] = useState(standingColor);

  function build(): AgentDrawingPatch | string {
    const patch: AgentDrawingPatch = {};
    for (const field of fields) {
      const raw = values[field.role] ?? "";
      const value = Number(raw);
      if (!Number.isFinite(value) || value <= 0) return `${field.label} must be a price above zero`;
      // Only what actually moved: sending every field back would make a correction of the
      // caption alone into a write of the prices too.
      if (value !== field.value) patch[field.role] = value;
    }
    for (const field of moments) {
      const value = warsawDateTimeEpochSeconds(times[field.role] ?? "");
      if (value === null) return `${field.label} must be a date and a time`;
      // Compared at the input's own precision, so a moment stored with seconds is not "moved" by being shown.
      if (warsawDateTimeInput(value) !== warsawDateTimeInput(field.value)) patch[field.role] = value;
    }
    const trimmed = label.trim();
    if (trimmed !== (drawing.label ?? "")) {
      if (trimmed === "") return "A caption cannot be blank — leave the old one or type a new one";
      patch.label = trimmed;
    }
    const written = note.trim();
    if (written.length > MAX_NOTE_CHARS) return `A note holds at most ${MAX_NOTE_CHARS} characters`;
    if (written !== (drawing.note ?? "")) patch.note = written;
    if (color !== standingColor) patch.color = color;
    if (Object.keys(patch).length === 0) return "Nothing was changed";
    return patch;
  }

  const [problem, setProblem] = useState<string | null>(null);

  const noteField = (
    <label key="note" className="flex flex-col gap-0.5 text-[10px] text-ink-muted">
      <span>Note (Markdown)</span>
      <textarea
        aria-label={`Note of drawing ${drawing.id}`}
        value={note}
        autoFocus={noteFirst}
        rows={noteFirst ? 8 : 3}
        onChange={(event) => setNote(event.target.value)}
        className="w-full rounded border border-border bg-sunken px-1 py-0.5 font-mono text-xs text-ink"
      />
    </label>
  );

  return (
    <form
      className="mt-1 flex flex-col gap-1"
      onSubmit={(event) => {
        event.preventDefault();
        const built = build();
        if (typeof built === "string") {
          setProblem(built);
          return;
        }
        setProblem(null);
        void onSubmit(built);
      }}
    >
      {noteFirst && noteField}
      {fields.map((field) => (
        <label key={field.role} className="flex items-center gap-2 text-[10px] text-ink-muted">
          <span className="w-12">{field.label}</span>
          <input
            type="number"
            step="any"
            aria-label={`${field.label} of drawing ${drawing.id}`}
            value={values[field.role] ?? ""}
            onChange={(event) => setValues({ ...values, [field.role]: event.target.value })}
            className="w-24 rounded border border-border bg-sunken px-1 text-xs text-ink"
          />
        </label>
      ))}
      {moments.map((field) => (
        <label key={field.role} className="flex items-center gap-2 text-[10px] text-ink-muted">
          <span className="w-12">{field.label}</span>
          <input
            type="datetime-local"
            aria-label={`${field.label} of drawing ${drawing.id}`}
            value={times[field.role] ?? ""}
            onChange={(event) => setTimes({ ...times, [field.role]: event.target.value })}
            className="w-40 rounded border border-border bg-sunken px-1 text-xs text-ink"
          />
        </label>
      ))}
      <label className="flex items-center gap-2 text-[10px] text-ink-muted">
        <span className="w-12">Caption</span>
        <input
          type="text"
          aria-label={`Caption of drawing ${drawing.id}`}
          value={label}
          onChange={(event) => setLabel(event.target.value)}
          className="w-40 rounded border border-border bg-sunken px-1 text-xs text-ink"
        />
      </label>
      <div role="radiogroup" aria-label={`Colour of drawing ${drawing.id}`} className="flex items-center gap-2 text-[10px] text-ink-muted">
        <span className="w-12">Colour</span>
        {PALETTE.map((token, index) => (
          <button
            key={token}
            type="button"
            role="radio"
            aria-checked={color === token}
            aria-label={`Colour ${index + 1} of drawing ${drawing.id}`}
            onClick={() => setColor(token)}
            style={{ backgroundColor: `var(${token})` }}
            className={`h-4 w-4 rounded-full border ${color === token ? "border-ink ring-1 ring-ink" : "border-border"}`}
          />
        ))}
      </div>
      {!noteFirst && noteField}
      {problem !== null && <p className="text-[10px] text-critical">{problem}</p>}
      <Button
        size="2xs"
        className="self-start"
        type="submit"
        disabled={busy}
      >
        Save
      </Button>
    </form>
  );
}
