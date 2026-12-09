import type { ReactNode } from "react";
import { copy } from "../copy/pt-BR";

/** A titled region of the screen. While `busy` it shows a skeleton instead of its content. */
export function Panel({
  id,
  title,
  busy = false,
  children,
  className = "",
}: {
  id: string;
  title: string;
  busy?: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`} aria-labelledby={`${id}-title`} aria-busy={busy} data-testid={id}>
      <h2 id={`${id}-title`}>{title}</h2>
      {busy ? (
        <div className="skeleton" role="presentation">
          <span className="sr-only">{copy.loading}</span>
        </div>
      ) : (
        children
      )}
    </section>
  );
}
