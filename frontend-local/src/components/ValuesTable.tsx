import { useEffect, useRef, useState } from "react";
import type { AppState, ValueDict } from "../api/types";
import { breakdown } from "../lib/breakdown";
import { formatNumber } from "../lib/format";
import { BreakdownCard } from "./Breakdown";

export interface ValueRow {
  key: string;
  label: string;
  metric?: string;
  unit?: string | null;
  value?: ValueDict | null;
  style?: "normal" | "subtotal" | "total" | "header";
}

interface Hover {
  row: ValueRow;
  period: string | null;
  anchor: DOMRect;
}

// Long enough that crossing the table does not flash cards, short enough to feel direct.
const OPEN_MS = 180;
// Long enough to move the pointer from the cell onto its card.
const CLOSE_MS = 160;

/**
 * Rows of metrics against the periods of an axis, historical periods shown muted. Hovering
 * the value of a calculated metric shows what it is made of.
 */
export function ValuesTable({
  state,
  rows,
  onOpen,
}: {
  state: AppState;
  rows: ValueRow[];
  onOpen?: (metric: string) => void;
}) {
  const axisName = rows.find((r) => r.value?.axis)?.value?.axis ?? null;
  const axis = axisName ? state.model.axes?.[axisName] : undefined;
  const periods = axis ? axis.values.map(String) : [];
  const historical = new Set((axis?.historical ?? []).map(String));
  const scalarOnly = periods.length === 0;

  const [hover, setHover] = useState<Hover | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const later = (ms: number, then: () => void) => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(then, ms);
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);
  // the card sits beside its cell, so it cannot stay once the cell scrolls away
  const showing = hover !== null;
  useEffect(() => {
    if (!showing) return;
    const close = () => setHover(null);
    window.addEventListener("scroll", close, true);
    return () => window.removeEventListener("scroll", close, true);
  }, [showing]);
  const explained = hover?.row.metric ? breakdown(state, hover.row.metric, hover.period) : null;

  return (
    <>
      <table className="grid">
        <thead>
          <tr>
            <th>{axisName ?? ""}</th>
            {scalarOnly ? <th>value</th> : periods.map((p) => <th key={p}>{historical.has(p) ? `${p}A` : `${p}E`}</th>)}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            if (row.style === "header") {
              return (
                <tr key={row.key} className="header">
                  <td colSpan={periods.length + 1}>{row.label}</td>
                </tr>
              );
            }
            const value = row.value;
            const cells = scalarOnly
              ? [value?.axis === null ? value.value : null]
              : periods.map((p) => (value?.axis ? value.values?.[p] : p === periods[periods.length - 1] ? value?.value : null));
            const calculated = Boolean(row.metric && state.metrics[row.metric]?.formula);
            return (
              <tr key={row.key} className={`${row.style ?? ""} ${row.metric && onOpen ? "clickable" : ""}`}>
                <td onClick={() => row.metric && onOpen?.(row.metric)} title={row.metric}>
                  {row.label}
                </td>
                {cells.map((v, i) => {
                  const empty = v === null || v === undefined;
                  const explain = calculated && !empty;
                  const period = scalarOnly ? null : periods[i];
                  return (
                    <td
                      key={i}
                      className={`${!scalarOnly && historical.has(periods[i]) ? "hist" : ""} ${empty ? "missing" : ""} ${explain ? "calc" : ""}`}
                      onMouseEnter={
                        explain
                          ? (e) => {
                              const anchor = e.currentTarget.getBoundingClientRect();
                              // an open card follows the pointer to the next cell at once
                              later(showing ? 0 : OPEN_MS, () => setHover({ row, period, anchor }));
                            }
                          : undefined
                      }
                      onMouseLeave={explain ? () => later(CLOSE_MS, () => setHover(null)) : undefined}
                    >
                      {empty ? (value?.axis === null && !scalarOnly ? "" : "—") : formatNumber(v, row.unit)}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
      {hover && explained && (
        <BreakdownCard
          data={explained}
          label={hover.row.label}
          anchor={hover.anchor}
          onEnter={() => window.clearTimeout(timer.current)}
          onLeave={() => later(CLOSE_MS, () => setHover(null))}
        />
      )}
    </>
  );
}
