import type { ReactNode } from "react";

import { Icon, type IconName } from "@/components/icon";

interface ModulePageProps {
  eyebrow: string;
  title: string;
  description: string;
  icon: IconName;
  status: string;
  statusTone?: "muted" | "success" | "warning";
  children?: ReactNode;
  emptyTitle: string;
  emptyDescription: string;
  nextStep: string;
}

export function ModulePage({
  eyebrow,
  title,
  description,
  icon,
  status,
  statusTone = "muted",
  children,
  emptyTitle,
  emptyDescription,
  nextStep,
}: ModulePageProps) {
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <div className="eyebrow">{eyebrow}</div>
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
        <span className={`status-badge status-${statusTone}`}>{status}</span>
      </div>

      {children}

      <section className="module-empty-panel">
        <div className="module-empty-icon"><Icon name={icon} size={24} /></div>
        <div className="module-empty-content">
          <span className="eyebrow">WORKSPACE DATA</span>
          <h2>{emptyTitle}</h2>
          <p>{emptyDescription}</p>
          <div className="module-next-step">
            <span className="module-next-line" />
            <div>
              <small>NEXT DELIVERY STEP</small>
              <strong>{nextStep}</strong>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
