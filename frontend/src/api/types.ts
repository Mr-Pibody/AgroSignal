/** Types du contrat API — miroir des schémas Pydantic de /api/v1. */

export type Role = "admin" | "operator" | "reader";
export type Severity = "low" | "medium" | "high";
export type AlertStatus = "open" | "acknowledged" | "closed";
export type IrrigationType = "rain_fed" | "drip" | "furrow" | "sprinkler" | "manual";
export type ObservationType =
  | "crop_condition"
  | "soil_moisture"
  | "rainfall"
  | "pest_symptom"
  | "irrigation"
  | "field_work"
  | "other";

export interface ApiErrorBody {
  code: string;
  message: string;
  details: { field?: string | null; message: string; type?: string | null }[];
  request_id: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  is_demo: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  pages: number;
}

export interface Farm {
  id: string;
  name: string;
  region: string;
  country_code: string;
  owner_id: string;
  is_demo: boolean;
  created_at: string;
  plot_count: number;
}

export interface CropCycle {
  id: string;
  plot_id: string;
  crop_code: string;
  variety: string | null;
  planting_date: string;
  expected_harvest_date: string | null;
  growth_stage: string | null;
  status: "active" | "harvested" | "abandoned";
  calendar_profile_id: string | null;
  is_demo: boolean;
}

export interface Plot {
  id: string;
  farm_id: string;
  name: string;
  area_ha: number;
  latitude: number;
  longitude: number;
  soil_type: string | null;
  irrigation_type: IrrigationType | null;
  active_cycle_id: string | null;
  is_demo: boolean;
  created_at: string;
  farm: FarmSummary | null;
  active_cycle: CropCycle | null;
  open_alert_count: number;
  last_observation_at?: string | null;
}

export interface FarmSummary {
  id: string;
  name: string;
  region: string;
  country_code: string;
}

export interface Meta {
  source: string;
  fetched_at: string | null;
  cached: boolean;
  degraded: boolean;
  degraded_reason: string | null;
  is_synthetic: boolean;
  attribution: string | null;
  synthetic_warning: string | null;
}

export interface WeatherPoint {
  date: string;
  precipitation_mm: number | null;
  temperature_min: number | null;
  temperature_max: number | null;
  humidity_pct: number | null;
  wind_speed_kmh: number | null;
  forecast: boolean;
  source: string;
  is_synthetic: boolean;
}

export interface Indicator {
  code: string;
  label: string;
  value: number | null;
  unit: string;
  formula: string;
  period: { start: string; end: string };
  source: string;
  is_synthetic: boolean;
  sample_days: number;
  missing_days: number;
  missing_dates: string[];
  note: string | null;
}

export interface Thresholds {
  dry_day_mm: number;
  heavy_rain_72h_mm: number;
  heat_max_c: number;
  cold_min_c: number;
  dry_spell_days: number;
  low_soil_moisture_pct: number;
  reference_rain_mm: number;
  disclaimer: string;
}

export interface IndicatorResponse {
  plot_id: string;
  period: { start: string; end: string };
  forecast_period: { start: string; end: string };
  meta: Meta;
  thresholds: Thresholds;
  indicators: Indicator[];
}

export interface Observation {
  id: string;
  plot_id: string;
  crop_cycle_id: string | null;
  observed_at: string;
  observation_type: ObservationType;
  value_json: {
    numeric?: number;
    unit?: string;
    text?: string;
    condition?: string;
    severity?: number;
  };
  notes: string | null;
  photo_key: string | null;
  is_demo: boolean;
  created_at: string;
  author: { id: string; email: string; full_name: string } | null;
}

export interface Alert {
  id: string;
  plot_id: string;
  plot_name: string | null;
  farm_name: string | null;
  rule_code: string;
  rule_version: string;
  severity: Severity;
  status: AlertStatus;
  title: string;
  explanation: string;
  evidence_json: Record<string, unknown>;
  suggested_checks: string[];
  window_start: string;
  window_end: string;
  created_at: string;
  acknowledged_at: string | null;
  closed_at: string | null;
  resolution_note: string | null;
  is_demo: boolean;
}

export interface CalendarStage {
  code: string;
  label: string;
  start_day: number;
  end_day: number;
  start_date: string;
  end_date: string;
  is_current: boolean;
  is_past: boolean;
}

export interface PlotCalendar {
  profile: {
    id: string;
    crop_code: string;
    crop_label: string;
    region_code: string;
    stages_json: { code: string; label: string; start_day: number; end_day: number }[];
    thresholds_json: Record<string, unknown>;
    source_note: string;
    version: string;
    is_demo: boolean;
  };
  planting_date: string | null;
  current_stage: CalendarStage | null;
  day_of_cycle: number | null;
  stages_with_dates: CalendarStage[];
  warnings: string[];
}

export interface PlotOverview {
  plot: Plot;
  cycle: CropCycle | null;
  calendar: PlotCalendar | null;
  weather_meta: Meta;
  weather_daily: WeatherPoint[];
  indicators: Indicator[];
  thresholds: Thresholds;
  alerts: Alert[];
  observation_count: number;
  last_observation_at: string | null;
}

export interface DashboardStats {
  farms: number;
  plots: number;
  area_ha: number;
  open_alerts: number;
  high_severity_alerts: number;
  observations_last_7_days: number;
  demo_data: boolean;
}

export interface RuleInfo {
  code: string;
  version: string;
  severity: Severity;
  title: string;
  formula: string;
  inputs: string;
}

export interface EnumOption {
  value: string;
  label: string;
}

export interface Enums {
  observation_types: EnumOption[];
  irrigation_types: EnumOption[];
  alert_statuses: EnumOption[];
  severities: EnumOption[];
  crops: { code: string; label: string }[];
  regions: string[];
  rules: RuleInfo[];
  rule_set_version: string;
  app_version: string;
}

export interface ImportResult {
  total_lines: number;
  created: number;
  errors: number;
  rows: { line: number; status: "created" | "error"; message: string | null; plot_id: string | null }[];
}

export interface AlertRefreshResult {
  plot_id: string;
  evaluated_at: string;
  triggered: number;
  total_open: number;
  alerts: Alert[];
}
