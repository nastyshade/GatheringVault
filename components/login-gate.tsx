"use client";

import { FormEvent, useEffect, useState } from "react";
import { LockKeyhole, ShieldCheck } from "lucide-react";

export function LoginGate({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<"loading" | "guest" | "ready">("loading");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/auth/me", { credentials: "include" })
      .then((response) => setState(response.ok ? "ready" : "guest"))
      .catch(() => {
        setError("Le serveur GatheringVault est indisponible.");
        setState("guest");
      });
  }, []);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const response = await fetch("/api/auth/login", {
      method: "POST",
      credentials: "include",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        username: form.get("username"),
        password: form.get("password"),
      }),
    }).catch(() => null);

    setBusy(false);
    if (!response?.ok) {
      setError(
        response?.status === 401
          ? "Identifiant ou mot de passe incorrect."
          : "Impossible de joindre le serveur."
      );
      return;
    }
    setState("ready");
  }

  if (state === "loading") {
    return (
      <div className="auth-loading">
        <img src="/mascot.png" alt="" />
        <span>Ouverture du coffre…</span>
      </div>
    );
  }

  if (state === "guest") {
    return (
      <main className="auth-page">
        <section className="auth-card">
          <div className="auth-brand">
            <img src="/mascot.png" alt="Mascotte GatheringVault" />
            <div>
              <strong>Gathering<span>Vault</span></strong>
              <small>VOTRE COLLECTION, BIEN GARDÉE</small>
            </div>
          </div>
          <div className="auth-copy">
            <i><LockKeyhole /></i>
            <p>ACCÈS PRIVÉ</p>
            <h1>Bienvenue dans votre coffre.</h1>
            <span>Connectez-vous pour consulter et enrichir votre collection.</span>
          </div>
          <form onSubmit={login}>
            <label>
              Identifiant
              <input name="username" autoComplete="username" required autoFocus />
            </label>
            <label>
              Mot de passe
              <input name="password" type="password" autoComplete="current-password" required />
            </label>
            {error && <output>{error}</output>}
            <button disabled={busy}>
              <ShieldCheck />
              {busy ? "Ouverture…" : "Ouvrir GatheringVault"}
            </button>
          </form>
          <small className="auth-foot">Connexion chiffrée · Session privée 24 h</small>
        </section>
      </main>
    );
  }

  return children;
}

