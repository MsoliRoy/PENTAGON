"use client";

import { useCallback, useEffect, useState } from "react";

type Passkey = {
  id: string;
  credential_id: string;
  name: string;
  created_at: string;
  last_used_at: string | null;
  device_type: string;
  backed_up: boolean;
};

type PublicKeyOptions = {
  challenge: string;
  user?: { id: string; name: string; displayName: string };
  excludeCredentials?: Array<{ id: string; type: "public-key"; transports?: string[] }>;
  allowCredentials?: Array<{ id: string; type: "public-key"; transports?: string[] }>;
  [key: string]: unknown;
};

type CeremonyStart = { challenge_id: string; public_key: PublicKeyOptions };

function decodeBase64Url(value: string): ArrayBuffer {
  const base64 = value.replace(/-/g, "+").replace(/_/g, "/");
  const binary = window.atob(base64 + "=".repeat((4 - (base64.length % 4)) % 4));
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
  return bytes.buffer;
}

function encodeBase64Url(value: ArrayBuffer): string {
  const bytes = new Uint8Array(value);
  let binary = "";
  for (let index = 0; index < bytes.length; index += 1) binary += String.fromCharCode(bytes[index]);
  return window.btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function creationOptions(value: PublicKeyOptions): PublicKeyCredentialCreationOptions {
  if (!value.user) throw new Error("Passkey registration options are incomplete.");
  return {
    ...value,
    challenge: decodeBase64Url(value.challenge),
    user: { ...value.user, id: decodeBase64Url(value.user.id) },
    excludeCredentials: (value.excludeCredentials ?? []).map((item) => ({
      ...item,
      id: decodeBase64Url(item.id),
    })),
  } as PublicKeyCredentialCreationOptions;
}

function requestOptions(value: PublicKeyOptions): PublicKeyCredentialRequestOptions {
  return {
    ...value,
    challenge: decodeBase64Url(value.challenge),
    allowCredentials: (value.allowCredentials ?? []).map((item) => ({
      ...item,
      id: decodeBase64Url(item.id),
    })),
  } as PublicKeyCredentialRequestOptions;
}

function serialiseRegistration(credential: PublicKeyCredential) {
  const response = credential.response as AuthenticatorAttestationResponse;
  return {
    id: credential.id,
    rawId: encodeBase64Url(credential.rawId),
    type: credential.type,
    response: {
      attestationObject: encodeBase64Url(response.attestationObject),
      clientDataJSON: encodeBase64Url(response.clientDataJSON),
      transports: response.getTransports?.() ?? [],
    },
    clientExtensionResults: credential.getClientExtensionResults(),
    authenticatorAttachment: credential.authenticatorAttachment,
  };
}

function serialiseAuthentication(credential: PublicKeyCredential) {
  const response = credential.response as AuthenticatorAssertionResponse;
  return {
    id: credential.id,
    rawId: encodeBase64Url(credential.rawId),
    type: credential.type,
    response: {
      authenticatorData: encodeBase64Url(response.authenticatorData),
      clientDataJSON: encodeBase64Url(response.clientDataJSON),
      signature: encodeBase64Url(response.signature),
      userHandle: response.userHandle ? encodeBase64Url(response.userHandle) : null,
    },
    clientExtensionResults: credential.getClientExtensionResults(),
    authenticatorAttachment: credential.authenticatorAttachment,
  };
}

async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  });
  const payload = (await response.json().catch(() => ({}))) as { detail?: string; message?: string };
  if (!response.ok) throw new Error(payload.detail ?? payload.message ?? "The identity request failed.");
  return payload as T;
}

export function PasskeyManager() {
  const [passkeys, setPasskeys] = useState<Passkey[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [name, setName] = useState("My passkey");
  const [verifiedUntil, setVerifiedUntil] = useState<string | null>(null);
  const [registrationStart, setRegistrationStart] = useState<CeremonyStart | null>(null);
  const [authenticationStart, setAuthenticationStart] = useState<CeremonyStart | null>(null);
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);

  const load = useCallback(async () => {
    try {
      setPasskeys(await api<Passkey[]>("/api/auth/passkeys"));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load passkeys.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function preparePasskeyRegistration() {
    setBusy(true);
    setError("");
    setMessage("");
    setRegistrationStart(null);
    setAuthenticationStart(null);
    try {
      if (!window.PublicKeyCredential || !navigator.credentials?.create) {
        throw new Error("This browser does not support platform passkeys.");
      }
      const password = window.prompt("Confirm your current PENTAGON password to add a passkey.");
      if (!password) return;
      await api("/api/auth/reauth", "POST", { password });
      const start = await api<CeremonyStart>(
        "/api/auth/passkeys/registration/options", "POST", {},
      );
      setRegistrationStart(start);
      setMessage("Registration challenge ready. Select Create passkey to open your device authenticator.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Passkey registration could not be prepared.");
    } finally {
      setBusy(false);
    }
  }

  async function createPasskey() {
    if (!registrationStart || busy) return;
    if (!navigator.credentials?.create) {
      setError("This browser does not support passkeys.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      // Invoke the authenticator immediately in the click handler, before network work.
      const credentialPromise = navigator.credentials.create({
        publicKey: creationOptions(registrationStart.public_key),
      });
      const credential = await credentialPromise;
      if (!(credential instanceof PublicKeyCredential)) throw new Error("The passkey ceremony was cancelled.");
      await api("/api/auth/passkeys/registration/verify", "POST", {
        challenge_id: registrationStart.challenge_id,
        credential: serialiseRegistration(credential),
        name,
      });
      setRegistrationStart(null);
      setMessage("Passkey registered and verified by the server.");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Passkey registration failed.");
      setRegistrationStart(null);
    } finally {
      setBusy(false);
    }
  }

  async function preparePasskeyVerification() {
    setBusy(true);
    setError("");
    setMessage("");
    setRegistrationStart(null);
    setAuthenticationStart(null);
    try {
      if (!navigator.credentials?.get) throw new Error("This browser does not support passkeys.");
      const start = await api<CeremonyStart>(
        "/api/auth/passkeys/authentication/options", "POST", {},
      );
      setAuthenticationStart(start);
      setMessage("Authentication challenge ready. Select Use passkey to verify your device.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Passkey verification could not be prepared.");
    } finally {
      setBusy(false);
    }
  }

  async function usePasskey() {
    if (!authenticationStart || busy) return;
    if (!navigator.credentials?.get) {
      setError("This browser does not support passkeys.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      // Invoke the authenticator immediately in the click handler, before network work.
      const credentialPromise = navigator.credentials.get({
        publicKey: requestOptions(authenticationStart.public_key),
      });
      const credential = await credentialPromise;
      if (!(credential instanceof PublicKeyCredential)) throw new Error("Passkey verification was cancelled.");
      await api("/api/auth/passkeys/authentication/verify", "POST", {
        challenge_id: authenticationStart.challenge_id,
        credential: serialiseAuthentication(credential),
      });
      const until = new Date(Date.now() + 5 * 60 * 1000).toLocaleTimeString();
      setVerifiedUntil(until);
      setAuthenticationStart(null);
      setMessage(`Passkey verified. Sensitive actions are unlocked until approximately ${until}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Passkey verification failed.");
      setAuthenticationStart(null);
    } finally {
      setBusy(false);
    }
  }

  async function generateRecoveryCodes() {
    if (!window.confirm("Generate ten new one-time recovery codes? Any previous unused codes will be revoked.")) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await api<{ codes: string[] }>("/api/auth/recovery-codes", "POST", {});
      setRecoveryCodes(result.codes);
      setMessage("Recovery codes generated. Save them offline now; they cannot be displayed again.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Recovery codes could not be generated.");
    } finally {
      setBusy(false);
    }
  }

  async function useRecoveryCode() {
    const code = window.prompt("Enter one unused PENTAGON recovery code.");
    if (!code) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api("/api/auth/recovery-codes/verify", "POST", { code });
      const until = new Date(Date.now() + 5 * 60 * 1000).toLocaleTimeString();
      setVerifiedUntil(until);
      setMessage(`Recovery code accepted. Sensitive actions are unlocked until approximately ${until}.`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Recovery code verification failed.");
    } finally {
      setBusy(false);
    }
  }

  async function copyRecoveryCodes() {
    if (!recoveryCodes) return;
    try {
      await navigator.clipboard.writeText(recoveryCodes.join("\n"));
      setMessage("Recovery codes copied. Store them in an offline password manager or secure vault.");
    } catch {
      setError("Clipboard access is unavailable. Select and copy the codes manually.");
    }
  }

  async function removePasskey(credentialId: string) {
    if (!window.confirm("Remove this passkey from the current account? Verify a passkey first.")) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api(`/api/auth/passkeys/${encodeURIComponent(credentialId)}`, "DELETE");
      setMessage("Passkey revoked.");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Passkey could not be removed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="surface-card settings-section passkey-manager">
      <div className="surface-card-heading">
        <div><span className="eyebrow">MULTI-FACTOR AUTHENTICATION</span><h2>Passkeys and step-up verification</h2></div>
        <span className="status-badge status-success">Server verified</span>
      </div>
      <p className="passkey-intro">
        Register a device passkey, then verify it before approvals, policy administration and worker credential changes.
        PENTAGON stores the public credential and metadata only.
      </p>
      <div className="passkey-controls">
        <label className="passkey-name">
          <span>Credential label</span>
          <input value={name} maxLength={100} onChange={(event) => setName(event.target.value)} />
        </label>
        <div className="passkey-actions">
          <button type="button" className="primary-action" onClick={() => void preparePasskeyRegistration()} disabled={busy}>
            {busy ? "Working…" : "Add passkey"}
          </button>
          {registrationStart && (
            <button type="button" className="primary-action" onClick={() => void createPasskey()} disabled={busy}>
              Create passkey
            </button>
          )}
          <button type="button" className="secondary-action" onClick={() => void preparePasskeyVerification()} disabled={busy || passkeys.length === 0}>
            Verify passkey
          </button>
          {authenticationStart && (
            <button type="button" className="primary-action" onClick={() => void usePasskey()} disabled={busy}>
              Use passkey
            </button>
          )}
          <button type="button" className="secondary-action" onClick={() => void generateRecoveryCodes()} disabled={busy || passkeys.length === 0}>
            Generate recovery codes
          </button>
          <button type="button" className="secondary-action" onClick={() => void useRecoveryCode()} disabled={busy}>
            Use recovery code
          </button>
        </div>
      </div>
      {verifiedUntil && <p className="passkey-verified">Recent verification recorded. Approximate local expiry: {verifiedUntil}.</p>}
      {error && <p className="passkey-error" role="alert">{error}</p>}
      {message && <p className="passkey-message" role="status">{message}</p>}
      {recoveryCodes && (
        <div className="passkey-recovery-codes">
          <p><strong>One-time recovery codes</strong> — save these now in an offline password manager or secure vault. They are shown only in this session.</p>
          <pre>{recoveryCodes.join("\n")}</pre>
          <div className="passkey-actions">
            <button type="button" className="secondary-action" onClick={() => void copyRecoveryCodes()}>Copy codes</button>
            <button type="button" className="secondary-action" onClick={() => setRecoveryCodes(null)}>Hide codes</button>
          </div>
        </div>
      )}
      <div className="passkey-list">
        {passkeys.length === 0 ? (
          <div className="passkey-empty">No active passkeys registered for this account.</div>
        ) : passkeys.map((item) => (
          <div className="passkey-row" key={item.id}>
            <div className="passkey-symbol">⌘</div>
            <div className="passkey-details">
              <strong>{item.name}</strong>
              <span>{item.device_type.replace(/_/g, " ")} · {item.backed_up ? "Synced credential" : "Device credential"}</span>
              <small>Added {new Date(item.created_at).toLocaleString()} · {item.last_used_at ? `Last used ${new Date(item.last_used_at).toLocaleString()}` : "Not yet used"}</small>
            </div>
            <button type="button" className="secondary-action" onClick={() => void removePasskey(item.credential_id)} disabled={busy}>
              Remove
            </button>
          </div>
        ))}
      </div>
      <p className="passkey-footnote">Sensitive permissions require verification within the last five minutes when production MFA enforcement is enabled. Generate and store recovery codes before device loss. Each recovery code works once.</p>
    </section>
  );
}
