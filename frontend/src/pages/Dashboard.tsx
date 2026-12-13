/** Tableau de bord : indicateurs clés, alertes actives, parcelles, aperçu météo. */

import { Link } from "react-router-dom";
import { useAlerts, useDashboard, useOverview, usePlots } from "../api/hooks";
import { useAuth } from "../auth";
import { BeninMap } from "../components/BeninMap";
import {
  Card,
  EmptyState,
  ErrorState,
  Loading,
  SeverityBadge,
  SkeletonLines,
  Stat,
} from "../components/ui";
import {
  cropLabels,
  formatArea,
  formatDate,
  formatNumber,
  formatRelative,
} from "../lib/format";

export function DashboardPage() {
  const { user } = useAuth();
  const stats = useDashboard();
  const plots = usePlots({ page_size: 100 });
  const alerts = useAlerts({ status: "open", page_size: 5 });
  const firstPlotId = plots.data?.items[0]?.id;
  const overview = useOverview(firstPlotId);

  if (stats.isLoading || plots.isLoading) {
    return <Loading label="Chargement du tableau de bord…" />;
  }
  if (stats.isError) {
    return <ErrorState error={stats.error} onRetry={() => void stats.refetch()} />;
  }

  const data = stats.data;
  const plotItems = plots.data?.items ?? [];
  const alertsWithPlot = (alerts.data?.items ?? []).slice(0, 4);
  const forecast = (overview.data?.weather_daily ?? []).filter((point) => point.forecast).slice(0, 4);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Bonjour {user?.full_name.split(" ")[0]}</h1>
          <p>
            Vue d'ensemble de vos exploitations. Les alertes sont des signaux de suivi à vérifier,
            jamais des diagnostics ni des prescriptions.
          </p>
        </div>
        <div className="page-head-actions">
          <Link className="btn" to="/carte">
            Voir la carte
          </Link>
          <Link className="btn btn-primary" to="/parcelles">
            Gérer les parcelles
          </Link>
        </div>
      </div>

      <div className="grid grid-4" style={{ marginBottom: 16 }}>
        <Stat
          label="Exploitations"
          value={formatNumber(data?.farms)}
          hint={`${formatNumber(data?.plots)} parcelle(s) suivie(s)`}
        />
        <Stat label="Surface totale" value={formatNumber(data?.area_ha, { digits: 1 })} unit="ha" />
        <Stat
          label="Alertes ouvertes"
          value={formatNumber(data?.open_alerts)}
          hint={`dont ${formatNumber(data?.high_severity_alerts)} de gravité élevée`}
          alert={(data?.open_alerts ?? 0) > 0}
        />
        <Stat
          label="Observations (7 jours)"
          value={formatNumber(data?.observations_last_7_days)}
          hint="journal de terrain"
        />
      </div>

      <div className="split">
        <div className="grid" style={{ gap: 16 }}>
          <Card
            title="Alertes à traiter"
            actions={
              <Link className="btn btn-sm btn-ghost" to="/alertes">
                Centre d'alertes
              </Link>
            }
            bodyClass="tight"
          >
            {alerts.isLoading ? (
              <div style={{ padding: 12 }}>
                <SkeletonLines count={3} />
              </div>
            ) : alertsWithPlot.length === 0 ? (
              <EmptyState title="Aucune alerte ouverte">
                Vos parcelles ne déclenchent aucune règle actuellement. Lancez une évaluation
                depuis la fiche d'une parcelle pour actualiser.
              </EmptyState>
            ) : (
              <ul style={{ listStyle: "none", margin: 0, padding: 0 }}>
                {alertsWithPlot.map((alert) => (
                  <li
                    key={alert.id}
                    style={{
                      padding: "12px 6px",
                      borderBottom: "1px solid var(--line-soft)",
                    }}
                  >
                    <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                      <SeverityBadge severity={alert.severity} />
                      <Link to={`/parcelles/${alert.plot_id}`} style={{ fontWeight: 620 }}>
                        {alert.title}
                      </Link>
                    </div>
                    <div className="alert-meta">
                      <span>{alert.plot_name}</span>
                      <span className="mono">{alert.rule_code}</span>
                      <span>{formatRelative(alert.created_at)}</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card
            title="Parcelles"
            actions={
              <Link className="btn btn-sm btn-ghost" to="/parcelles">
                Tout voir
              </Link>
            }
            bodyClass="tight"
          >
            {plotItems.length === 0 ? (
              <EmptyState title="Aucune parcelle">Créez une exploitation puis une parcelle.</EmptyState>
            ) : (
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Parcelle</th>
                      <th>Culture</th>
                      <th className="num">Surface</th>
                      <th>Plantation</th>
                      <th className="num">Alertes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {plotItems.slice(0, 6).map((plot) => (
                      <tr key={plot.id}>
                        <td>
                          <Link to={`/parcelles/${plot.id}`}>{plot.name}</Link>
                          <div style={{ fontSize: "0.75rem", color: "var(--ink-muted)" }}>
                            {plot.farm?.name}
                          </div>
                        </td>
                        <td>
                          {plot.active_cycle
                            ? (cropLabels[plot.active_cycle.crop_code] ?? plot.active_cycle.crop_code)
                            : "—"}
                        </td>
                        <td className="num">{formatArea(plot.area_ha)}</td>
                        <td>
                          {plot.active_cycle ? formatDate(plot.active_cycle.planting_date) : "—"}
                        </td>
                        <td className="num">
                          {plot.open_alert_count > 0 ? (
                            <span className="badge badge-medium">{plot.open_alert_count}</span>
                          ) : (
                            "0"
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>

        <div className="grid" style={{ gap: 16 }}>
          <Card title="Carte des parcelles" bodyClass="tight">
            {plotItems.length === 0 ? (
              <EmptyState title="Aucune parcelle à cartographier" />
            ) : (
              <BeninMap plots={plotItems} height={320} />
            )}
          </Card>

          <Card title="Prochaines fenêtres météo" bodyClass="tight">
            {overview.isLoading ? (
              <SkeletonLines count={4} />
            ) : forecast.length === 0 ? (
              <EmptyState title="Prévisions indisponibles">
                Ouvrez une fiche parcelle pour interroger le fournisseur météo.
              </EmptyState>
            ) : (
              <table className="data">
                <thead>
                  <tr>
                    <th>Jour</th>
                    <th className="num">Pluie</th>
                    <th className="num">T° min</th>
                    <th className="num">T° max</th>
                  </tr>
                </thead>
                <tbody>
                  {forecast.map((point) => (
                    <tr key={point.date}>
                      <td>{formatDate(point.date)}</td>
                      <td className="num">
                        {formatNumber(point.precipitation_mm, { unit: "mm" })}
                      </td>
                      <td className="num">
                        {formatNumber(point.temperature_min, { unit: "°C" })}
                      </td>
                      <td className="num">
                        {formatNumber(point.temperature_max, { unit: "°C" })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {overview.data ? (
              <p className="chart-meta" style={{ padding: "0 6px 8px" }}>
                Source : {overview.data.weather_meta.source}
                {overview.data.weather_meta.degraded ? " · mode dégradé" : ""}
                {overview.data.weather_meta.is_synthetic ? " · données synthétiques" : ""}
              </p>
            ) : null}
          </Card>
        </div>
      </div>
    </>
  );
}
