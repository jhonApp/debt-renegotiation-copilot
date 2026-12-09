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

  return (
    <header className="header">
      <div className="title-block">
        <p className="kicker">
          <Icon name="sparkle" size={18} /> {copy.kicker}
        </p>
        <h1>
          {words.join(" ")} <span className="hl">{lastWord}</span>
        </h1>
      </div>
      <div className="controls">
        <label>
          {copy.manager}
          <select value={other ? OTHER : state.managerId} onChange={(e) => onManager(e.target.value)}>
            {MANAGERS.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
            <option value={OTHER}>{copy.otherManager}</option>
          </select>
        </label>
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
        <label>
          {copy.customer}
          <select value={state.customerId} onChange={(e) => actions.setCustomer(e.target.value)}>
            {CUSTOMERS.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <span className="avatar" aria-hidden="true" title={customerName} data-testid="avatar">
          {initials(customerName)}
        </span>
        <button type="button" className="new-conversation" onClick={actions.newConversation}>
          <Icon name="plus" size={16} />
          {copy.newConversation}
        </button>
      </div>
      <p className="health" data-state={health.state}>
        {health.messages.join(" · ")}
      </p>
    </header>
  );
}
