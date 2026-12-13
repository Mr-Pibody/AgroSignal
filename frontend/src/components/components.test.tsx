import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "../auth";
import { describe, expect, it } from "vitest";
import type { Alert, WeatherPoint } from "../api/types";
import { AlertCard } from "./AlertCard";
import { WeatherChart } from "./WeatherChart";
import { SeverityBadge, StatusBadge, ToastProvider } from "./ui";

const alert: Alert = {
  id: "a1",
  plot_id: "p1",
  plot_name: "Parcelle Test",
  farm_name: "Ferme Test",
  rule_code: "DRY_SPELL",
  rule_version: "1.0.0",
  severity: "medium",
  status: "open",
  title: "Période sèche : 12 jours sans pluie",
  explanation:
    "La règle DRY_SPELL déclenche lorsque le nombre de jours consécutifs sans pluie atteint 10.",
  evidence_json: { rule: "DRY_SPELL", value_days: 12 },
  suggested_checks: ["Vérifier l'humidité réelle du sol."],
  window_start: "2026-11-22",
  window_end: "2026-12-03",
  created_at: "2026-12-04T06:00:00Z",
  acknowledged_at: null,
  closed_at: null,
  resolution_note: null,
  is_demo: true,
};

const points: WeatherPoint[] = [
  {
    date: "2026-12-01",
    precipitation_mm: 0,
    temperature_min: 22,
    temperature_max: 31,
    humidity_pct: 70,
    wind_speed_kmh: 9,
    forecast: false,
    source: "open_meteo",
    is_synthetic: false,
  },
  {
    date: "2026-12-05",
    precipitation_mm: 12,
    temperature_min: 23,
    temperature_max: 29,
    humidity_pct: 80,
    wind_speed_kmh: 11,
    forecast: true,
    source: "open_meteo",
    is_synthetic: false,
  },
];

describe("composants d'alerte", () => {
  it("affiche la règle, la fenêtre et les vérifications", () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <AuthProvider>
            <ToastProvider>
              <AlertCard alert={alert} />
            </ToastProvider>
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(screen.getByText("Période sèche : 12 jours sans pluie")).toBeInTheDocument();
    expect(screen.getByText(/DRY_SPELL v1\.0\.0/)).toBeInTheDocument();
    expect(screen.getByText("Vérifications possibles")).toBeInTheDocument();
    expect(screen.getByText("Données utilisées (preuve)")).toBeInTheDocument();
    expect(screen.getAllByText("Moyenne").length).toBeGreaterThan(0);
  });

  it("traduit les gravités et statuts", () => {
    render(
      <>
        <SeverityBadge severity="high" />
        <StatusBadge status="acknowledged" />
      </>,
    );
    expect(screen.getByText("Élevée")).toBeInTheDocument();
    expect(screen.getByText("Acquittée")).toBeInTheDocument();
  });
});

describe("graphique météo", () => {
  it("affiche unités, légende et distinction prévision", () => {
    render(<WeatherChart data={points} />);
    expect(screen.getByText("T max (°C)")).toBeInTheDocument();
    expect(screen.getByText("Pluie observée (mm)")).toBeInTheDocument();
    expect(screen.getByText(/Source :/)).toBeInTheDocument();
  });

  it("affiche un message explicite sans donnée", () => {
    render(<WeatherChart data={[]} />);
    expect(screen.getByText(/Aucune donnée météo/)).toBeInTheDocument();
  });
});
