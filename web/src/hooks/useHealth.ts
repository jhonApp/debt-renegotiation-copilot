import { useEffect, useState } from "react";
import type { ApiClient } from "../api/client";
import { ApiError } from "../api/errors";
import { copy } from "../copy/pt-BR";

export interface HealthView {
  state: "checking" | "ok" | "api_down" | "db_down";
  messages: string[];
}

/** One non-blocking `/healthz` call at mount. */
export function useHealth(client: ApiClient): HealthView {
  const [view, setView] = useState<HealthView>({ state: "checking", messages: [copy.health.checking] });
  useEffect(() => {
    let alive = true;
    client
      .getHealth()
      .then((health) => {
        if (!alive) return;
        const messages = [copy.health.ok];
        const knowledge = health.knowledge;
        if (knowledge === "warming") messages.push(copy.health.knowledgeWarming);
        else if (knowledge === "failed") messages.push(copy.health.knowledgeFailed);
        else if (knowledge === "empty") messages.push(copy.health.knowledgeEmpty);
        else if (knowledge === "ready") messages.push(copy.health.knowledgeReady);
        if (health.llm_configured === false) messages.push(copy.health.llmMissing);
        setView({ state: "ok", messages });
      })
      .catch((error: unknown) => {
        if (!alive) return;
        const db = error instanceof ApiError && error.code === "DB_UNAVAILABLE";
        setView(
          db
            ? { state: "db_down", messages: [copy.health.dbDown] }
            : { state: "api_down", messages: [copy.health.apiDown] },
        );
      });
    return () => {
      alive = false;
    };
  }, [client]);
  return view;
}
