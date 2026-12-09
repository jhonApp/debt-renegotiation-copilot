import type { ReactNode } from "react";
import { copy } from "../copy/pt-BR";

/** A titled region of the screen. While `busy` it shows a skeleton instead of its content. */
export function Panel({
  id,
  title,
  busy = false,
  children,
  className = "",
  headingLevel = 2,
}: {
  id: string;
  title: string;
  busy?: boolean;
  children: ReactNode;
  className?: string;
  /** 3 for a panel that is a sub-section of a shared block (the topics under the evidence). */
  headingLevel?: 2 | 3;
}) {
  const Heading = headingLevel === 3 ? "h3" : "h2";
  return (
    <section className={`panel ${className}`} aria-labelledby={`${id}-title`} aria-busy={busy} data-testid={id}>
      <Heading id={`${id}-title`} className="section-label">
        {title}
      </Heading>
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
