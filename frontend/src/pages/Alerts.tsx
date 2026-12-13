/** Centre d'alertes : filtres, historique, règles actives. */

import { useState } from "react";
import { Link } from "react-router-dom";
import { useAlerts, useRules } from "../api/hooks";
import type { AlertStatus, Severity } from "../api/types";
import { AlertCard } from "../components/AlertCard";
import {
  Card,
  EmptyState,
  ErrorState,
  Loading,
  Notice,
  Pagination,
  SeverityBadge,
} from "../components/ui";
import { alertStatusLabels, severityLabels } from "../lib/format";

export function AlertsPage() {
  const [status, setStatus] = useState<AlertStatus | "">("open");
  const [severity, setSeverity] = useState<Severity | "">("");
  const [page, setPage] = useState(1);
  const alerts = useAlerts({ page, page_size: 10, status, severity });
  const rules = useRules();

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Centre d'alertes</h1>
          <p>
            Chaque alerte expose la règle déclenchée, la période, les données utilisées et des
            vérifications possibles. Aucune prescription de produit n'est fournie.
          </p>
        </div>
      </div>

      <div className="split">
        <div>
          <Card bodyClass="tight">
            <div className="filters" style={{ borderRadius: 8 }}>
              <div className="field">
                <label htmlFor="a-status">Statut</label>
                <select
                  id="a-status"
                  value={status}
                  onChange={(event) => {
                    setStatus(event.target.value as AlertStatus | "");
                    setPage(1);
                  }}
                >
                  <option value="">Tous</option>
                  <option value="open">Ouvertes</option>
                  <option value="acknowledged">Acquittées</option>
                  <option value="closed">Clôturées</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="a-sev">Gravité</label>
                <select
                  id="a-sev"
                  value={severity}
                  onChange={(event) => {
                    setSeverity(event.target.value as Severity | "");
                    setPage(1);
                  }}
                >
                  <option value="">Toutes</option>
                  <option value="high">Élevée</option>
                  <option value="medium">Moyenne</option>
                  <option value="low">Faible</option>
                </select>
              </div>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => {
                  setStatus("");
                  setSeverity("");
                  setPage(1);
                }}
              >
                Réinitialiser
              </button>
            </div>

            {alerts.isLoading ? (
              <Loading />
            ) : alerts.isError ? (
              <ErrorState error={alerts.error} onRetry={() => void alerts.refetch()} />
            ) : (alerts.data?.items.length ?? 0) === 0 ? (
              <EmptyState title="Aucune alerte pour ce filtre">
                Modifiez les filtres ou lancez une évaluation depuis une fiche parcelle.
              </EmptyState>
            ) : (
              <>
                <div className="grid" style={{ gap: 12, padding: 16 }}>
                  {(alerts.data?.items ?? []).map((alert) => (
                    <AlertCard key={alert.id} alert={alert} />
                  ))}
                </div>
                <Pagination
                  page={alerts.data?.page ?? 1}
                  pages={alerts.data?.pages ?? 1}
                  total={alerts.data?.total ?? 0}
                  onChange={setPage}
                  label="alertes"
                />
              </>
            )}
          </Card>
        </div>

        <div className="grid" style={{ gap: 16 }}>
          <Card title="Règles actives">
            <Notice variant="info">
              Les seuils sont <strong>indicatifs — à valider localement</strong> par un
              professionnel. Version du jeu de règles : {rules.data?.[0]?.version ?? "1.0.0"}.
            </Notice>
            <div className="table-wrap" style={{ marginTop: 12 }}>
              <table className="data">
                <thead>
                  <tr>
                    <th>Règle</th>
                  </tr>
                </thead>
                <tbody>
                  {(rules.data ?? []).map((rule) => (
                    <tr key={rule.code}>
                      <td>
                        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                          <SeverityBadge severity={rule.severity} />
                          <span style={{ fontWeight: 600 }}>{rule.title}</span>
                        </div>
                        <div
                          style={{
                            fontSize: "0.75rem",
                            color: "var(--ink-muted)",
                            marginTop: 3,
                          }}
                        >
                          <span className="mono">{rule.code}</span> · {rule.formula}
                        </div>
                        <div style={{ fontSize: "0.75rem", color: "var(--ink-muted)" }}>
                          Entrées : {rule.inputs}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Rappel produit">
            <p style={{ fontSize: "0.84rem", color: "var(--ink-soft)" }}>
              AgroSignal est un outil de <strong>suivi et d'alerte</strong>. Il ne pose pas de
              diagnostic de maladie, ne garantit pas de rendement et ne recommande aucun traitement
              ni dosage. Les alertes sont des signaux à vérifier sur le terrain.
            </p>
            <div style={{ marginTop: 10 }}>
              <Link className="btn btn-sm" to="/parcelles">
                Ouvrir une parcelle
              </Link>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}

export { alertStatusLabels, severityLabels };
