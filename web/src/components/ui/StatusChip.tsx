import { copy } from "../../copy/pt-BR";
import { Icon, type IconName } from "./Icon";

const VARIANT: Record<string, { cls: string; icon: IconName }> = {
  READY: { cls: "chip-ready", icon: "check" },
  NOT_READY: { cls: "chip-not-ready", icon: "bang" },
  UNSUPPORTED: { cls: "chip-unsupported", icon: "arrow" },
  ERROR: { cls: "chip-error", icon: "bang" },
};

/** Readiness status as a 56 px chip: icon disc (decorative) and the status code; the long phrase is read by assistive technology. */
export function StatusChip({ status }: { status: string }) {
  const v = VARIANT[status] ?? VARIANT.ERROR;
  return (
    <p className={`status chip ${v.cls} status-${status}`} data-testid="readiness-status">
      <span className="chip-disc">
        <Icon name={v.icon} size={18} />
      </span>
      {status}
      <span className="sr-only">
        {" "}
        {copy.readiness.status[status] ?? status} ({status})
      </span>
    </p>
  );
}
