// Placeholder shapes of each panel while a reply is pending. Decorative: Panel adds the screen-reader text.
const BAR_WIDTHS = [90, 80, 85, 70];

export function ReadinessSkeleton() {
  return (
    <div className="sk-stack" role="presentation">
      <div className="sk" style={{ height: 64, width: "60%" }} />
      {BAR_WIDTHS.map((w) => (
        <div key={w} className="sk" style={{ height: 20, width: `${w}%` }} />
      ))}
    </div>
  );
}

export function EvidenceSkeleton() {
  return (
    <>
      <div className="sk-grid" role="presentation">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="sk sk-card" />
        ))}
      </div>
      <div className="sk sk-wide" role="presentation" />
    </>
  );
}

export function ScenariosSkeleton() {
  return (
    <>
      <div className="sk sk-scenario" role="presentation" />
      <div className="sk sk-scenario" role="presentation" />
    </>
  );
}
