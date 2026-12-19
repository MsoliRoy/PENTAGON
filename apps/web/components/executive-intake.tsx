"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { Icon } from "@/components/icon";
import type { ActiveContext } from "@/lib/types";

interface CreatedObjective {
  id: string;
  title: string;
}

type ApiError = { detail?: string; message?: string };

async function getErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

export function ExecutiveIntake() {
  const router = useRouter();
  const [canCreate, setCanCreate] = useState(false);
  const [contextReady, setContextReady] = useState(false);
  const [title, setTitle] = useState("");
  const [outcome, setOutcome] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState<CreatedObjective | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function loadContext() {
      try {
        const response = await fetch("/api/context", { cache: "no-store" });
        if (!response.ok) return;
        const payload = (await response.json()) as { context: ActiveContext | null };
        if (!cancelled) {
          setCanCreate(payload.context?.permissions.includes("objective.create") ?? false);
        }
      } catch {
        if (!cancelled) setCanCreate(false);
      } finally {
        if (!cancelled) setContextReady(true);
      }
    }

    void loadContext();
    return () => {
      cancelled = true;
    };
  }, []);

  async function createObjective(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanTitle = title.trim();
    const cleanOutcome = outcome.trim();
    if (cleanTitle.length < 3) {
      setError("Give the outcome a clear title of at least three characters.");
      return;
    }

    setSubmitting(true);
    setError("");
    try {
      const response = await fetch("/api/objectives", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: cleanTitle,
          description: cleanOutcome || null,
          priority: "normal",
        }),
      });
      if (!response.ok) throw new Error(await getErrorMessage(response));
      const objective = (await response.json()) as CreatedObjective;
      setCreated({ id: objective.id, title: objective.title });
      setTitle("");
      setOutcome("");
      router.refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The outcome could not be recorded.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="surface-card executive-intake-card">
      <div className="surface-card-heading">
        <div>
          <span className="eyebrow">START WITH AN OUTCOME</span>
          <h2>What needs to move forward?</h2>
        </div>
        <span className="status-badge status-success">Workspace governed</span>
      </div>
      <p className="executive-intake-intro">
        Capture the result you need. PENTAGON records it as a workspace objective;
        you can then structure the work, assign responsibility and review decisions.
      </p>

      {created ? (
        <div className="executive-intake-success" role="status">
          <span className="executive-intake-success-icon"><Icon name="check-circle" size={18} /></span>
          <div>
            <strong>Outcome recorded: {created.title}</strong>
            <span>Continue to break it into tasks and manage its progress.</span>
          </div>
          <Link href="/objectives" className="text-link">Open objective <Icon name="arrow-up-right" size={14} /></Link>
        </div>
      ) : contextReady && canCreate ? (
        <form className="executive-intake-form" onSubmit={createObjective}>
          <div className="form-fields">
            <label className="field-grow">
              <span>Outcome title</span>
              <input
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="e.g. Establish a group-wide operating model"
                minLength={3}
                maxLength={240}
                required
              />
            </label>
            <label className="field-grow executive-intake-description">
              <span>What would success look like? <small>Optional</small></span>
              <textarea
                value={outcome}
                onChange={(event) => setOutcome(event.target.value)}
                placeholder="Describe the intended result, constraints or important context."
                rows={3}
                maxLength={10000}
              />
            </label>
            <button className="primary-action" type="submit" disabled={submitting || title.trim().length < 3}>
              <Icon name="plus" size={15} />
              {submitting ? "Recording…" : "Record outcome"}
            </button>
          </div>
          {error ? <div className="inline-error" role="alert">{error}</div> : null}
          <div className="executive-intake-footnote">
            <Icon name="shield-check" size={14} />
            Recording an objective does not authorise execution or assign an agent.
          </div>
        </form>
      ) : contextReady ? (
        <div className="governance-notice executive-intake-readonly">
          <Icon name="lock" size={17} />
          <div>
            <strong>Objective creation is not enabled for this role</strong>
            <span>You can review existing priorities in the Objectives workspace.</span>
          </div>
          <Link href="/objectives" className="text-link">View objectives <Icon name="arrow-up-right" size={14} /></Link>
        </div>
      ) : (
        <div className="module-loading">Verifying workspace permissions…</div>
      )}
    </section>
  );
}
