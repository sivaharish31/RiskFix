
import { useEffect, useRef, useState } from "react";
import type { MemoryItem } from "../lib/api";

type MemoryChipProps = {
  memory: MemoryItem;
};

/**
 * A readable label for a memory, built from its own tags, so the chip says what the memory is
 * about (for example "FIND-001 · AC-01 · 2025 · remediation") instead of showing an opaque UUID.
 * Falls back to the source document, then to a short id.
 */
function chipLabel(memory: MemoryItem): string {
  const tagValue = (prefix: string) =>
    memory.tags?.find(tag => tag.startsWith(prefix))?.slice(prefix.length);
  const parts = [
    tagValue("finding:"),
    tagValue("control:"),
    tagValue("year:"),
    tagValue("kind:"),
  ].filter((part): part is string => Boolean(part));
  if (parts.length > 0) return parts.join(" · ");
  if (memory.sourceDocument) return memory.sourceDocument;
  return memory.id.slice(0, 8);
}

export function MemoryChip({ memory }: MemoryChipProps) {
  const [open, setOpen] = useState(false);
  const chipRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;

    closeRef.current?.focus();

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        chipRef.current?.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [open]);

  const label = chipLabel(memory);
  const formattedDate = memory.createdAt
    ? new Date(memory.createdAt).toLocaleString()
    : "Date unavailable";

  return (
    <span className="memory-chip-wrap">
      <button
        ref={chipRef}
        type="button"
        className="memory-chip"
        onClick={() => setOpen(value => !value)}
        aria-expanded={open}
        aria-label={`View memory ${memory.id}`}
      >
        {label}
      </button>

      {open && (
        <div
          className="memory-chip-popover"
          role="dialog"
          aria-label={`Memory details: ${memory.id}`}
        >
          <div className="memory-chip-header">
            <strong>{label}</strong>
            <button
              ref={closeRef}
              type="button"
              className="memory-chip-close"
              onClick={() => {
                setOpen(false);
                chipRef.current?.focus();
              }}
              aria-label="Close memory details"
            >
              ×
            </button>
          </div>

          <p className="memory-chip-full-text">{memory.text}</p>

          <dl className="memory-chip-meta">
            <div>
              <dt>Memory id</dt>
              <dd>{memory.id}</dd>
            </div>
            <div>
              <dt>Created</dt>
              <dd>{formattedDate}</dd>
            </div>
            <div>
              <dt>Type</dt>
              <dd>{memory.type ?? "Unknown"}</dd>
            </div>
            {memory.sourceDocument && (
              <div>
                <dt>Source</dt>
                <dd>{memory.sourceDocument}</dd>
              </div>
            )}
          </dl>

          {memory.tags && memory.tags.length > 0 && (
            <div className="memory-chip-tags">
              {memory.tags.map(tag => (
                <span key={tag}>{tag}</span>
              ))}
            </div>
          )}
        </div>
      )}
    </span>
  );
}
