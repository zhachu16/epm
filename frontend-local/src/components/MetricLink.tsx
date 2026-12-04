import { useStore } from "../store";

/** A metric's name as a link that opens it; `lag` says when it is not read in the same period. */
export function MetricLink({ name, lag }: { name: string; lag?: number | null }) {
  const open = useStore((s) => s.open);
  const note = lag === undefined || lag === 0 ? null : lag === null ? "all" : lag === 1 ? "prev" : `t-${lag}`;
  return (
    <span className="link" onClick={() => open("metric", name)} title={note === "all" ? "reads the whole series" : undefined}>
      {name}
      {note && <span className="lag">{note}</span>}
    </span>
  );
}
