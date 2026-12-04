import { Fragment, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { Breakdown } from "../lib/breakdown";
import { formatNumber } from "../lib/format";
import { useStore } from "../store";

const GAP = 6; // between the cell and the card: small enough for the pointer to cross
const MARGIN = 8; // kept clear of the window's edges

/**
 * A card beside a table cell that shows what its value is made of: the formula, the metrics
 * it combines with their values in that period, and the total. Its metrics open on a click.
 */
export function BreakdownCard({
  data,
  label,
  anchor,
  onEnter,
  onLeave,
}: {
  data: Breakdown;
  label: string;
  anchor: DOMRect;
  onEnter: () => void;
  onLeave: () => void;
}) {
  const card = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState<{ left: number; top: number } | null>(null);
  const open = useStore((s) => s.open);

  // below the cell where there is room, otherwise above it; measured before it is painted
  useLayoutEffect(() => {
    const box = card.current?.getBoundingClientRect();
    if (!box) return;
    const left = Math.max(MARGIN, Math.min(anchor.left, window.innerWidth - box.width - MARGIN));
    const below = anchor.bottom + GAP;
    const fits = below + box.height <= window.innerHeight - MARGIN;
    setPlace({ left, top: fits ? below : Math.max(MARGIN, anchor.top - GAP - box.height) });
  }, [anchor.left, anchor.top, anchor.bottom, data.metric, data.period, data.lines.length]);

  const period = data.period === null ? null : `${data.period}${data.actual ? "A" : "E"}`;
  const meta = [label === data.metric ? null : data.metric, period, data.unit].filter(Boolean);
  const total = formatNumber(data.value, data.unit);

  return createPortal(
    <div
      ref={card}
      className="breakdown"
      style={place ?? { left: 0, top: 0, visibility: "hidden" }}
      onMouseEnter={onEnter}
      onMouseLeave={onLeave}
      role="tooltip"
      data-testid="breakdown"
    >
      <div className="b-head">
        <div className="b-title">{label}</div>
        {meta.length > 0 && <div className="b-meta">{meta.join(" · ")}</div>}
        <div className="b-formula">
          <span className="b-label">Formula</span>
          {data.formula}
        </div>
      </div>
      <div className="b-bar">
        <span>{label}</span>
        <span>{total}</span>
      </div>
      {data.reported ? (
        <div className="b-note">
          A reported value, read from source <span className="mono">{data.reported}</span>. The formula applies from the first forecast period.
        </div>
      ) : (
        <>
          <div className="b-lines">
            {!data.exact && <div className="b-caption">Calculated from</div>}
            {data.lines.map((line, i) => (
              <Fragment key={i}>
                <span className="b-op">{line.op}</span>
                {line.metric ? (
                  <button className="b-name" onClick={() => open("metric", line.metric!)} title={`Open ${line.metric}`}>
                    {line.metric}
                    {line.note && <span className="b-lag">{line.note}</span>}
                  </button>
                ) : (
                  <span className="b-name muted">number</span>
                )}
                <span className="b-val">{line.value === null ? (line.note === "all periods" ? "" : "—") : formatNumber(line.value, line.unit)}</span>
              </Fragment>
            ))}
            {data.exact && (
              <>
                <span className="b-rule" />
                <span className="b-op b-total">=</span>
                <span className="b-name b-total">{label}</span>
                <span className="b-val b-total">{total}</span>
              </>
            )}
          </div>
          <div className="b-note">{data.note}</div>
        </>
      )}
    </div>,
    document.body,
  );
}
