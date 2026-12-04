import { useEffect, useRef, useState } from "react";

export interface ExportItem {
  id: string;
  label: string;
  hint: string;
  href: string;
  unavailable?: string; // why it cannot be downloaded, shown instead of the hint
}

/** The top bar's Export button: a menu of downloads. */
export function ExportMenu({ items }: { items: ExportItem[] }) {
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const outside = (e: MouseEvent) => {
      if (!menu.current?.contains(e.target as Node)) setOpen(false);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  return (
    <div className="menu" ref={menu}>
      <button className="btn small" onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open} data-testid="export">
        Export ▾
      </button>
      {open && (
        <div className="menu-list" role="menu">
          {items.map((item) =>
            item.unavailable ? (
              <span key={item.id} className="menu-item disabled" role="menuitem" aria-disabled data-testid={`export-${item.id}`}>
                {item.label}
                <span className="hint">{item.unavailable}</span>
              </span>
            ) : (
              <a key={item.id} className="menu-item" role="menuitem" href={item.href} onClick={() => setOpen(false)} data-testid={`export-${item.id}`}>
                {item.label}
                <span className="hint">{item.hint}</span>
              </a>
            ),
          )}
        </div>
      )}
    </div>
  );
}
