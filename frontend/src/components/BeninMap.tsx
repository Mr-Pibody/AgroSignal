/**
 * Carte des parcelles — rendu SVG projeté, sans tuiles externes.
 *
 * Décision (docs/DECISIONS.md) : aucune dépendance à un fournisseur de fond de carte
 * ni à un service payant ; le contour du Bénin est un tracé simplifié embarqué et la
 * projection est linéaire sur l'emprise géographique du pays. Cela garantit un
 * fonctionnement hors ligne et évite toute fuite de coordonnées vers un tiers.
 */

import { useMemo, useState } from "react";
import type { Plot } from "../api/types";
import { formatArea, formatCoords } from "../lib/format";

const LON_MIN = 0.6;
const LON_MAX = 3.9;
const LAT_MIN = 6.0;
const LAT_MAX = 12.6;
const WIDTH = 640;
const HEIGHT = Math.round((WIDTH * (LAT_MAX - LAT_MIN)) / (LON_MAX - LON_MIN));

const scaleX = WIDTH / (LON_MAX - LON_MIN);
const scaleY = HEIGHT / (LAT_MAX - LAT_MIN);

function project(lon: number, lat: number): { x: number; y: number } {
  return { x: (lon - LON_MIN) * scaleX, y: (LAT_MAX - lat) * scaleY };
}

/** Contour simplifié du Bénin (points [lon, lat]) — tracé indicatif, non cadastral. */
const BORDER: [number, number][] = [
  [0.78, 11.0],
  [0.9, 11.45],
  [1.62, 12.42],
  [2.5, 12.35],
  [3.1, 11.9],
  [3.5, 11.4],
  [3.6, 11.0],
  [3.4, 10.0],
  [3.05, 9.5],
  [2.75, 8.5],
  [2.72, 7.8],
  [2.72, 6.75],
  [2.5, 6.4],
  [2.0, 6.25],
  [1.62, 6.25],
  [1.62, 6.6],
  [1.5, 7.0],
  [1.4, 7.8],
  [1.35, 8.5],
  [1.0, 9.0],
  [0.78, 9.5],
];

const CITIES: { name: string; lon: number; lat: number }[] = [
  { name: "Cotonou", lon: 2.42, lat: 6.37 },
  { name: "Porto-Novo", lon: 2.63, lat: 6.5 },
  { name: "Bohicon", lon: 2.07, lat: 7.18 },
  { name: "Parakou", lon: 2.63, lat: 9.34 },
  { name: "Natitingou", lon: 1.38, lat: 10.3 },
];

export function BeninMap({
  plots,
  selectedId,
  onSelect,
  height = 460,
}: {
  plots: Plot[];
  selectedId?: string | null;
  onSelect?: (plot: Plot) => void;
  height?: number;
}) {
  const [hovered, setHovered] = useState<Plot | null>(null);

  const borderPath = useMemo(
    () =>
      BORDER.map(([lon, lat], index) => {
        const { x, y } = project(lon, lat);
        return `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
      }).join(" ") + " Z",
    [],
  );

  const active = hovered ?? plots.find((plot) => plot.id === selectedId) ?? null;
  const activePoint = active ? project(active.longitude, active.latitude) : null;

  return (
    <div className="map-frame" style={{ minHeight: height }}>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Carte de ${plots.length} parcelle(s) au Bénin`}
        style={{ width: "100%", display: "block" }}
      >
        <defs>
          <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
            <path d="M40 0H0v40" fill="none" stroke="#cfdccf" strokeWidth="0.6" />
          </pattern>
        </defs>
        <rect width={WIDTH} height={HEIGHT} fill="url(#grid)" />
        <path
          d={borderPath}
          fill="#dcebdc"
          stroke="#8fae96"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />

        {CITIES.map((city) => {
          const { x, y } = project(city.lon, city.lat);
          return (
            <g key={city.name}>
              <circle cx={x} cy={y} r={2.6} fill="#6b7c72" />
              <text x={x + 5} y={y + 3.5} fontSize="10" fill="#4b5b51" fontFamily="inherit">
                {city.name}
              </text>
            </g>
          );
        })}

        {plots.map((plot) => {
          const { x, y } = project(plot.longitude, plot.latitude);
          const alerts = plot.open_alert_count;
          const fill = alerts > 0 ? "#c9403a" : selectedId === plot.id ? "#1b4332" : "#2d6a4f";
          const radius = Math.max(5, Math.min(11, 4 + Math.sqrt(plot.area_ha) * 2.2));
          return (
            <g
              key={plot.id}
              className="map-marker"
              onMouseEnter={() => setHovered(plot)}
              onMouseLeave={() => setHovered(null)}
              onClick={() => onSelect?.(plot)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onSelect?.(plot);
                }
              }}
              tabIndex={0}
              role="button"
              aria-label={`${plot.name}, ${formatArea(plot.area_ha)}, ${alerts} alerte(s) ouverte(s)`}
            >
              <circle cx={x} cy={y} r={radius + 5} fill={fill} opacity={0.16} />
              <circle
                cx={x}
                cy={y}
                r={radius}
                fill={fill}
                stroke="#fff"
                strokeWidth={selectedId === plot.id ? 2.4 : 1.4}
              />
              {alerts > 0 ? (
                <text
                  x={x}
                  y={y + 3.4}
                  fontSize="9.5"
                  fontWeight="700"
                  fill="#fff"
                  textAnchor="middle"
                >
                  {alerts}
                </text>
              ) : null}
            </g>
          );
        })}

        {active && activePoint ? (
          <g pointerEvents="none">
            <rect
              x={Math.min(Math.max(activePoint.x - 82, 4), WIDTH - 168)}
              y={Math.max(activePoint.y - 56, 4)}
              width={164}
              height={46}
              rx={6}
              fill="#fff"
              stroke="#d8d5c8"
            />
            <text
              x={Math.min(Math.max(activePoint.x - 74, 12), WIDTH - 160)}
              y={Math.max(activePoint.y - 39, 21)}
              fontSize="11"
              fontWeight="650"
              fill="#17241c"
            >
              {active.name}
            </text>
            <text
              x={Math.min(Math.max(activePoint.x - 74, 12), WIDTH - 160)}
              y={Math.max(activePoint.y - 24, 36)}
              fontSize="9.5"
              fill="#46564c"
            >
              {formatArea(active.area_ha)} · {formatCoords(active.latitude, active.longitude)}
            </text>
          </g>
        ) : null}
      </svg>

      <div className="map-legend" aria-hidden="true">
        <div className="row">
          <span
            style={{ width: 11, height: 11, borderRadius: "50%", background: "#2d6a4f" }}
          />
          Parcelle suivie
        </div>
        <div className="row">
          <span
            style={{ width: 11, height: 11, borderRadius: "50%", background: "#c9403a" }}
          />
          Alertes ouvertes
        </div>
        <div className="row">
          <span
            style={{
              width: 11,
              height: 11,
              borderRadius: "50%",
              border: "2px solid #1b4332",
              background: "#fff",
            }}
          />
          Sélection
        </div>
      </div>
      <div className="map-note">Fond schématique — non cadastral · WGS84</div>
    </div>
  );
}
