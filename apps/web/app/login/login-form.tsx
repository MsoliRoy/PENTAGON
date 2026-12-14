"use client";

import { FormEvent, useState } from "react";

export function LoginForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");

    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = (await response.json()) as { message?: string };
      if (!response.ok) {
        setError(body.message ?? "Unable to sign in.");
        return;
      }
      window.location.assign("/overview");
    } catch {
      setError("The command environment could not be reached. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-card">
      <span className="eyebrow">SECURE SIGN IN</span>
      <h2>Welcome back.</h2>
      <p className="login-intro">Enter your authorised credentials to access your executive workspace.</p>
      <form onSubmit={submit} className="login-fields">
        <label htmlFor="email">Email address</label>
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="name@organisation.com"
          maxLength={320}
          required
        />
        <div className="password-label">
          <label htmlFor="password">Password</label>
          <span>Protected session</span>
        </div>
        <input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          placeholder="Enter your password"
          maxLength={1024}
          required
        />
        {error ? <div className="form-error" role="alert">{error}</div> : null}
        <button className="primary-button login-submit" type="submit" disabled={busy}>
          {busy ? "Verifying credentials…" : "Enter PENTAGON"}
          <span aria-hidden="true">→</span>
        </button>
      </form>
      <div className="login-security-note">
        <span className="security-dot" />
        <span>Your access token remains in a server-managed, HTTP-only session.</span>
      </div>
    </div>
  );
}
