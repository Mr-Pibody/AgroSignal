/**
 * Graphique météo — SVG natif (aucune librairie externe, fonctionne hors ligne).
 * Affiche unités, période, source et distinction observation / prévision.
 */

import { useMemo, useState } from "react";
import type { WeatherPoint } from "../api/types";
import { formatNumber, formatShortDate, sourceLabels } from "../lib/format";

const W = 760;
const H = 240;
const PAD = { top: 16, right: 46, bottom: 30, left: 42 };
const INNER_W = W - PAD.left - PAD.right;
const INNER_H = H - PAD.top - PAD.bottom;

export function WeatherChart({ data }: { data: WeatherPoint[] }) {
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);

  const geometry = useMemo(() => {
    if (data.length === 0) return null;
    const maxRain = Math.max(10, ...data.map((d) => d.precipitation_mm ?? 0));
    const temps = data.flatMap((d) => [d.temperature_min, d.temperature_max]);
    const maxTemp = Math.max(...temps.filter((t): t is number => t !== null), 30) + 2;
    const minTemp = Math.min(...temps.filter((t): t is number => t !== null), 20) - 2;
    const span = Math.max(1, maxTemp - minTemp);
    const step = INNER_W / Math.max(1, data.length - 1);
    const barWidth = Math.max(4, (INNER_W / data.length) * 0.52);

    const x = (index: number) => PAD.left + index * step;
    const yTemp = (value: number) => PAD.top + INNER_H - ((value - minTemp) / span) * INNER_H;
    const yRain = (value: number) => PAD.top + INNER_H - (value / maxRain) * (INNER_H * 0.55);

    const line = (key: "temperature_max" | "temperature_min") =>
      data
        .map((point, index) => {
          const value = point[key];
          if (value === null) return null;
          return `${index === 0 ? "M" : "L"}${x(index).toFixed(1)} ${yTemp(value).toFixed(1)}`;
        })
        .filter(Boolean)
        .join(" ");

    return { maxRain, maxTemp, minTemp, step, barWidth, x, yTemp, yRain, line };
  }, [data]);

  if (data.length === 0 || !geometry) {
    return <p className="empty-inline">Aucune donnée météo disponible sur cette période.</p>;
  }

  const { maxRain, step, barWidth, x, yTemp, yRain, line } = geometry;
  const firstForecast = data.findIndex((point) => point.forecast);
  const sources = Array.from(new Set(data.map((point) => sourceLabels[point.source] ?? point.source)));
  const hasSynthetic = data.some((point) => point.is_synthetic);
  const active = hoverIndex !== null ? data[hoverIndex] : null;

  return (
    <div className="chart-wrap">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="chart-svg"
        role="img"
        aria-label="Précipitations et températures journalières, observations puis prévisions"
      >
        {/* Grille horizontale + axe des températures */}
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const y = PAD.top + INNER_H * ratio;
          const value = geometry.maxTemp - ratio * (geometry.maxTemp - geometry.minTemp);
          return (
            <g key={ratio}>
              <line
                x1={PAD.left}
                x2={W - PAD.right}
                y1={y}
                y2={y}
                stroke="#e7e4d9"
                strokeWidth="1"
              />
              <text x={PAD.left - 7} y={y + 3.5} fontSize="9.5" fill="#6b7c72" textAnchor="end">
                {value.toFixed(0)}°C
              </text>
            </g>
          );
        })}

        {/* Zone de prévision */}
        {firstForecast > 0 ? (
          <g>
            <rect
              x={x(firstForecast) - step / 2}
              y={PAD.top}
              width={INNER_W - (x(firstForecast) - PAD.left) + step / 2}
              height={INNER_H}
              fill="#e5eef7"
              opacity="0.55"
            />
            <text
              x={x(firstForecast) + 6}
              y={PAD.top + 11}
              fontSize="9.5"
              fill="#1d4e79"
              fontWeight="600"
            >
              prévision
            </text>
          </g>
        ) : null}

        {/* Précipitations */}
        {data.map((point, index) => {
          const value = point.precipitation_mm ?? 0;
          if (value <= 0) return null;
          const y = yRain(value);
          const height = PAD.top + INNER_H - y;
          return (
            <rect
              key={`r${point.date}`}
              x={x(index) - barWidth / 2}
              y={y}
              width={barWidth}
              height={Math.max(1, height)}
              rx={2}
              fill={point.forecast ? "#8ecae6" : "#4a86bd"}
              opacity={hoverIndex === index ? 1 : 0.82}
            />
          );
        })}

        {/* Courbes de température */}
        <path d={line("temperature_max")} fill="none" stroke="#c9403a" strokeWidth="1.9" />
        <path
          d={line("temperature_min")}
          fill="none"
          stroke="#2d6a4f"
          strokeWidth="1.9"
          strokeDasharray="4 3"
        />

        {/* Points + zones de survol */}
        {data.map((point, index) => (
          <g key={point.date}>
            {point.temperature_max !== null ? (
              <circle cx={x(index)} cy={yTemp(point.temperature_max)} r={2.1} fill="#c9403a" />
            ) : null}
            {point.temperature_min !== null ? (
              <circle cx={x(index)} cy={yTemp(point.temperature_min)} r={2.1} fill="#2d6a4f" />
            ) : null}
            <rect
              x={x(index) - step / 2}
              y={PAD.top}
              width={step}
              height={INNER_H}
              fill="transparent"
              onMouseEnter={() => setHoverIndex(index)}
              onMouseLeave={() => setHoverIndex(null)}
            />
            {index % Math.ceil(data.length / 8) === 0 ? (
              <text
                x={x(index)}
                y={H - 10}
                fontSize="9.5"
                fill="#6b7c72"
                textAnchor="middle"
              >
                {formatShortDate(point.date)}
              </text>
            ) : null}
          </g>
        ))}

        {/* Axe des pluies */}
        <text x={W - PAD.right + 6} y={PAD.top + 10} fontSize="9.5" fill="#4a86bd">
          {maxRain.toFixed(0)} mm
        </text>
      </svg>

      {active ? (
        <div className="chart-meta" aria-live="polite">
          <strong>{formatShortDate(active.date)}</strong> — pluie{" "}
          {formatNumber(active.precipitation_mm, { unit: "mm" })}, Tmax{" "}
          {formatNumber(active.temperature_max, { unit: "°C" })}, Tmin{" "}
          {formatNumber(active.temperature_min, { unit: "°C" })} ·{" "}
          {active.forecast ? "prévision" : "observation"} ·{" "}
          {sourceLabels[active.source] ?? active.source}
        </div>
      ) : null}

      <div className="chart-legend">
        <span className="key">
          <span className="swatch" style={{ background: "#4a86bd" }} />
          Pluie observée (mm)
        </span>
        <span className="key">
          <span className="swatch" style={{ background: "#8ecae6" }} />
          pluie prévue
        </span>
        <span className="key">
          <span className="swatch" style={{ background: "#c9403a" }} />
          T max (°C)
        </span>
        <span className="key">
          <span className="swatch" style={{ background: "#2d6a4f" }} />
          T min (°C)
        </span>
      </div>
      <div className="chart-meta">
        Période affichée : {formatShortDate(data[0]?.date ?? null)} →{" "}
        {formatShortDate(data[data.length - 1]?.date ?? null)} · Source :{" "}
        {sources.join(", ")}
        {hasSynthetic ? " · données synthétiques de démonstration" : ""}
      </div>
    </div>
  );
}
