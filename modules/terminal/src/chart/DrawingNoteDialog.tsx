import type { AgentChartDrawing } from "../agent/agentApi";
import { MessageBody } from "../agent/MessageBody";
import { ModalShell } from "../ui/ModalShell";
import { formatInstant } from "../ui/formatTime";
import type { ChartDrawings } from "./Chart";
import { DrawingControls } from "./DrawingControls";
import { priceSummary, shapeLabel } from "./drawingFields";

/** An object with a note, read whole: the 224 px card is for a caption, not text to read. The conversation's own
 *  Markdown renders it, so its refusal of raw HTML and unsafe links holds for what the agent wrote here. */
export function DrawingNoteDialog({
  drawing,
  drawings,
  editing,
  onClose,
}: {
  drawing: AgentChartDrawing;
  drawings: ChartDrawings;
  /** Opened from the card's "Add note": the editor is out and the note field first. */
  editing: boolean;
  onClose(): void;
}) {
  return (
    <ModalShell title={drawing.label ?? shapeLabel(drawing)} showCloseButton onClose={onClose}>
      <div data-testid={`drawing-dialog-${drawing.id}`} className="flex flex-col gap-2">
        <p className="text-xs text-ink-muted">
          <span className="mr-2 text-[10px] tracking-wide text-secondary uppercase">{shapeLabel(drawing)}</span>
          {priceSummary(drawing)}
        </p>
        <p className="text-[10px] text-secondary">
          drawn {formatInstant(drawing.createdAt)}
          {drawing.hidden && <span className="ml-1 text-warning uppercase">· hidden</span>}
        </p>
        {drawing.note !== null && (
          <div className="rounded border border-border bg-panel p-3 text-sm leading-relaxed">
            <MessageBody text={drawing.note} />
          </div>
        )}
        <DrawingControls drawing={drawing} drawings={drawings} editingNote={editing} />
      </div>
    </ModalShell>
  );
}
