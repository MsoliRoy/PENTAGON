export interface User {
  id: string;
  email: string;
  display_name: string;
}

export interface Organisation {
  id: string;
  kind: string;
  legal_name: string;
  slug: string;
}

export interface Workspace {
  id: string;
  organisation_id: string;
  name: string;
  slug: string;
  workspace_type: string;
}

export interface ActiveContext {
  user_id: string;
  organisation_id: string;
  workspace_id: string;
  organisation_role: string;
  workspace_role: string;
  permissions: string[];
}

export interface SessionPayload {
  user: User;
  organisations: Organisation[];
}
