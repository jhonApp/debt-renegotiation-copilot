// Decorative inline SVG icons (always aria-hidden): the text next to them carries the meaning.
export type IconName =
  | "sparkle"
  | "check"
  | "x"
  | "dash"
  | "arrow"
  | "bang"
  | "plus"
  | "info"
  | "swap"
  | "copy"
  | "forbidden"
  | "chevron-down"
  | "chevron-right"
  | "warning"
  | "refresh";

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
    case "info":
      return (
        <svg {...common} className="icon" {...stroke}>
          <circle cx="12" cy="12" r="9.5" />
          <path d="M12 11v6" />
          <circle cx="12" cy="7.4" r="0.6" fill="currentColor" />
        </svg>
      );
    case "swap":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M5 8h13M14 4l4 4-4 4M19 16H6M10 12l-4 4 4 4" />
        </svg>
      );
    case "copy":
      return (
        <svg {...common} className="icon" {...stroke}>
          <rect x="8.5" y="8.5" width="11" height="11" rx="2.5" />
          <path d="M15.5 8.5V6A2.5 2.5 0 0 0 13 3.5H6A2.5 2.5 0 0 0 3.5 6v7A2.5 2.5 0 0 0 6 15.5h2.5" />
        </svg>
      );
    case "forbidden":
      return (
        <svg {...common} className="icon" {...stroke}>
          <circle cx="12" cy="12" r="9.5" />
          <path d="M5.3 5.3 18.7 18.7" />
        </svg>
      );
    case "chevron-down":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M6 9.5 12 15.5 18 9.5" />
        </svg>
      );
    case "chevron-right":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M9.5 6 15.5 12 9.5 18" />
        </svg>
      );
    case "warning":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M12 3.5 21.5 20h-19Z" />
          <path d="M12 10v4.5" />
          <circle cx="12" cy="17.2" r="0.6" fill="currentColor" />
        </svg>
      );
    case "refresh":
      return (
        <svg {...common} className="icon" {...stroke}>
          <path d="M20 12a8 8 0 1 1-2.6-5.9" />
          <path d="M20 4v5h-5" />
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
