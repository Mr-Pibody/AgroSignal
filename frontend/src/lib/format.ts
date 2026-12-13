/** Formats d'affichage : dates, nombres, surfaces, coordonnées (conventions documentées). */

import type { AlertStatus, Severity } from "../api/types";

export const DISPLAY_TIMEZONE = "Africa/Porto-Novo";

const dateFmt = new Intl.DateTimeFormat("fr-FR", {
  timeZone: DISPLAY_TIMEZONE,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});
const dateTimeFmt = new Intl.DateTimeFormat("fr-FR", {
  timeZone: DISPLAY_TIMEZONE,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});
const shortDateFmt = new Intl.DateTimeFormat("fr-FR", {
  timeZone: DISPLAY_TIMEZONE,
  day: "2-digit",
  month: "short",
});
const longDateFmt = new Intl.DateTimeFormat("fr-FR", {
  timeZone: DISPLAY_TIMEZONE,
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
});

/** Les valeurs de l'API sont en UTC ; elles sont affichées dans le fuseau local configuré. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return dateFmt.format(new Date(iso));
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return dateTimeFmt.format(new Date(iso));
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const value = iso.length === 10 ? `${iso}T12:00:00Z` : iso;
  return shortDateFmt.format(new Date(value));
}

export function formatLongDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const value = iso.length === 10 ? `${iso}T12:00:00Z` : iso;
  return longDateFmt.format(new Date(value));
}

export function formatNumber(
  value: number | null | undefined,
  options: { digits?: number; unit?: string } = {},
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  const digits = options.digits ?? (Number.isInteger(value) ? 0 : 1);
  const formatted = new Intl.NumberFormat("fr-FR", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
  return options.unit ? `${formatted} ${options.unit}` : formatted;
}

export function formatArea(ha: number | null | undefined): string {
  if (ha === null || ha === undefined) return "—";
  return `${formatNumber(ha, { digits: 2 })} ha`;
}

export function formatCoords(lat: number, lon: number): string {
  const latDir = lat >= 0 ? "N" : "S";
  const lonDir = lon >= 0 ? "E" : "W";
  return `${formatNumber(Math.abs(lat), { digits: 4 })}° ${latDir}, ${formatNumber(Math.abs(lon), { digits: 4 })}° ${lonDir}`;
}

export function formatRelative(iso: string | null | undefined): string {
  if (!iso) return "—";
  const diffMs = Date.now() - new Date(iso).getTime();
  const minutes = Math.round(diffMs / 60000);
  if (minutes < 1) return "à l'instant";
  if (minutes < 60) return `il y a ${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `il y a ${hours} h`;
  const days = Math.round(hours / 24);
  if (days < 31) return `il y a ${days} j`;
  return formatDate(iso);
}

export const severityLabels: Record<Severity, string> = {
  low: "Faible",
  medium: "Moyenne",
  high: "Élevée",
};

export const alertStatusLabels: Record<AlertStatus, string> = {
  open: "Ouverte",
  acknowledged: "Acquittée",
  closed: "Clôturée",
};

export const irrigationLabels: Record<string, string> = {
  rain_fed: "Pluvial",
  drip: "Goutte-à-goutte",
  furrow: "Gravitaire",
  sprinkler: "Aspersion",
  manual: "Manuel",
};

export const cropLabels: Record<string, string> = {
  maize: "Maïs",
  tomato: "Tomate",
  rice: "Riz",
  pepper: "Piment",
  soybean: "Soja",
  cotton: "Coton",
};

export const observationTypeLabels: Record<string, string> = {
  crop_condition: "État de culture",
  soil_moisture: "Humidité du sol",
  rainfall: "Pluviométrie observée",
  pest_symptom: "Ravageur / symptôme",
  irrigation: "Irrigation",
  field_work: "Travaux",
  other: "Autre",
};

export const conditionLabels: Record<string, string> = {
  good: "Bon",
  fair: "Moyen",
  bad: "Dégradé",
  critical: "Critique",
};

export const sourceLabels: Record<string, string> = {
  open_meteo: "Open-Meteo",
  demo_dataset: "Jeu de démonstration",
  manual: "Saisie manuelle",
};
