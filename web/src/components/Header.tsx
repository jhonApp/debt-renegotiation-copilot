import { useState } from "react";
import { CUSTOMERS, MANAGERS } from "../config/demo";
import { copy } from "../copy/pt-BR";
import { useHealth } from "../hooks/useHealth";
import { initials } from "../lib/visuals";
import { useSession } from "../state/SessionContext";
import { Icon } from "./ui/Icon";

const OTHER = "__other__";

export function Header() {
  const { state, actions, client } = useSession();
  const health = useHealth(client);
  const seeded = MANAGERS.some((m) => m.id === state.managerId);
  const [other, setOther] = useState(!seeded);
  const [freeId, setFreeId] = useState(seeded ? "" : state.managerId);
  const [invalid, setInvalid] = useState(false);

  const onManager = (value: string) => {
    setInvalid(false);
    if (value === OTHER) {
      setOther(true);
      return;
    }
    setOther(false);
    actions.setManager(value);
  };
  const applyFree = () => {
    const ok = actions.setManager(freeId.trim());
    setInvalid(!ok);
  };

  const customerName = CUSTOMERS.find((c) => c.id === state.customerId)?.name ?? "";
  const words = copy.appTitle.split(" ");
  const lastWord = words.pop();

  const down = health.state === "api_down" || health.state === "db_down";
  return (
    <header className="header">
      <div className="title-block">
        <div className="kicker">
          <Icon name="sparkle" size={22} />
          <span className="kicker-label">{copy.kicker}</span>
        </div>
        <h1>
          {words.join(" ")} <span className="hl">{lastWord}</span>
        </h1>
        <div className="health" data-state={health.state} role="status">
          <span className="health-dot" aria-hidden="true" />
          {health.state !== "checking" && (
            <span className="health-icon">
              <Icon name={down ? "x" : "check"} size={13} />
            </span>
          )}
          <span className="health-text">{health.messages.join(" · ")}</span>
        </div>
      </div>
      <div className="controls">
        <div className="field">
          <label className="field-label" htmlFor="manager-select">
            {copy.manager}
          </label>
          <span className="pill-select">
            <select id="manager-select" value={other ? OTHER : state.managerId} onChange={(e) => onManager(e.target.value)}>
              {MANAGERS.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
              <option value={OTHER}>{copy.otherManager}</option>
            </select>
            <Icon name="chevron-down" size={14} />
          </span>
        </div>
        {other && (
          <span className="free-manager">
            <label>
              {copy.otherManagerLabel}
              <input
                type="text"
                value={freeId}
                maxLength={200}
                aria-invalid={invalid}
                onChange={(e) => setFreeId(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") applyFree();
                }}
              />
            </label>
            <button type="button" onClick={applyFree}>
              Usar
            </button>
            {invalid && <span role="alert">{copy.invalidManagerId}</span>}
          </span>
        )}
        <div className="field">
          <label className="field-label" htmlFor="customer-select">
            {copy.customer}
          </label>
          <span className="pill-select pill-customer">
            <span className="avatar" aria-hidden="true" title={customerName} data-testid="avatar">
              {initials(customerName)}
            </span>
            <select id="customer-select" value={state.customerId} onChange={(e) => actions.setCustomer(e.target.value)}>
              {CUSTOMERS.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <Icon name="chevron-down" size={14} />
          </span>
        </div>
        <button type="button" className="new-conversation" onClick={actions.newConversation}>
          <Icon name="plus" size={16} />
          {copy.newConversation}
        </button>
      </div>
    </header>
  );
}
