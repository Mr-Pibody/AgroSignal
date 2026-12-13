/** Coquille applicative : navigation latérale, barre supérieure, bandeau démo. */

import { NavLink, Outlet, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { useAlerts, useDashboard } from "../api/hooks";
import { useAuth } from "../auth";
import {
  IconBarn,
  IconBell,
  IconCalendar,
  IconGrid,
  IconLeaf,
  IconLogout,
  IconMap,
  IconReport,
} from "./icons";

interface NavItem {
  to: string;
  label: string;
  icon: ReactNode;
  badge?: number;
}

export function Layout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const dashboard = useDashboard();
  const openAlerts = useAlerts({ status: "open", page_size: 1 });

  const alertCount = openAlerts.data?.total ?? dashboard.data?.open_alerts ?? 0;

  const primary: NavItem[] = [
    { to: "/", label: "Tableau de bord", icon: <IconGrid size={17} /> },
    { to: "/parcelles", label: "Parcelles", icon: <IconLeaf size={17} /> },
    { to: "/carte", label: "Carte", icon: <IconMap size={17} /> },
    { to: "/alertes", label: "Alertes", icon: <IconBell size={17} />, badge: alertCount },
  ];
  const secondary: NavItem[] = [
    { to: "/exploitations", label: "Exploitations", icon: <IconBarn size={17} /> },
    { to: "/calendrier", label: "Calendrier", icon: <IconCalendar size={17} /> },
    { to: "/rapports", label: "Rapports", icon: <IconReport size={17} /> },
  ];

  const title = resolveTitle(location.pathname);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#contenu">
        Aller au contenu principal
      </a>
      <aside className="sidebar">
        <div className="brand">
          <IconLeaf size={26} />
          <div>
            <div className="brand-name">AgroSignal</div>
            <div className="brand-sub">Suivi de parcelles</div>
          </div>
        </div>

        <nav aria-label="Navigation principale">
          <div className="nav-group-label">Suivi</div>
          {primary.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === "/"} className="nav-link">
              {item.icon}
              <span className="label-text">{item.label}</span>
              {item.badge && item.badge > 0 ? (
                <span className="nav-badge" aria-label={`${item.badge} alertes ouvertes`}>
                  {item.badge}
                </span>
              ) : null}
            </NavLink>
          ))}

          <div className="nav-group-label">Gestion</div>
          {secondary.map((item) => (
            <NavLink key={item.to} to={item.to} className="nav-link">
              {item.icon}
              <span className="label-text">{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div style={{ fontWeight: 600, color: "#cfe3d7" }}>{user?.full_name}</div>
          <div>{roleLabel(user?.role)}</div>
          <div style={{ marginTop: 6 }}>v1.0.0 · règles 1.0.0</div>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div>
            <div className="topbar-title">{title}</div>
            <div className="topbar-crumbs">AgroSignal · outil de suivi et d'alerte</div>
          </div>
          <div className="topbar-actions">
            <span className="badge badge-neutral" title="Rôle du compte connecté">
              {roleLabel(user?.role)}
            </span>
            <button type="button" className="btn btn-sm" onClick={logout}>
              <IconLogout size={15} />
              Déconnexion
            </button>
          </div>
        </header>

        {dashboard.data?.demo_data ? (
          <div className="notice notice-warn" style={{ margin: "14px 26px 0", borderRadius: 8 }}>
            <span>
              <strong>Données de démonstration.</strong> Les exploitations, parcelles, observations
              et séries météo marquées « démo » sont synthétiques : elles ne représentent aucune
              situation réelle et ne constituent pas un conseil agronomique.
            </span>
          </div>
        ) : null}

        <main id="contenu" className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function roleLabel(role: string | undefined): string {
  switch (role) {
    case "admin":
      return "Administrateur";
    case "operator":
      return "Opérateur";
    case "reader":
      return "Lecteur";
    default:
      return "—";
  }
}

function resolveTitle(pathname: string): string {
  if (pathname === "/") return "Tableau de bord";
  if (pathname.startsWith("/parcelles/")) return "Fiche parcelle";
  if (pathname.startsWith("/parcelles")) return "Parcelles";
  if (pathname.startsWith("/carte")) return "Carte des parcelles";
  if (pathname.startsWith("/alertes")) return "Centre d'alertes";
  if (pathname.startsWith("/exploitations")) return "Exploitations";
  if (pathname.startsWith("/calendrier")) return "Calendrier cultural";
  if (pathname.startsWith("/rapports")) return "Rapports et exports";
  return "AgroSignal";
}
