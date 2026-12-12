import type { AgentChartDrawing } from "../agent/agentApi";
import { formatInstant } from "../ui/formatTime";
import type { ChartDrawings } from "./Chart";
import { DrawingControls } from "./DrawingControls";
import { cardPosition } from "./cardPosition";
import { priceSummary, shapeLabel } from "./drawingFields";
import { Button } from "../ui/Button";

/** What the picked object is, in DOM over the canvas rather than on it: a form painted on a canvas re-implements the
 *  browser's hit-testing and keyboard handling. A click on an object with a note opens `DrawingNoteDialog` instead. */
export interface DrawingCardProps {
  drawing: AgentChartDrawing;
  drawings: ChartDrawings;
  /** Where the operator clicked, in the pane's own coordinates, or null when the object
   *  was picked from the list rather than off the chart. */
  at: { x: number; y: number } | null;
  onClose(): void;
  /** The note dialog: to read the note, or with its editor out when there is none yet. */
  onOpenNote(): void;
}

export function DrawingCard({ drawing, drawings, at, onClose, onOpenNote }: DrawingCardProps) {
  return (
    <div
      data-testid={`drawing-card-${drawing.id}`}
      // Positioned by the pane it sits in, measured live so a resized chart does not leave
      // the card hanging off it.
      ref={(node) => {
        if (!node) return;
        const pane = node.offsetParent as HTMLElement | null;
        const { left, top } = cardPosition(at, {
          width: pane?.clientWidth ?? 0,
          height: pane?.clientHeight ?? 0,
        });
        node.style.left = `${left}px`;
        node.style.top = `${top}px`;
      }}
      className="absolute z-20 w-56 rounded border border-border-strong bg-panel p-2 shadow-lg"
    >
      <div className="flex items-baseline gap-2">
        <span className="text-[10px] tracking-wide text-secondary uppercase">
          {shapeLabel(drawing)}
        </span>
        <span className="text-xs text-ink">{priceSummary(drawing)}</span>
        <Button
          size="2xs"
          className="ml-auto"
          aria-label="Close object card"
          onClick={onClose}
        >
          ✕
        </Button>
      </div>

      {drawing.label && <p className="mt-0.5 truncate text-xs text-ink-muted">{drawing.label}</p>}
      <p className="text-[10px] text-secondary">
        drawn {formatInstant(drawing.createdAt)}
        {drawing.hidden && <span className="ml-1 text-warning uppercase">· hidden</span>}
      </p>

      <DrawingControls
        drawing={drawing}
        drawings={drawings}
        extra={
          drawing.note === null ? (
            <Button size="2xs" aria-label={`Add a note to drawing ${drawing.id}`} onClick={onOpenNote}>
              Add note
            </Button>
          ) : (
            <Button size="2xs" aria-label={`Read the note of drawing ${drawing.id}`} onClick={onOpenNote}>
              Note ¶
            </Button>
          )
        }
      />
    </div>
  );
}
