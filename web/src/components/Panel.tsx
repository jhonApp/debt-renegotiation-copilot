import type { ReactNode } from "react";
import { copy } from "../copy/pt-BR";

/** A titled region of the screen. While `busy` it shows its `skeleton` (one pulsing block by default) instead of its content. */
export function Panel({
  id,
  title,
  busy = false,
  children,
  className = "",
  headingLevel = 2,
  hideTitle = false,
  skeleton,
}: {
  id: string;
  title: string;
  busy?: boolean;
  children: ReactNode;
  className?: string;
  /** 3 for a panel that is a sub-section of a shared block (the topics under the evidence). */
  headingLevel?: 2 | 3;
  /** The heading stays for screen readers only (the debug footer draws its own toggle label). */
  hideTitle?: boolean;
  /** Placeholder shapes shown while `busy`, as in the prototype. */
  skeleton?: ReactNode;
}) {
  const Heading = headingLevel === 3 ? "h3" : "h2";
  return (
    <section className={`panel ${className}`} aria-labelledby={`${id}-title`} aria-busy={busy} data-testid={id}>
      <Heading id={`${id}-title`} className={hideTitle ? "section-label sr-only" : "section-label"}>
        {title}
      </Heading>
      {busy ? (
        <>
          {skeleton ?? <div className="sk sk-default" role="presentation" />}
          <span className="sr-only">{copy.loading}</span>
        </>
      ) : (
        children
      )}
    </section>
  );
}
