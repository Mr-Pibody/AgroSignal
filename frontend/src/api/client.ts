/** Client HTTP minimal : jeton JWT, enveloppe d'erreur structurée, timeout. */

import type { ApiErrorBody } from "./types";

const TOKEN_KEY = "agrosignal.token";
const USER_KEY = "agrosignal.user";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: ApiErrorBody["details"];
  readonly requestId: string;

  constructor(status: number, body: ApiErrorBody | null, fallback: string) {
    super(body?.message ?? fallback);
    this.name = "ApiError";
    this.status = status;
    this.code = body?.code ?? "NETWORK_ERROR";
    this.details = body?.details ?? [];
    this.requestId = body?.request_id ?? "-";
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setSession(token: string, user: unknown): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function getStoredUser<T>(): T | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

const BASE = "/api/v1";

type Query = Record<string, string | number | boolean | null | undefined>;

function buildUrl(path: string, query?: Query): string {
  const url = new URL(`${BASE}${path}`, window.location.origin);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === undefined || value === null || value === "") continue;
      url.searchParams.set(key, String(value));
    }
  }
  return url.pathname + url.search;
}

export async function request<T>(
  path: string,
  options: { method?: string; body?: unknown; query?: Query; signal?: AbortSignal } = {},
): Promise<T> {
  const { method = "GET", body, query, signal } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 20000);
  if (signal) signal.addEventListener("abort", () => controller.abort(), { once: true });

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined ? undefined : body instanceof FormData ? body : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch {
    window.clearTimeout(timeout);
    throw new ApiError(0, null, "Serveur injoignable. Vérifiez que l'API est démarrée.");
  }
  window.clearTimeout(timeout);

  if (response.status === 401 && !path.includes("/auth/login")) {
    clearSession();
    if (!window.location.pathname.startsWith("/connexion")) {
      window.location.assign("/connexion?expired=1");
    }
  }

  if (!response.ok) {
    let parsed: ApiErrorBody | null = null;
    try {
      const data = (await response.json()) as { error?: ApiErrorBody };
      parsed = data.error ?? null;
    } catch {
      parsed = null;
    }
    throw new ApiError(response.status, parsed, `Erreur ${response.status}`);
  }

  if (response.status === 204) return undefined as T;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    return (await response.json()) as T;
  }
  return (await response.text()) as unknown as T;
}

/** Téléchargement de fichier (CSV/PDF) avec le jeton d'authentification. */
export async function download(path: string, filename: string, query?: Query): Promise<void> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(buildUrl(path, query), { headers });
  if (!response.ok) {
    let parsed: ApiErrorBody | null = null;
    try {
      parsed = ((await response.json()) as { error?: ApiErrorBody }).error ?? null;
    } catch {
      parsed = null;
    }
    throw new ApiError(response.status, parsed, `Erreur ${response.status}`);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
