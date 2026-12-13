/** Fiche parcelle : vue d'ensemble, journal, calendrier, alertes, indicateurs. */

import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { download } from "../api/client";
import {
  useCalendar,
  useObservations,
  useOverview,
  usePlot,
  useRefreshAlerts,
} from "../api/hooks";
import { useAuth } from "../auth";
import { AlertCard } from "../components/AlertCard";
import { ObservationForm } from "../components/ObservationForm";
import { WeatherChart } from "../components/WeatherChart";
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  MetaLine,
  Notice,
  Pagination,
  SeverityBadge,
  SkeletonLines,
  useToast,
} from "../components/ui";
import { IconDownload, IconRefresh } from "../components/icons";
import {
  conditionLabels,
  cropLabels,
  formatArea,
  formatCoords,
  formatDate,
  formatDateTime,
  formatNumber,
  irrigationLabels,
  observationTypeLabels,
  severityLabels,
} from "../lib/format";

type Tab = "apercu" | "journal" | "calendrier" | "alertes";

export function PlotDetailPage() {
  const { plotId = "" } = useParams();
  const { canWrite } = useAuth();
  const toast = useToast();
  const [tab, setTab] = useState<Tab>("apercu");
  const [windowDays, setWindowDays] = useState(14);
  const plot = usePlot(plotId);
  const overview = useOverview(plotId);
  const refresh = useRefreshAlerts(plotId);

  if (plot.isLoading) return <Loading label="Chargement de la parcelle…" />;
  if (plot.isError) return <ErrorState error={plot.error} onRetry={() => void plot.refetch()} />;
  if (!plot.data) return <EmptyState title="Parcelle introuvable" />;

  const data = plot.data;
  const openAlerts = (overview.data?.alerts ?? []).filter((alert) => alert.status === "open");

  const runRefresh = () => {
    refresh.mutate(undefined, {
      onSuccess: (result) =>
        toast(
          `Évaluation terminée : ${result.triggered} alerte(s) sur la fenêtre courante, ${result.total_open} ouverte(s).`,
        ),
      onError: (error) => toast((error as Error).message, "error"),
    });
  };

  const exportFile = async (format: "csv" | "pdf") => {
    try {
      await download(`/reports/plots/${plotId}`, `${data.name}.${format}`, { format });
      toast(`Export ${format.toUpperCase()} généré.`);
    } catch (error) {
      toast((error as Error).message, "error");
    }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
            <h1>{data.name}</h1>
            {data.is_demo ? <Badge variant="warn">démo</Badge> : null}
            {openAlerts.length > 0 ? (
              <Badge variant="medium">{openAlerts.length} alerte(s) ouverte(s)</Badge>
            ) : (
              <Badge variant="ok">aucune alerte ouverte</Badge>
            )}
          </div>
          <p>
            {data.farm?.name} · {data.farm?.region} · {formatArea(data.area_ha)} ·{" "}
            {formatCoords(data.latitude, data.longitude)}
          </p>
        </div>
        <div className="page-head-actions">
          {canWrite ? (
            <button type="button" className="btn" onClick={runRefresh} disabled={refresh.isPending}>
              <IconRefresh size={15} />
              {refresh.isPending ? "Évaluation…" : "Réévaluer les alertes"}
            </button>
          ) : null}
          <button type="button" className="btn" onClick={() => void exportFile("csv")}>
            <IconDownload size={15} />
            CSV
          </button>
          <button type="button" className="btn" onClick={() => void exportFile("pdf")}>
            <IconDownload size={15} />
            PDF
          </button>
        </div>
      </div>

      <div className="tabs" role="tablist" aria-label="Sections de la fiche parcelle">
        {(
          [
            ["apercu", "Vue d'ensemble"],
            ["journal", "Journal de terrain"],
            ["calendrier", "Calendrier cultural"],
            ["alertes", `Alertes (${(overview.data?.alerts ?? []).length})`],
          ] as [Tab, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            className="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "apercu" ? (
        overview.isLoading ? (
          <Loading />
        ) : overview.isError ? (
          <ErrorState error={overview.error} onRetry={() => void overview.refetch()} />
        ) : overview.data ? (
          <div className="split">
            <div className="grid" style={{ gap: 16 }}>
              <Card
                title="Météo observée et prévue"
                actions={
                  <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                    <label htmlFor="win" className="label" style={{ fontSize: "0.75rem" }}>
                      Fenêtre
                    </label>
                    <select
                      id="win"
                      value={windowDays}
                      onChange={(event) => setWindowDays(Number(event.target.value))}
                      style={{ width: "auto" }}
                    >
                      <option value={7}>7 jours</option>
                      <option value={14}>14 jours</option>
                      <option value={30}>30 jours</option>
                    </select>
                  </div>
                }
              >
                <WeatherChart data={overview.data.weather_daily} />
                <MetaLine meta={overview.data.weather_meta} />
                {overview.data.weather_meta.is_synthetic ? (
                  <div style={{ marginTop: 10 }}>
                    <Notice variant="warn">
                      <strong>Données météo synthétiques.</strong>{" "}
                      {overview.data.weather_meta.synthetic_warning}
                    </Notice>
                  </div>
                ) : null}
              </Card>

              <Card title="Indicateurs calculés">
                <div className="table-wrap">
                  <table className="data">
                    <thead>
                      <tr>
                        <th>Indicateur</th>
                        <th className="num">Valeur</th>
                        <th>Période</th>
                        <th className="num">Jours manquants</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.data.indicators.map((indicator) => (
                        <tr key={indicator.code}>
                          <td>
                            <div style={{ fontWeight: 600 }}>{indicator.label}</div>
                            <div
                              style={{
                                fontSize: "0.74rem",
                                color: "var(--ink-muted)",
                                fontFamily: "var(--mono)",
                              }}
                            >
                              {indicator.formula}
                            </div>
                            {indicator.note ? (
                              <div style={{ fontSize: "0.74rem", color: "var(--ink-muted)" }}>
                                {indicator.note}
                              </div>
                            ) : null}
                          </td>
                          <td className="num" style={{ fontWeight: 650 }}>
                            {formatNumber(indicator.value, {
                              digits: Number.isInteger(indicator.value ?? 0) ? 0 : 2,
                              unit: indicator.unit,
                            })}
                          </td>
                          <td style={{ fontSize: "0.8rem" }}>
                            {formatDate(indicator.period.start)} →{" "}
                            {formatDate(indicator.period.end)}
                          </td>
                          <td className="num">{indicator.missing_days}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div style={{ marginTop: 12 }}>
                  <Notice variant="info">
                    <strong>Seuils utilisés :</strong> jour sec ≤{" "}
                    {overview.data.thresholds.dry_day_mm} mm · pluie forte 72 h ≥{" "}
                    {overview.data.thresholds.heavy_rain_72h_mm} mm · chaleur ≥{" "}
                    {overview.data.thresholds.heat_max_c} °C · période sèche ≥{" "}
                    {overview.data.thresholds.dry_spell_days} jours.{" "}
                    {overview.data.thresholds.disclaimer}.
                  </Notice>
                </div>
              </Card>
            </div>

            <div className="grid" style={{ gap: 16 }}>
              <Card title="Parcelle et cycle">
                <dl className="kv">
                  <dt>Exploitation</dt>
                  <dd>{data.farm?.name}</dd>
                  <dt>Région</dt>
                  <dd>
                    {data.farm?.region} ({data.farm?.country_code})
                  </dd>
                  <dt>Superficie</dt>
                  <dd>{formatArea(data.area_ha)}</dd>
                  <dt>Coordonnées</dt>
                  <dd>{formatCoords(data.latitude, data.longitude)}</dd>
                  <dt>Type de sol</dt>
                  <dd>{data.soil_type ?? "non renseigné"}</dd>
                  <dt>Irrigation</dt>
                  <dd>
                    {data.irrigation_type ? irrigationLabels[data.irrigation_type] : "non renseignée"}
                  </dd>
                  <dt>Culture</dt>
                  <dd>
                    {data.active_cycle
                      ? `${cropLabels[data.active_cycle.crop_code] ?? data.active_cycle.crop_code}${data.active_cycle.variety ? ` — ${data.active_cycle.variety}` : ""}`
                      : "aucun cycle actif"}
                  </dd>
                  {data.active_cycle ? (
                    <>
                      <dt>Plantation</dt>
                      <dd>{formatDate(data.active_cycle.planting_date)}</dd>
                      <dt>Récolte prévue</dt>
                      <dd>{formatDate(data.active_cycle.expected_harvest_date)}</dd>
                      <dt>Stade</dt>
                      <dd>{data.active_cycle.growth_stage ?? "non renseigné"}</dd>
                    </>
                  ) : null}
                  <dt>Observations</dt>
                  <dd>
                    {overview.data.observation_count} enregistrée(s)
                    {overview.data.last_observation_at
                      ? ` · dernière ${formatDateTime(overview.data.last_observation_at)}`
                      : ""}
                  </dd>
                </dl>
              </Card>

              <Card
                title="Alertes récentes"
                actions={
                  <button type="button" className="btn btn-sm btn-ghost" onClick={() => setTab("alertes")}>
                    Tout voir
                  </button>
                }
                bodyClass="tight"
              >
                {overview.data.alerts.length === 0 ? (
                  <EmptyState title="Aucune alerte">
                    Les règles n'ont rien déclenché sur la fenêtre courante.
                  </EmptyState>
                ) : (
                  <ul style={{ listStyle: "none", margin: 0, padding: "4px 0" }}>
                    {overview.data.alerts.slice(0, 3).map((alert) => (
                      <li
                        key={alert.id}
                        style={{ padding: "9px 4px", borderBottom: "1px solid var(--line-soft)" }}
                      >
                        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                          <SeverityBadge severity={alert.severity} />
                          <span style={{ fontWeight: 600, fontSize: "0.87rem" }}>{alert.title}</span>
                        </div>
                        <div className="alert-meta">
                          <span className="mono">{alert.rule_code}</span>
                          <span>{formatDate(alert.window_start)}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          </div>
        ) : null
      ) : null}

      {tab === "journal" ? <JournalTab plotId={plotId} canWrite={canWrite} /> : null}
      {tab === "calendrier" ? <CalendarTab plotId={plotId} /> : null}
      {tab === "alertes" ? (
        <div className="grid" style={{ gap: 12 }}>
          {(overview.data?.alerts ?? []).length === 0 ? (
            <Card>
              <EmptyState title="Aucune alerte pour cette parcelle">
                {canWrite
                  ? "Cliquez sur « Réévaluer les alertes » pour appliquer les règles à la fenêtre courante."
                  : "Les règles n'ont rien déclenché sur la fenêtre courante."}
              </EmptyState>
            </Card>
          ) : (
            (overview.data?.alerts ?? []).map((alert) => (
              <AlertCard key={alert.id} alert={alert} showPlot={false} />
            ))
          )}
        </div>
      ) : null}

      {tab === "apercu" ? (
        <div style={{ marginTop: 16 }}>
          <Link to="/parcelles" className="btn btn-sm btn-ghost">
            ← Retour à la liste
          </Link>
        </div>
      ) : null}
    </>
  );
}

function JournalTab({ plotId, canWrite }: { plotId: string; canWrite: boolean }) {
  const [page, setPage] = useState(1);
  const observations = useObservations(plotId, page);

  return (
    <div className="split">
      <Card title="Chronologie" bodyClass="tight">
        {observations.isLoading ? (
          <Loading />
        ) : observations.isError ? (
          <ErrorState error={observations.error} onRetry={() => void observations.refetch()} />
        ) : (observations.data?.items.length ?? 0) === 0 ? (
          <EmptyState title="Aucune observation">
            Le journal est vide : enregistrez une première observation de terrain.
          </EmptyState>
        ) : (
          <>
            <ul className="timeline" style={{ margin: "14px 6px 0 10px" }}>
              {(observations.data?.items ?? []).map((observation) => (
                <li key={observation.id}>
                  <div className="when">{formatDateTime(observation.observed_at)}</div>
                  <div className="what">
                    {observationTypeLabels[observation.observation_type] ??
                      observation.observation_type}
                    {observation.is_demo ? " · démo" : ""}
                  </div>
                  <div className="value">
                    {observation.value_json.numeric !== undefined
                      ? `${formatNumber(observation.value_json.numeric, { digits: 1 })} ${observation.value_json.unit ?? ""}`
                      : null}
                    {observation.value_json.condition
                      ? conditionLabels[observation.value_json.condition] ??
                        observation.value_json.condition
                      : null}
                    {observation.value_json.severity !== undefined
                      ? ` · sévérité ${observation.value_json.severity}/5`
                      : null}
                    {observation.value_json.text ? observation.value_json.text : null}
                  </div>
                  {observation.notes ? <div className="note">{observation.notes}</div> : null}
                  <div className="when" style={{ marginTop: 2 }}>
                    {observation.author?.full_name ?? observation.author?.email ?? "auteur inconnu"}
                  </div>
                </li>
              ))}
            </ul>
            <Pagination
              page={observations.data?.page ?? 1}
              pages={observations.data?.pages ?? 1}
              total={observations.data?.total ?? 0}
              onChange={setPage}
              label="observations"
            />
          </>
        )}
      </Card>

      <Card title="Nouvelle observation">
        {canWrite ? (
          <ObservationForm plotId={plotId} />
        ) : (
          <Notice variant="info">
            Votre rôle « lecteur » permet de consulter le journal mais pas d'ajouter d'observation.
          </Notice>
        )}
      </Card>
    </div>
  );
}

function CalendarTab({ plotId }: { plotId: string }) {
  const calendar = useCalendar(plotId);

  if (calendar.isLoading) return <Loading label="Chargement du calendrier…" />;
  if (calendar.isError) {
    return (
      <Card>
        <EmptyState title="Aucun calendrier cultural">
          Aucun profil de calendrier n'est défini pour cette culture et cette région. Les
          calendriers sont des paramètres de démonstration à valider localement.
        </EmptyState>
      </Card>
    );
  }
  if (!calendar.data) return <SkeletonLines count={5} />;

  const data = calendar.data;

  return (
    <div className="split">
      <Card title={`Calendrier — ${data.profile.crop_label}`}>
        <p style={{ fontSize: "0.86rem", color: "var(--ink-soft)" }}>
          Plantation le {formatDate(data.planting_date)} · jour {data.day_of_cycle} du cycle ·
          stade courant : <strong>{data.current_stage?.label ?? "hors barème"}</strong>
        </p>
        <div className="table-wrap" style={{ marginTop: 12 }}>
          <table className="data">
            <thead>
              <tr>
                <th>Stade</th>
                <th>Jours après plantation</th>
                <th>Dates indicatives</th>
                <th>État</th>
              </tr>
            </thead>
            <tbody>
              {data.stages_with_dates.map((stage) => (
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
      </Card>

      <div className="grid" style={{ gap: 16 }}>
        <Card title="Avertissements">
          <div className="grid" style={{ gap: 10 }}>
            {data.warnings.map((warning) => (
              <Notice key={warning} variant="warn">
                {warning}
              </Notice>
            ))}
          </div>
        </Card>
        <Card title="Source du calendrier">
          <dl className="kv">
            <dt>Profil</dt>
            <dd>
              {data.profile.crop_code} · {data.profile.region_code}
            </dd>
            <dt>Version</dt>
            <dd>{data.profile.version}</dd>
            <dt>Jeu</dt>
            <dd>{data.profile.is_demo ? "démonstration (synthétique)" : "personnalisé"}</dd>
            <dt>Note</dt>
            <dd>{data.profile.source_note}</dd>
            <dt>Seuils</dt>
            <dd>
              {Object.entries(data.profile.thresholds_json)
                .map(([key, value]) => `${key} = ${String(value)}`)
                .join(" · ")}
            </dd>
          </dl>
        </Card>
      </div>
    </div>
  );
}

export { severityLabels };
