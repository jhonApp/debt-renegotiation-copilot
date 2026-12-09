/** One bar of the timeline, placed by offset and width (percentages of the run span). Orange for llm calls. */
export function TimelineBar({ event, offsetPct, widthPct }: { event: string; offsetPct: number; widthPct: number }) {
  return (
    <div className="tl-track" aria-hidden="true">
      <div
        className={`tl-bar ${event === "llm.call" ? "tl-llm" : "tl-other"}`}
        data-testid="timeline-bar"
        style={{ left: `${offsetPct}%`, width: `${widthPct}%` }}
      />
    </div>
  );
}
