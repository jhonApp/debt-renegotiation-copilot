import { DISCLAIMER, SIMULATED_AUTH } from "../copy/pt-BR";

/** Always on screen, in every state: simulations are never offers (docs/security.md T11). */
export function DisclaimerBanner() {
  return (
    <div className="banner" role="note" aria-label="Aviso">
      <strong>{DISCLAIMER}</strong>
      <span className="banner-auth">{SIMULATED_AUTH}</span>
    </div>
  );
}
