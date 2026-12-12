import { useState } from "react";
import type { AgentChartDrawing } from "../agent/agentApi";
import type { ChartDrawings } from "./Chart";
import { DrawingEditor } from "./DrawingEditor";
import { Button } from "../ui/Button";

/** Edit, hide and remove, with the failure said where pressed — one component for the card and the note dialog, so
 *  the two cannot drift apart (`terminal-chart-objects` spec, "Wskazany obiekt mówi, czym jest"). */
export function DrawingControls({
  drawing,
  drawings,
  editingNote = false,
  extra,
}: {
  drawing: AgentChartDrawing;
  drawings: ChartDrawings;
  /** Open with the editor out and the note field first: the card's "Add note" lands here. */
  editingNote?: boolean;
  /** A button of the host's own, after the shared three. */
  extra?: React.ReactNode;
}) {
  const [editing, setEditing] = useState(editingNote);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  async function act(run: () => Promise<string | null>): Promise<boolean> {
    setBusy(true);
    setFailure(null);
    const problem = await run();
    setBusy(false);
    setFailure(problem);
    return problem === null;
  }

  return (
    <>
      {failure !== null && (
        <p className="mt-1 rounded border border-critical/40 px-1.5 py-0.5 text-[10px] text-critical">
          {failure}
        </p>
      )}

      <div className="mt-1 flex gap-1">
        <Button
          size="2xs"
          onClick={() => {
            setEditing(!editing);
            setFailure(null);
          }}
        >
          Edit
        </Button>
        <Button
          size="2xs"
          disabled={busy}
          aria-label={drawing.hidden ? `Show drawing ${drawing.id}` : `Hide drawing ${drawing.id}`}
          // The host stays open afterwards with this button flipped: hiding is undoable, and the nearest
          // way back has to be where the action happened rather than in the list.
          onClick={() => void act(() => drawings.patch(drawing.id, { hidden: !drawing.hidden }))}
        >
          {drawing.hidden ? "Show" : "Hide"}
        </Button>
        <Button
          size="2xs"
          disabled={busy}
          aria-label={`Remove drawing ${drawing.id}`}
          // The selection is not put down here: the object leaving the list is what does that, and a
          // removal that failed must not look like one that worked.
          onClick={() => void act(() => drawings.remove(drawing.id))}
        >
          Remove
        </Button>
        {extra}
      </div>

      {editing && (
        <DrawingEditor
          drawing={drawing}
          busy={busy}
          noteFirst={editingNote}
          onSubmit={async (patch) => {
            if (await act(() => drawings.patch(drawing.id, patch))) setEditing(false);
          }}
        />
      )}
    </>
  );
}
