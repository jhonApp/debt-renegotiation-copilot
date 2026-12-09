// Decorative inline SVG icons (always aria-hidden): the text next to them carries the meaning.
export type IconName = "sparkle" | "check" | "x" | "dash" | "arrow" | "bang" | "plus";

export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  const common = { width: size, height: size, viewBox: "0 0 24 24", "aria-hidden": true, focusable: false } as const;
  const stroke = { fill: "none", stroke: "currentColor", strokeWidth: 2.5, strokeLinecap: "round", strokeLinejoin: "round" } as const;
  switch (name) {
    case "sparkle":
      return (
        <svg {...common} className="icon sparkle">
          <path d="M12 1.5 14.6 9.4 22.5 12 14.6 14.6 12 22.5 9.4 14.6 1.5 12 9.4 9.4Z" />
        </svg>
      );
    case "check":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M4.5 12.5 10 18 19.5 6.5" />
        </svg>
      );
    case "x":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M6 6 18 18M18 6 6 18" />
        </svg>
      );
    case "dash":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M6 12h12" />
        </svg>
      );
    case "arrow":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M5 12h14M13 6l6 6-6 6" />
        </svg>
      );
    case "plus":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M12 5v14M5 12h14" />
        </svg>
      );
    case "bang":
      return (
        <svg {...common} className="icon icon-bang">
          <circle cx="12" cy="12" r="11" className="bang-disc" />
          <path d="M12 6.5v7" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
          <circle cx="12" cy="17.6" r="1.6" fill="currentColor" />
        </svg>
      );
  }
}
