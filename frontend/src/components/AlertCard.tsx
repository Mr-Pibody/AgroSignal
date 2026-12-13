/** Carte d'alerte explicable : règle, période, données, actions de vérification. */

import { useState } from "react";
import { Link } from "react-router-dom";
import { useUpdateAlert } from "../api/hooks";
import type { Alert } from "../api/types";
import { formatDate, formatDateTime } from "../lib/format";
import { useAuth } from "../auth";
import { Modal, SeverityBadge, StatusBadge, useToast } from "./ui";
import { IconCheck, IconClose } from "./icons";

export function AlertCard({ alert, showPlot = true }: { alert: Alert; showPlot?: boolean }) {
  const { canWrite } = useAuth();
  const update = useUpdateAlert();
  const toast = useToast();
  const [closing, setClosing] = useState(false);
  const [note, setNote] = useState("");

  const isClosed = alert.status === "closed";

  const acknowledge = () => {
    update.mutate(
      { id: alert.id, status: "acknowledged" },
      {
        onSuccess: () => toast("Alerte acquittée. Elle reste consultable dans l'historique."),
        onError: (error) => toast((error as Error).message, "error"),
      },
    );
  };

  const close = () => {
    if (!note.trim()) {
      toast("Un commentaire est requis pour clôturer une alerte.", "error");
      return;
    }
    update.mutate(
      { id: alert.id, status: "closed", resolution_note: note.trim() },
      {
        onSuccess: () => {
          toast("Alerte clôturée avec commentaire.");
          setClosing(false);
          setNote("");
        },
        onError: (error) => toast((error as Error).message, "error"),
      },
    );
  };

  return (
    <article className={`alert-card sev-${alert.severity} ${isClosed ? "is-closed" : ""}`}>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className="alert-title">{alert.title}</div>
        <div className="alert-meta">
          <SeverityBadge severity={alert.severity} />
          <StatusBadge status={alert.status} />
          <span className="mono" title="Code et version de la règle déclenchée">
            {alert.rule_code} v{alert.rule_version}
          </span>
          <span>
            Fenêtre : {formatDate(alert.window_start)} → {formatDate(alert.window_end)}
          </span>
          <span>Créée {formatDateTime(alert.created_at)}</span>
          {showPlot && alert.plot_name ? (
            <Link to={`/parcelles/${alert.plot_id}`}>
              {alert.plot_name}
              {alert.farm_name ? ` · ${alert.farm_name}` : ""}
            </Link>
          ) : null}
        </div>

        <p className="alert-expl">{alert.explanation}</p>

        {alert.suggested_checks.length > 0 ? (
          <>
            <div className="label" style={{ marginTop: 10 }}>
              Vérifications possibles
            </div>
            <ul className="alert-checks">
              {alert.suggested_checks.map((check) => (
                <li key={check}>{check}</li>
              ))}
            </ul>
          </>
        ) : null}

        <details className="evidence">
          <summary>Données utilisées (preuve)</summary>
          <pre>{JSON.stringify(alert.evidence_json, null, 2)}</pre>
        </details>

        {alert.resolution_note ? (
          <p style={{ marginTop: 10, fontSize: "0.82rem", color: "var(--ink-soft)" }}>
            <strong>Commentaire de clôture :</strong> {alert.resolution_note}
            {alert.closed_at ? ` (${formatDateTime(alert.closed_at)})` : ""}
          </p>
        ) : null}

        {canWrite && !isClosed ? (
          <div className="alert-actions">
            {alert.status === "open" ? (
              <button
                type="button"
                className="btn btn-sm"
                onClick={acknowledge}
                disabled={update.isPending}
              >
                <IconCheck size={14} />
                Acquitter
              </button>
            ) : null}
            <button
              type="button"
              className="btn btn-sm btn-danger"
              onClick={() => setClosing(true)}
              disabled={update.isPending}
            >
              <IconClose size={14} />
              Clôturer
            </button>
            <Link className="btn btn-sm btn-ghost" to={`/parcelles/${alert.plot_id}`}>
              Ouvrir la parcelle
            </Link>
          </div>
        ) : null}
        {!canWrite && !isClosed ? (
          <p style={{ marginTop: 10, fontSize: "0.78rem", color: "var(--ink-muted)" }}>
            Votre rôle « lecteur » permet de consulter les alertes mais pas de les traiter.
          </p>
        ) : null}
      </div>

      {closing ? (
        <Modal
          title="Clôturer l'alerte"
          onClose={() => setClosing(false)}
          footer={
            <>
              <button type="button" className="btn" onClick={() => setClosing(false)}>
                Annuler
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={close}
                disabled={update.isPending}
              >
                Clôturer avec commentaire
              </button>
            </>
          }
        >
          <p style={{ fontSize: "0.86rem", color: "var(--ink-soft)" }}>
            La clôture est définitive pour cette fenêtre temporelle et conserve l'alerte dans
            l'historique. Décrivez la vérification effectuée.
          </p>
          <div className="field">
            <label htmlFor="resolution-note">Commentaire de clôture (obligatoire)</label>
            <textarea
              id="resolution-note"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              placeholder="Ex. : parcelle visitée le 05/12, symptômes limités à 3 plants, aucun traitement appliqué."
            />
          </div>
        </Modal>
      ) : null}
    </article>
  );
}
