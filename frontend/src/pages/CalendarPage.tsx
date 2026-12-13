/** Calendrier cultural : sélection d'une parcelle et affichage des stades. */

import { useState } from "react";
import { Link } from "react-router-dom";
import { useCalendar, usePlots } from "../api/hooks";
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  Notice,
} from "../components/ui";
import { cropLabels, formatDate } from "../lib/format";

export function CalendarPage() {
  const plots = usePlots({ page_size: 100 });
  const [selected, setSelected] = useState<string>("");
  const activeId = selected || plots.data?.items[0]?.id || undefined;
  const calendar = useCalendar(activeId);

  if (plots.isLoading) return <Loading label="Chargement…" />;
  if (plots.isError) return <ErrorState error={plots.error} onRetry={() => void plots.refetch()} />;

  const items = plots.data?.items ?? [];
  if (items.length === 0) {
    return (
      <Card>
        <EmptyState title="Aucune parcelle">Créez une parcelle pour consulter son calendrier.</EmptyState>
      </Card>
    );
  }

  const totalDays = calendar.data?.stages_with_dates.at(-1)?.end_day ?? 1;
  const progress =
    calendar.data?.day_of_cycle !== null && calendar.data?.day_of_cycle !== undefined
      ? Math.min(100, Math.max(0, (calendar.data.day_of_cycle / totalDays) * 100))
      : 0;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Calendrier cultural</h1>
          <p>
            Repères indicatifs par culture et par zone. Ces durées sont des paramètres de
            démonstration : elles doivent être validées localement par un professionnel.
          </p>
        </div>
      </div>

      <div className="split">
        <Card
          title="Stades du cycle"
          actions={
            <select
              aria-label="Choisir une parcelle"
              value={activeId}
              onChange={(event) => setSelected(event.target.value)}
              style={{ width: "auto", maxWidth: 260 }}
            >
              {items.map((plot) => (
                <option key={plot.id} value={plot.id}>
                  {plot.name}
                  {plot.active_cycle
                    ? ` — ${cropLabels[plot.active_cycle.crop_code] ?? plot.active_cycle.crop_code}`
                    : ""}
                </option>
              ))}
            </select>
          }
        >
          {calendar.isLoading ? (
            <Loading />
          ) : calendar.isError ? (
            <EmptyState title="Aucun calendrier défini">
              Aucun profil de calendrier n'existe pour cette culture et cette région. La fiche
              parcelle reste utilisable : ce n'est pas un blocage.
            </EmptyState>
          ) : calendar.data ? (
            <>
              <div style={{ marginBottom: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.8rem" }}>
                  <span>
                    Jour {calendar.data.day_of_cycle} sur {totalDays}
                  </span>
                  <span>
                    Stade : <strong>{calendar.data.current_stage?.label ?? "hors barème"}</strong>
                  </span>
                </div>
                <div className="progress" style={{ marginTop: 6 }}>
                  <span style={{ width: `${progress}%` }} />
                </div>
              </div>

              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Stade</th>
                      <th>Jours</th>
                      <th>Dates indicatives</th>
                      <th>État</th>
                    </tr>
                  </thead>
                  <tbody>
                    {calendar.data.stages_with_dates.map((stage) => (
                      <tr key={stage.code}>
                        <td style={{ fontWeight: stage.is_current ? 650 : 500 }}>{stage.label}</td>
                        <td>
                          J{stage.start_day} → J{stage.end_day}
                        </td>
                        <td>
                          {formatDate(stage.start_date)} → {formatDate(stage.end_date)}
                        </td>
                        <td>
                          {stage.is_current ? (
                            <Badge variant="ok">en cours</Badge>
                          ) : stage.is_past ? (
                            <Badge variant="neutral">passé</Badge>
                          ) : (
                            <Badge variant="neutral">à venir</Badge>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </Card>

        <div className="grid" style={{ gap: 16 }}>
          <Card title="Avertissements">
            <div className="grid" style={{ gap: 10 }}>
              {(calendar.data?.warnings ?? [
                "Calendrier indicatif — à valider localement par un professionnel.",
              ]).map((warning) => (
                <Notice key={warning} variant="warn">
                  {warning}
                </Notice>
              ))}
            </div>
          </Card>
          {calendar.data ? (
            <Card title="Profil utilisé">
              <dl className="kv">
                <dt>Culture</dt>
                <dd>{calendar.data.profile.crop_label}</dd>
                <dt>Zone</dt>
                <dd>{calendar.data.profile.region_code}</dd>
                <dt>Version</dt>
                <dd>{calendar.data.profile.version}</dd>
                <dt>Plantation</dt>
                <dd>{formatDate(calendar.data.planting_date)}</dd>
                <dt>Source</dt>
                <dd>{calendar.data.profile.source_note}</dd>
              </dl>
              <div style={{ marginTop: 12 }}>
                <Link className="btn btn-sm" to={`/parcelles/${activeId}`}>
                  Ouvrir la fiche parcelle
                </Link>
              </div>
            </Card>
          ) : null}
        </div>
      </div>
    </>
  );
}
