"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { Icon } from "@/components/icon";
import type { ActiveContext, Objective, ObjectiveStatus, Task, TaskStatus } from "@/lib/types";

type ApiError = { detail?: string; message?: string };

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as ApiError;
    return body.detail ?? body.message ?? `Request failed (${response.status}).`;
  } catch {
    return `Request failed (${response.status}).`;
  }
}

const objectiveNext: Partial<Record<ObjectiveStatus, ObjectiveStatus>> = {
  draft: "active",
  active: "on_hold",
  on_hold: "active",
};
const taskNext: Partial<Record<TaskStatus, TaskStatus>> = {
  planned: "queued",
  queued: "in_progress",
  in_progress: "completed",
  blocked: "queued",
};

export function ObjectivesWorkspace() {
  const [objectives, setObjectives] = useState<Objective[]>([]);
  const [permissions, setPermissions] = useState<string[]>([]);
  const [tasks, setTasks] = useState<Record<string, Task[]>>({});
  const [expanded, setExpanded] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [taskTitles, setTaskTitles] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const loadObjectives = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/objectives", { cache: "no-store" });
      if (!response.ok) throw new Error(await errorMessage(response));
      setObjectives((await response.json()) as Objective[]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Objectives could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadObjectives();
    void (async () => {
      try {
        const response = await fetch("/api/context", { cache: "no-store" });
        if (!response.ok) return;
        const body = (await response.json()) as { context: ActiveContext | null };
        setPermissions(body.context?.permissions ?? []);
      } catch {
        setPermissions([]);
      }
    })();
  }, [loadObjectives]);

  const canCreateObjective = permissions.includes("objective.create");
  const canPlan = permissions.includes("objective.plan");
  const canAssignTasks = permissions.includes("task.assign");

  async function loadTasks(objectiveId: string) {
    setSaving(`tasks:${objectiveId}`);
    try {
      const response = await fetch(`/api/objectives/${objectiveId}/tasks`, { cache: "no-store" });
      if (!response.ok) throw new Error(await errorMessage(response));
      const items = (await response.json()) as Task[];
      setTasks((current) => ({ ...current, [objectiveId]: items }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Tasks could not be loaded.");
    } finally {
      setSaving("");
    }
  }

  async function createObjective(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (title.trim().length < 3) return;
    setSaving("objective:new");
    setError("");
    try {
      const response = await fetch("/api/objectives", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: title.trim(), description: description.trim() || null, priority: "normal" }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as Objective;
      setObjectives((current) => [created, ...current]);
      setTitle("");
      setDescription("");
      setExpanded(created.id);
      setTasks((current) => ({ ...current, [created.id]: [] }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Objective could not be created.");
    } finally {
      setSaving("");
    }
  }

  async function updateObjective(objective: Objective, status: ObjectiveStatus) {
    setSaving(objective.id);
    setError("");
    try {
      const response = await fetch(`/api/objectives/${objective.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as Objective;
      setObjectives((current) => current.map((item) => item.id === updated.id ? updated : item));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Objective could not be updated.");
    } finally {
      setSaving("");
    }
  }

  async function createTask(objectiveId: string, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const taskTitle = taskTitles[objectiveId]?.trim();
    if (!taskTitle || taskTitle.length < 3) return;
    setSaving(`task:new:${objectiveId}`);
    setError("");
    try {
      const response = await fetch(`/api/objectives/${objectiveId}/tasks`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: taskTitle, priority: "normal" }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const created = (await response.json()) as Task;
      setTasks((current) => ({ ...current, [objectiveId]: [...(current[objectiveId] ?? []), created] }));
      setTaskTitles((current) => ({ ...current, [objectiveId]: "" }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Task could not be created.");
    } finally {
      setSaving("");
    }
  }

  async function updateTask(task: Task, status: TaskStatus) {
    setSaving(task.id);
    setError("");
    try {
      const response = await fetch(`/api/tasks/${task.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      const updated = (await response.json()) as Task;
      setTasks((current) => ({
        ...current,
        [task.objective_id]: (current[task.objective_id] ?? []).map((item) => item.id === updated.id ? updated : item),
      }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Task could not be updated.");
    } finally {
      setSaving("");
    }
  }

  return (
    <div className="workspace-module">
      {canCreateObjective ? <form className="module-create-form" onSubmit={createObjective}>
        <div className="module-form-heading">
          <div><span className="eyebrow">OBJECTIVE INTAKE</span><h2>Define an outcome</h2></div>
          <span className="form-side-note">Workspace-scoped</span>
        </div>
        <div className="form-fields">
          <label className="field-grow"><span>Objective title</span><input value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Establish group intelligence operating model" minLength={3} maxLength={240} required /></label>
          <label className="field-grow"><span>Description <small>Optional</small></span><input value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Describe the intended result" maxLength={10000} /></label>
          <button className="primary-action" type="submit" disabled={saving === "objective:new" || title.trim().length < 3}>
            <Icon name="plus" size={15} /> {saving === "objective:new" ? "Creating…" : "Add objective"}
          </button>
        </div>
      </form> : <div className="governance-notice"><Icon name="lock" size={17} /><div><strong>Read-only objective access</strong><span>Your workspace role can review objectives but cannot create them.</span></div></div>}

      {error ? <div className="inline-error" role="alert">{error}</div> : null}

      <div className="module-list-heading">
        <div><span className="eyebrow">CURRENT WORKSPACE</span><h2>Objectives <span className="count-chip">{objectives.length}</span></h2></div>
        <button className="quiet-action" type="button" onClick={() => void loadObjectives()} disabled={loading}><Icon name="clock" size={14} /> Refresh</button>
      </div>

      {loading ? <div className="module-loading">Loading workspace objectives…</div> : null}
      {!loading && objectives.length === 0 ? (
        <div className="module-empty-state">
          <Icon name="target" size={25} />
          <strong>No objectives recorded</strong>
          <span>Create the first objective for this workspace. No sample or synthetic records are shown.</span>
        </div>
      ) : null}

      <div className="objective-list">
        {objectives.map((objective) => {
          const isExpanded = expanded === objective.id;
          const nextStatus = objectiveNext[objective.status];
          const objectiveTasks = tasks[objective.id] ?? [];
          return (
            <article className="objective-card" key={objective.id}>
              <div className="objective-main">
                <button className="expand-control" type="button" aria-expanded={isExpanded} onClick={() => {
                  if (isExpanded) setExpanded(null);
                  else {
                    setExpanded(objective.id);
                    if (!Object.prototype.hasOwnProperty.call(tasks, objective.id)) void loadTasks(objective.id);
                  }
                }}>
                  <Icon name={isExpanded ? "chevron-down" : "chevron-right"} size={16} />
                </button>
                <div className="objective-copy">
                  <div className="objective-labels"><span className={`state-pill state-${objective.status}`}>{objective.status.replace("_", " ")}</span><span className="priority-label">{objective.priority} priority</span></div>
                  <h3>{objective.title}</h3>
                  {objective.description ? <p>{objective.description}</p> : null}
                  <span className="objective-date">Created {new Date(objective.created_at).toLocaleDateString()}</span>
                </div>
                <div className="objective-actions">
                  {canPlan && nextStatus ? <button className="quiet-action" type="button" onClick={() => void updateObjective(objective, nextStatus)} disabled={saving === objective.id}>{nextStatus === "active" ? "Activate" : nextStatus === "on_hold" ? "Place on hold" : "Resume"}</button> : null}
                  {canPlan && objective.status === "active" ? <button className="quiet-action" type="button" onClick={() => void updateObjective(objective, "completed")} disabled={saving === objective.id}>Complete</button> : null}
                </div>
              </div>

              {isExpanded ? (
                <div className="objective-detail">
                  <div className="task-heading"><div><span className="eyebrow">WORK BREAKDOWN</span><h4>Tasks <span className="count-chip">{objectiveTasks.length}</span></h4></div></div>
                  {saving === `tasks:${objective.id}` ? <div className="module-loading">Loading tasks…</div> : null}
                  {objectiveTasks.map((task) => {
                    const nextTaskStatus = taskNext[task.status];
                    return (
                      <div className="task-row" key={task.id}>
                        <span className={`task-state state-${task.status}`} />
                        <div className="task-copy"><strong>{task.title}</strong><small>{task.status.replace("_", " ")} · {task.priority} priority</small></div>
                        {canAssignTasks && nextTaskStatus ? <button className="quiet-action" type="button" onClick={() => void updateTask(task, nextTaskStatus)} disabled={saving === task.id}>{nextTaskStatus === "completed" ? "Complete" : nextTaskStatus === "in_progress" ? "Start" : "Queue"}</button> : null}
                      </div>
                    );
                  })}
                  {canPlan && objective.status !== "completed" && objective.status !== "cancelled" ? (
                    <form className="task-create-form" onSubmit={(event) => void createTask(objective.id, event)}>
                      <input value={taskTitles[objective.id] ?? ""} onChange={(event) => setTaskTitles((current) => ({ ...current, [objective.id]: event.target.value }))} placeholder="Add a task to this objective" minLength={3} maxLength={240} required />
                      <button className="secondary-action" type="submit" disabled={saving === `task:new:${objective.id}`}>Add task</button>
                    </form>
                  ) : null}
                </div>
              ) : null}
            </article>
          );
        })}
      </div>
    </div>
  );
}
