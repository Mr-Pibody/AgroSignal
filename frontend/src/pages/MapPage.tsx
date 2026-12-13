/** Carte : sélection d'une parcelle, légende, liste synchronisée. */

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { usePlots } from "../api/hooks";
import { BeninMap } from "../components/BeninMap";
import {
  Badge,
  Card,
  EmptyState,
  ErrorState,
  Loading,
  Notice,
} from "../components/ui";
import {
  cropLabels,
  formatArea,
  formatCoords,
  formatDate,
  irrigationLabels,
} from "../lib/format";

export function MapPage() {
  const plots = usePlots({ page_size: 100 });
  const navigate = useNavigate();
  const [selected, setSelected] = useState<string | null>(null);

  if (plots.isLoading) return <Loading label="Chargement de la carte…" />;
  if (plots.isError) return <ErrorState error={plots.error} onRetry={() => void plots.refetch()} />;

  const items = plots.data?.items ?? [];
  const selectedPlot = items.find((plot) => plot.id === selected) ?? null;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Carte des parcelles</h1>
          <p>
            Coordonnées WGS84 des parcelles suivies au Bénin. Le fond est schématique (non
            cadastral) : aucune tuile ni service externe n'est requis, la carte fonctionne hors
            ligne.
          </p>
        </div>
      </div>

      <div className="split">
        <Card title={`${items.length} parcelle(s)`} bodyClass="tight">
          {items.length === 0 ? (
            <EmptyState title="Aucune parcelle géolocalisée" />
          ) : (
            <BeninMap plots={items} selectedId={selected} onSelect={(plot) => setSelected(plot.id)} />
          )}
        </Card>

        <div className="grid" style={{ gap: 16 }}>
          {selectedPlot ? (
            <Card
              title="Parcelle sélectionnée"
              actions={
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={() => navigate(`/parcelles/${selectedPlot.id}`)}
                >
                  Ouvrir la fiche
                </button>
              }
            >
              <dl className="kv">
                <dt>Nom</dt>
                <dd>{selectedPlot.name}</dd>
                <dt>Exploitation</dt>
                <dd>{selectedPlot.farm?.name}</dd>
                <dt>Superficie</dt>
                <dd>{formatArea(selectedPlot.area_ha)}</dd>
                <dt>Coordonnées</dt>
                <dd>{formatCoords(selectedPlot.latitude, selectedPlot.longitude)}</dd>
                <dt>Culture</dt>
                <dd>
                  {selectedPlot.active_cycle
                    ? (cropLabels[selectedPlot.active_cycle.crop_code] ??
                      selectedPlot.active_cycle.crop_code)
                    : "aucun cycle"}
                </dd>
                <dt>Plantation</dt>
                <dd>
                  {selectedPlot.active_cycle
                    ? formatDate(selectedPlot.active_cycle.planting_date)
                    : "—"}
                </dd>
                <dt>Irrigation</dt>
                <dd>
                  {selectedPlot.irrigation_type
                    ? irrigationLabels[selectedPlot.irrigation_type]
                    : "non renseignée"}
                </dd>
              </dl>
              {selectedPlot.open_alert_count > 0 ? (
                <div style={{ marginTop: 12 }}>
                  <Notice variant="warn">
                    {selectedPlot.open_alert_count} alerte(s) ouverte(s) sur cette parcelle.
                  </Notice>
                </div>
              ) : null}
            </Card>
          ) : (
            <Card title="Sélection">
              <EmptyState title="Sélectionnez une parcelle sur la carte">
                Cliquez sur un marqueur pour afficher son détail, puis ouvrez sa fiche.
              </EmptyState>
            </Card>
          )}

          <Card title="Liste" bodyClass="tight">
            <div className="table-wrap" style={{ maxHeight: 360, overflowY: "auto" }}>
              <table className="data">
                <thead>
                  <tr>
                    <th>Parcelle</th>
                    <th className="num">Surface</th>
                    <th className="num">Alertes</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((plot) => (
                    <tr
                      key={plot.id}
                      onClick={() => setSelected(plot.id)}
                      style={{ cursor: "pointer" }}
                    >
                      <td>
                        <span style={{ fontWeight: selected === plot.id ? 650 : 500 }}>
                          {plot.name}
                        </span>
                        <div style={{ fontSize: "0.74rem", color: "var(--ink-muted)" }}>
                          {plot.farm?.region}
                        </div>
                      </td>
                      <td className="num">{formatArea(plot.area_ha)}</td>
                      <td className="num">
                        {plot.open_alert_count > 0 ? (
                          <Badge variant="medium">{plot.open_alert_count}</Badge>
                        ) : (
                          "0"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
