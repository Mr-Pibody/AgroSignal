/** Écran de connexion — comptes de démonstration sélectionnables. */

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Navigate, useLocation, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { ApiError } from "../api/client";
import { useAuth } from "../auth";
import { IconCheck, IconLeaf, IconShield } from "../components/icons";
import { Notice } from "../components/ui";

const schema = z.object({
  email: z.string().min(1, "Adresse e-mail requise"),
  password: z.string().min(1, "Mot de passe requis"),
});
type FormValues = z.infer<typeof schema>;

const DEMO_PASSWORD = "Demo1234!";
const DEMO_ACCOUNTS = [
  {
    email: "exploitant@demo.agrosignal.local",
    label: "Exploitant",
    detail: "2 exploitations, parcelles et observations",
  },
  {
    email: "conseiller@demo.agrosignal.local",
    label: "Conseiller agricole",
    detail: "Coopérative Zou, alertes à vérifier",
  },
  {
    email: "gestionnaire@demo.agrosignal.local",
    label: "Gestionnaire",
    detail: "Lecture seule, vue globale",
  },
  {
    email: "admin@demo.agrosignal.local",
    label: "Administrateur",
    detail: "Tous droits, suppression",
  },
];

export function LoginPage() {
  const { login, user } = useAuth();
  const location = useLocation();
  const [params] = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: DEMO_ACCOUNTS[0]?.email ?? "", password: DEMO_PASSWORD },
  });

  if (user) {
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from ?? "/"} replace />;
  }

  const onSubmit = async (values: FormValues) => {
    setError(null);
    try {
      await login(values.email.trim(), values.password);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Connexion impossible. Vérifiez que l'API est démarrée.",
      );
    }
  };

  const applyAccount = (email: string) => {
    setValue("email", email);
    setValue("password", DEMO_PASSWORD);
  };

  return (
    <div className="auth-shell">
      <section className="auth-side">
        <div>
          <div className="brand" style={{ padding: 0, marginBottom: 26 }}>
            <IconLeaf size={30} />
            <div>
              <div className="brand-name" style={{ fontSize: "1.25rem" }}>
                AgroSignal
              </div>
              <div className="brand-sub">Aide à la décision agricole</div>
            </div>
          </div>
          <h1>Relier météo, observations de terrain et calendrier cultural.</h1>
          <p>
            Suivez plusieurs parcelles, saisissez vos observations datées et recevez des alertes
            dont la règle, la période et les données sont toujours visibles.
          </p>
          <div className="auth-points">
            <div className="auth-point">
              <IconCheck size={16} />
              <span>Chaque indicateur expose sa formule, sa période et sa source.</span>
            </div>
            <div className="auth-point">
              <IconCheck size={16} />
              <span>Aucun diagnostic automatique, aucune prescription de produit.</span>
            </div>
            <div className="auth-point">
              <IconCheck size={16} />
              <span>Fonctionne hors ligne grâce au cache et à un jeu de démonstration marqué.</span>
            </div>
          </div>
        </div>
        <p style={{ fontSize: "0.76rem", color: "#9dbfac", maxWidth: "44ch" }}>
          Outil de suivi et d'alerte. Les seuils sont indicatifs et doivent être validés
          localement par un professionnel.
        </p>
      </section>

      <section className="auth-form-side">
        <div className="auth-card">
          <h1 style={{ fontSize: "1.4rem", marginBottom: 6 }}>Connexion</h1>
          <p style={{ color: "var(--ink-muted)", fontSize: "0.86rem", marginBottom: 18 }}>
            Accédez au suivi de vos exploitations et de vos parcelles.
          </p>

          {params.get("expired") ? (
            <div style={{ marginBottom: 14 }}>
              <Notice variant="warn">Votre session a expiré. Reconnectez-vous.</Notice>
            </div>
          ) : null}
          {error ? (
            <div style={{ marginBottom: 14 }}>
              <Notice variant="danger">{error}</Notice>
            </div>
          ) : null}

          <form onSubmit={handleSubmit(onSubmit)} noValidate>
            <div className="field">
              <label htmlFor="email">Adresse e-mail</label>
              <input
                id="email"
                type="email"
                autoComplete="username"
                aria-invalid={Boolean(errors.email)}
                {...register("email")}
              />
              {errors.email ? <span className="error">{errors.email.message}</span> : null}
            </div>
            <div className="field">
              <label htmlFor="password">Mot de passe</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                aria-invalid={Boolean(errors.password)}
                {...register("password")}
              />
              {errors.password ? <span className="error">{errors.password.message}</span> : null}
            </div>
            <button type="submit" className="btn btn-primary btn-block" disabled={isSubmitting}>
              {isSubmitting ? "Connexion…" : "Se connecter"}
            </button>
          </form>

          <div className="demo-accounts">
            <span className="label">
              <IconShield size={13} style={{ verticalAlign: "-2px", marginRight: 4 }} />
              Comptes de démonstration (mot de passe&nbsp;: {DEMO_PASSWORD})
            </span>
            {DEMO_ACCOUNTS.map((account) => (
              <button
                key={account.email}
                type="button"
                className="demo-account"
                onClick={() => applyAccount(account.email)}
              >
                <strong>{account.label}</strong> — {account.detail}
              </button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
