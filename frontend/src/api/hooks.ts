/** Hooks TanStack Query — état serveur centralisé. */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "./client";
import type {
  Alert,
  AlertRefreshResult,
  AlertStatus,
  DashboardStats,
  Enums,
  Farm,
  ImportResult,
  IndicatorResponse,
  Observation,
  Page,
  Plot,
  PlotCalendar,
  PlotOverview,
  RuleInfo,
  User,
} from "./types";

const keys = {
  me: ["me"] as const,
  dashboard: ["dashboard"] as const,
  farms: (page: number, search: string) => ["farms", page, search] as const,
  plots: <T,>(params: T) => ["plots", params] as const,
  plot: (id: string) => ["plot", id] as const,
  overview: (id: string) => ["overview", id] as const,
  indicators: (id: string, days: number) => ["indicators", id, days] as const,
  observations: (id: string, params: Record<string, unknown>) =>
    ["observations", id, params] as const,
  alerts: <T,>(params: T) => ["alerts", params] as const,
  calendar: (id: string) => ["calendar", id] as const,
  enums: ["enums"] as const,
  rules: ["rules"] as const,
};

export function useMe(enabled: boolean) {
  return useQuery({
    queryKey: keys.me,
    queryFn: () => request<User>("/auth/me"),
    enabled,
    retry: false,
  });
}

export function useDashboard() {
  return useQuery({
    queryKey: keys.dashboard,
    queryFn: () => request<DashboardStats>("/meta/dashboard"),
  });
}

export function useFarms(page = 1, search = "", pageSize = 20) {
  return useQuery({
    queryKey: keys.farms(page, search),
    queryFn: () =>
      request<Page<Farm>>("/farms", { query: { page, page_size: pageSize, search: search || null } }),
  });
}

export interface PlotFilters {
  page?: number;
  page_size?: number;
  farm_id?: string;
  crop_code?: string;
  region?: string;
  irrigation_type?: string;
  search?: string;
}

export function usePlots(filters: PlotFilters) {
  return useQuery({
    queryKey: keys.plots(filters),
    queryFn: () => request<Page<Plot>>("/plots", { query: { ...filters } }),
  });
}

export function usePlot(id: string | undefined) {
  return useQuery({
    queryKey: keys.plot(id ?? ""),
    queryFn: () => request<Plot>(`/plots/${id}`),
    enabled: Boolean(id),
  });
}

export function useOverview(id: string | undefined, windowDays?: number) {
  const suffix = windowDays ? `?window_days=${windowDays}` : "";
  return useQuery({
    queryKey: [...keys.overview(id ?? ""), windowDays ?? 0] as const,
    queryFn: () => request<PlotOverview>(`/plots/${id}/overview${suffix}`),
    enabled: Boolean(id),
    staleTime: 30_000,
  });
}

export function useIndicators(id: string | undefined, windowDays: number) {
  return useQuery({
    queryKey: keys.indicators(id ?? "", windowDays),
    queryFn: () =>
      request<IndicatorResponse>(`/plots/${id}/indicators`, {
        query: { window_days: windowDays },
      }),
    enabled: Boolean(id),
  });
}

export function useObservations(id: string | undefined, page: number, type?: string) {
  return useQuery({
    queryKey: keys.observations(id ?? "", { page, type }),
    queryFn: () =>
      request<Page<Observation>>(`/plots/${id}/observations`, {
        query: { page, page_size: 10, observation_type: type ?? null },
      }),
    enabled: Boolean(id),
  });
}

export interface AlertFilters {
  page?: number;
  page_size?: number;
  status?: AlertStatus | "";
  severity?: "low" | "medium" | "high" | "";
  plot_id?: string;
  rule_code?: string;
}

export function useAlerts(filters: AlertFilters) {
  return useQuery({
    queryKey: keys.alerts(filters),
    queryFn: () =>
      request<Page<Alert>>("/alerts", {
        query: {
          page: filters.page ?? 1,
          page_size: filters.page_size ?? 20,
          status: filters.status || null,
          severity: filters.severity || null,
          plot_id: filters.plot_id || null,
          rule_code: filters.rule_code || null,
        },
      }),
  });
}

export function useRules() {
  return useQuery({
    queryKey: keys.rules,
    queryFn: () => request<RuleInfo[]>("/alerts/rules"),
    staleTime: 300_000,
  });
}

export function useCalendar(id: string | undefined) {
  return useQuery({
    queryKey: keys.calendar(id ?? ""),
    queryFn: () => request<PlotCalendar>(`/plots/${id}/calendar`),
    enabled: Boolean(id),
    retry: false,
  });
}

export function useEnums() {
  return useQuery({
    queryKey: keys.enums,
    queryFn: () => request<Enums>("/meta/enums"),
    staleTime: 600_000,
  });
}

/* ------------------------------------------------------------------ mutations */

export function useCreateFarm() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { name: string; region: string; country_code?: string }) =>
      request<Farm>("/farms", { method: "POST", body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["farms"] });
      void qc.invalidateQueries({ queryKey: keys.dashboard });
    },
  });
}

export interface CreatePlotBody {
  farm_id: string;
  name: string;
  area_ha: number;
  latitude: number;
  longitude: number;
  soil_type?: string | null;
  irrigation_type?: string | null;
  cycle?: {
    crop_code: string;
    variety?: string | null;
    planting_date: string;
    expected_harvest_date?: string | null;
    growth_stage?: string | null;
  } | null;
}

export function useCreatePlot() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreatePlotBody) => request<Plot>("/plots", { method: "POST", body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["plots"] });
      void qc.invalidateQueries({ queryKey: keys.dashboard });
    },
  });
}

export interface CreateObservationBody {
  observation_type: string;
  observed_at: string;
  value: Record<string, unknown>;
  notes?: string | null;
}

export function useCreateObservation(plotId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateObservationBody) =>
      request<Observation>(`/plots/${plotId}/observations`, { method: "POST", body }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["observations", plotId] });
      void qc.invalidateQueries({ queryKey: keys.overview(plotId) });
      void qc.invalidateQueries({ queryKey: keys.dashboard });
    },
  });
}

export function useUpdateAlert() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      status,
      resolution_note,
    }: {
      id: string;
      status: AlertStatus;
      resolution_note?: string;
    }) => request<Alert>(`/alerts/${id}`, { method: "PATCH", body: { status, resolution_note } }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["alerts"] });
      void qc.invalidateQueries({ queryKey: keys.dashboard });
      void qc.invalidateQueries({ queryKey: ["overview"] });
    },
  });
}

export function useRefreshAlerts(plotId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      request<AlertRefreshResult>(`/alerts/plots/${plotId}/refresh`, { method: "POST" }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["alerts"] });
      void qc.invalidateQueries({ queryKey: keys.overview(plotId) });
      void qc.invalidateQueries({ queryKey: keys.dashboard });
    },
  });
}

export function useImportPlots() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return request<ImportResult>("/plots/import", { method: "POST", body: form });
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["plots"] });
      void qc.invalidateQueries({ queryKey: keys.dashboard });
    },
  });
}
