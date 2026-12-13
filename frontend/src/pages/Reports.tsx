/** Rapports : comparaison de parcelles, filtres, exports CSV/PDF. */

import { useState } from "react";
import { Link } from "react-router-dom";
import { download } from "../api/client";
import { usePlot, usePlots } from "../api/hooks";
import { useAuth } from "../auth";
import { WeatherChart } from "../components/WeatherChart";
import { useOverview } from "../api/hooks";
import {
  Card,
  EmptyState,
  ErrorState,
  Loading,
  MetaLine,
  Notice,
  useToast,
} from "../components/ui";
import { IconDownload } from "../components/icons";
import {
  cropLabels,
  formatArea,
  formatDate,
  formatNumber,
  formatRelative,
} from "../lib/format";

export function ReportsPage() {
  const { canWrite } = useAuth();
  const toast = useToast();
  const [crop, setCrop] = useState("");
  const [period, setPeriod] = useState("30");
  const [selected, setSelected] = useState<string | null>(null);
  const plots = usePlots({ page_size: 100, crop_code: crop || undefined });
  const plot = usePlot(selected ?? undefined);
  const overview = useOverview(selected ?? undefined, Number(period));

  const items = plots.data?.items ?? [];
  const compared = items.slice(0, 12);

  const exportPlot = async (plotId: string, name: string, format: "csv" | "pdf") => {
    try {
      await download(`/reports/plots/${plotId}`, `${name}.${format}`, { format });
      toast(`Export ${format.toUpperCase()} généré pour ${name}.`);
    } catch (error) {
      toast((error as Error).message, "error");
    }
  };

  const exportAlerts = async () => {
    try {
      await download("/reports/alerts", "alertes-agrosignal.csv");
      toast("Export des alertes généré.");
    } catch (error) {
      toast((error as Error).message, "error");
    }
  };

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Rapports et exports</h1>
          <p>
            Comparez les parcelles, consultez les indicateurs et exportez le journal de terrain
            (CSV) ou un rapport lisible (PDF). Les exports portent la source des données et la
            mention « données de démonstration » lorsqu'elle s'applique.
          </p>
        </div>
        <div className="page-head-actions">
          <button type="button" className="btn" onClick={() => void exportAlerts()}>
            <IconDownload size={15} />
            Alertes (CSV)
          </button>
        </div>
      </div>

      <Card bodyClass="tight" className="card">
        <div className="filters" style={{ borderRadius: 8 }}>
          <div className="field">
            <label htmlFor="r-crop">Culture</label>
            <select id="r-crop" value={crop} onChange={(event) => setCrop(event.target.value)}>
              <option value="">Toutes</option>
              <option value="maize">Maïs</option>
              <option value="rice">Riz</option>
              <option value="tomato">Tomate</option>
              <option value="cotton">Coton</option>
              <option value="pepper">Piment</option>
              <option value="soybean">Soja</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="r-period">Période d'analyse</label>
            <select id="r-period" value={period} onChange={(event) => setPeriod(event.target.value)}>
              <option value="7">7 jours</option>
              <option value="14">14 jours</option>
              <option value="30">30 jours</option>
            </select>
          </div>
          <span className="hint" style={{ marginBottom: 8 }}>
              La période s'applique aux indicateurs de l'aperçu (fenêtre transmise à l'API, 3 à 60
              jours). Le tableau de comparaison n'affiche que des données de référence.
          </span>
        </div>

        {plots.isLoading ? (
          <Loading />
        ) : plots.isError ? (
          <ErrorState error={plots.error} onRetry={() => void plots.refetch()} />
        ) : compared.length === 0 ? (
          <EmptyState title="Aucune parcelle à comparer" />
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Parcelle</th>
                  <th>Culture</th>
                  <th className="num">Surface</th>
                  <th>Plantation</th>
                  <th>Dernière observation</th>
                  <th className="num">Alertes</th>
                  <th>Exports</th>
                </tr>
              </thead>
              <tbody>
                {compared.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        style={{ padding: 0, fontWeight: 600 }}
                        onClick={() => setSelected(item.id)}
                      >
                        {item.name}
                      </button>
                      <div style={{ fontSize: "0.74rem", color: "var(--ink-muted)" }}>
                        {item.farm?.name}
                      </div>
                    </td>
                    <td>
                      {item.active_cycle
                        ? (cropLabels[item.active_cycle.crop_code] ?? item.active_cycle.crop_code)
                        : "—"}
                    </td>
                    <td className="num">{formatArea(item.area_ha)}</td>
                    <td>{item.active_cycle ? formatDate(item.active_cycle.planting_date) : "—"}</td>
                    <td>—</td>
                    <td className="num">{formatNumber(item.open_alert_count)}</td>
                    <td>
                      <div style={{ display: "flex", gap: 5 }}>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => void exportPlot(item.id, item.name, "csv")}
                        >
                          CSV
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => void exportPlot(item.id, item.name, "pdf")}
                        >
                          PDF
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {selected ? (
        <div style={{ marginTop: 16 }}>
          {overview.isLoading || plot.isLoading ? (
            <Loading label="Calcul du rapport…" />
          ) : overview.isError ? (
            <ErrorState error={overview.error} />
          ) : overview.data ? (
            <div className="split">
              <Card title={`Aperçu — ${plot.data?.name ?? ""}`}>
                <WeatherChart data={overview.data.weather_daily} />
                <MetaLine meta={overview.data.weather_meta} />
                <div style={{ marginTop: 14 }}>
                  <table className="data">
                    <thead>
                      <tr>
                        <th>Indicateur</th>
                        <th className="num">Valeur</th>
                        <th className="num">Manquants</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.data.indicators.map((indicator) => (
                        <tr key={indicator.code}>
                          <td>{indicator.label}</td>
                          <td className="num">
                            {formatNumber(indicator.value, {
                              digits: Number.isInteger(indicator.value ?? 0) ? 0 : 2,
                              unit: indicator.unit,
                            })}
                          </td>
                          <td className="num">{indicator.missing_days}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>

              <div className="grid" style={{ gap: 16 }}>
                <Card title="Exports de la parcelle">
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() =>
                        void exportPlot(
                          overview.data!.plot.id,
                          overview.data!.plot.name,
                          "csv",
                        )
                      }
                    >
                      <IconDownload size={15} />
                      Journal CSV
                    </button>
                    <button
                      type="button"
                      className="btn"
                      onClick={() =>
                        void exportPlot(
                          overview.data!.plot.id,
                          overview.data!.plot.name,
                          "pdf",
                        )
                      }
                    >
                      <IconDownload size={15} />
                      Rapport PDF
                    </button>
                    <Link className="btn btn-ghost" to={`/parcelles/${overview.data.plot.id}`}>
                      Ouvrir la fiche
                    </Link>
                  </div>
                  <p className="chart-meta" style={{ marginTop: 10 }}>
                    Dernière observation :{" "}
                    {formatRelative(overview.data.last_observation_at)} ·{" "}
                    {overview.data.observation_count} entrée(s) au journal.
                  </p>
                </Card>
                <Card title="Bon à savoir">
                  <Notice variant="info">
                    Le CSV utilise le séparateur « ; » (compatible tableur français), un encodage
                    UTF-8 avec BOM et des dates en UTC. Le PDF reprend l'identité de la parcelle, les
                    indicateurs avec leurs formules, les alertes et le journal.
                  </Notice>
                  {!canWrite ? (
                    <p className="hint" style={{ marginTop: 10 }}>
                      Les exports sont disponibles en lecture seule pour tous les rôles.
                    </p>
                  ) : null}
                </Card>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </>
  );
}
