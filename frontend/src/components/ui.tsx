/** Composants d'interface réutilisables — accessibles, sans dépendance externe. */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { ApiError } from "../api/client";
import { alertStatusLabels, severityLabels } from "../lib/format";
import type { AlertStatus, Severity } from "../api/types";
import { IconAlert, IconClose, IconInfo } from "./icons";

/* ------------------------------------------------------------------ badges */
export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span className={`badge badge-${severity} badge-dot`}>{severityLabels[severity]}</span>
  );
}

export function StatusBadge({ status }: { status: AlertStatus }) {
  const variant = status === "open" ? "warn" : status === "acknowledged" ? "neutral" : "ok";
  return <span className={`badge badge-${variant}`}>{alertStatusLabels[status]}</span>;
}

export function Badge({
  children,
  variant = "neutral",
}: {
  children: ReactNode;
  variant?: "neutral" | "ok" | "warn" | "low" | "medium" | "high";
}) {
  return <span className={`badge badge-${variant}`}>{children}</span>;
}

/* ------------------------------------------------------------------- cards */
export function Card({
  title,
  actions,
  children,
  className = "",
  bodyClass = "",
}: {
  title?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClass?: string;
}) {
  return (
    <section className={`card ${className}`}>
      {title ? (
        <header className="card-head">
          <h2>{title}</h2>
          {actions ? <div className="spacer">{actions}</div> : null}
        </header>
      ) : null}
      <div className={`card-body ${bodyClass}`}>{children}</div>
    </section>
  );
}

export function Stat({
  label,
  value,
  hint,
  unit,
  alert = false,
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  unit?: string;
  alert?: boolean;
}) {
  return (
    <div className={`card stat ${alert ? "accent-alert" : ""}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">
        {value}
        {unit ? <small> {unit}</small> : null}
      </div>
      {hint ? <div className="stat-hint">{hint}</div> : null}
    </div>
  );
}

/* ------------------------------------------------------------------ states */
export function Loading({ label = "Chargement…" }: { label?: string }) {
  return (
    <div className="state" role="status" aria-live="polite">
      <div className="spinner" />
      <p>{label}</p>
    </div>
  );
}

export function SkeletonLines({ count = 4 }: { count?: number }) {
  return (
    <div aria-hidden="true">
      {Array.from({ length: count }, (_, index) => (
        <div
          key={index}
          className="skeleton skeleton-line"
          style={{ width: `${92 - index * 7}%` }}
        />
      ))}
    </div>
  );
}

export function ErrorState({
  error,
  onRetry,
  title = "Impossible de charger ces données",
}: {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}) {
  const apiError = error instanceof ApiError ? error : null;
  return (
    <div className="state" role="alert">
      <div className="state-icon" aria-hidden="true">
        <IconAlert size={22} />
      </div>
      <h3>{title}</h3>
      <p>{apiError?.message ?? "Une erreur inattendue est survenue."}</p>
      {apiError?.requestId && apiError.requestId !== "-" ? (
        <p className="mono" style={{ fontSize: "0.74rem", color: "var(--ink-muted)" }}>
          request_id : {apiError.requestId}
        </p>
      ) : null}
      {onRetry ? (
        <button type="button" className="btn btn-sm" onClick={onRetry}>
          Réessayer
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="state">
      <div className="state-icon" aria-hidden="true">
        <IconInfo size={22} />
      </div>
      <h3>{title}</h3>
      {children ? <p>{children}</p> : null}
      {action}
    </div>
  );
}

export function Notice({
  variant = "info",
  children,
}: {
  variant?: "info" | "warn" | "danger" | "ok";
  children: ReactNode;
}) {
  return (
    <div className={`notice notice-${variant}`} role={variant === "danger" ? "alert" : undefined}>
      {variant === "warn" || variant === "danger" ? (
        <IconAlert size={16} />
      ) : (
        <IconInfo size={16} />
      )}
      <div>{children}</div>
    </div>
  );
}

/* ------------------------------------------------------------------ modal */
export function Modal({
  title,
  onClose,
  children,
  footer,
  labelledBy = "modal-title",
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  labelledBy?: string;
}) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="modal-backdrop"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby={labelledBy}>
        <header className="modal-head">
          <h2 id={labelledBy}>{title}</h2>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            style={{ marginLeft: "auto" }}
            onClick={onClose}
            aria-label="Fermer"
          >
            <IconClose size={16} />
          </button>
        </header>
        <div className="modal-body">{children}</div>
        {footer ? <div className="modal-foot">{footer}</div> : null}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ toast */
type ToastKind = "success" | "error" | "info";
interface ToastItem {
  id: number;
  message: string;
  kind: ToastKind;
}
const ToastContext = createContext<(message: string, kind?: ToastKind) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const push = useCallback((message: string, kind: ToastKind = "success") => {
    const id = Date.now() + Math.random();
    setItems((current) => [...current, { id, message, kind }]);
    window.setTimeout(() => {
      setItems((current) => current.filter((item) => item.id !== id));
    }, 4600);
  }, []);

  const value = useMemo(() => push, [push]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div aria-live="polite" aria-atomic="true">
        {items.map((item) => (
          <div
            key={item.id}
            className={`toast ${item.kind === "error" ? "toast-error" : ""}`}
            role={item.kind === "error" ? "alert" : "status"}
          >
            {item.message}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}

/* -------------------------------------------------------------- pagination */
export function Pagination({
  page,
  pages,
  total,
  onChange,
  label = "éléments",
}: {
  page: number;
  pages: number;
  total: number;
  onChange: (page: number) => void;
  label?: string;
}) {
  return (
    <div className="pagination">
      <span>
        Page {page} / {Math.max(pages, 1)} — {total} {label}
      </span>
      <span className="spacer" />
      <button
        type="button"
        className="btn btn-sm"
        onClick={() => onChange(page - 1)}
        disabled={page <= 1}
      >
        Précédent
      </button>
      <button
        type="button"
        className="btn btn-sm"
        onClick={() => onChange(page + 1)}
        disabled={page >= pages}
      >
        Suivant
      </button>
    </div>
  );
}

/* ----------------------------------------------------------- data quality */
export function MetaLine({
  meta,
}: {
  meta: {
    source: string;
    fetched_at: string | null;
    cached: boolean;
    degraded: boolean;
    is_synthetic: boolean;
    attribution: string | null;
    degraded_reason: string | null;
  };
}) {
  return (
    <div className="chart-meta">
      Source : <strong>{meta.source}</strong>
      {meta.fetched_at ? <> · récupéré le {new Date(meta.fetched_at).toLocaleString("fr-FR")}</> : null}
      {meta.cached ? " · depuis le cache" : ""}
      {meta.degraded ? (
        <>
          {" "}
          · <strong>mode dégradé</strong>
          {meta.degraded_reason ? ` (${meta.degraded_reason})` : ""}
        </>
      ) : null}
      {meta.attribution ? <div>{meta.attribution}</div> : null}
    </div>
  );
}
