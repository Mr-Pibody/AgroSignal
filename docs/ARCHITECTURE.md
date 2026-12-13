# Architecture — AgroSignal 1.0.0

## 1. Vue d'ensemble

AgroSignal est un **monolithe modulaire** déployé comme **une seule origine HTTP** : FastAPI rend à la
fois l'API `/api/v1` et le build statique React (`frontend/dist`). Ce choix supprime les problèmes de
CORS en production, simplifie le déploiement (un conteneur applicatif + une base) et suffit
largement au volume visé (quelques dizaines d'exploitations, séries météo journalières).

```
                        ┌──────────────────────────────────────────┐
   Navigateur  ────────▶│ uvicorn / FastAPI (0.0.0.0:8000)         │
   (SPA React)          │  ├── middleware requête/réponse          │
                        │  │     (request_id, logs JSON, CORS)     │
                        │  ├── /health  /ready                     │
                        │  ├── /api/v1/**      (routers)           │
                        │  └── /*              (SPA + /assets)     │
                        └───────┬───────────────────┬──────────────┘
                                │                   │
                   ┌────────────▼──────┐   ┌────────▼─────────────┐
                   │ Services domaine  │   │ Adapters externes    │
                   │ indicators, rules │   │ Open-Meteo (httpx)   │
                   │ plots, reports,   │   │ + cache PostgreSQL   │
                   │ seed              │   └────────┬─────────────┘
                   └────────────┬──────┘            │
                                │                   │
                        ┌───────▼───────────────────▼──────┐
                        │ PostgreSQL 16 (SQLAlchemy 2 +    │
                        │ Alembic) 7 tables métier         │
                        └──────────────────────────────────┘
```

## 2. Couches du backend (`backend/src/agrosignal/`)

| Module | Responsabilité |
| --- | --- |
| `config.py` | `Settings` (pydantic-settings), chemins projet, validation des paramètres |
| `db.py` | moteur SQLAlchemy 2, sessions, `check_database()` pour `/ready` |
| `models.py` | 7 tables + énumérations `StrEnum` + contraintes d'intégrité |
| `schemas.py` | contrats Pydantic d'entrée/sortie, enveloppes paginées, erreurs |
| `errors.py` | `ApiError`, gestionnaires d'exception, format d'erreur unique |
| `security.py` | hachage Argon2id, JWT HS256, dépendances `require_*`, limitation de connexion |
| `observability.py` | logs JSON, `request_id`, middleware de mesure de durée |
| `domain/indicators.py` | calculs purs et testables (fenêtres explicites, jours manquants) |
| `domain/risk_rules.py` | 6 règles versionnées → `AlertCandidate` + catalogue lisible |
| `services/weather.py` | adapter Open-Meteo, cache base, repli démo étiqueté, `WeatherSeries` |
| `services/plots.py` | analyse d'une parcelle, rafraîchissement idempotent des alertes |
| `services/reports.py` | export CSV (journal, alertes) et PDF (ReportLab) |
| `services/seed.py` + `seed_data.py` | jeu de démonstration versionné et idempotent |
| `api/v1/*.py` | routers `auth`, `farms`, `plots`, `observations`, `weather`, `alerts`, `reports`, `meta` |
| `cli.py` | `seed`, `refresh-alerts`, `create-user` (opérations d'exploitation) |
| `main.py` | assemblage de l'application, middlewares, montage SPA |

Règle de dépendance : `api → services → domain`, jamais l'inverse. `domain/` n'importe ni FastAPI ni
SQLAlchemy, ce qui permet de le tester en pur unitaire (30 tests).

## 3. Flux de données

### 3.1 Météo

1. `WeatherService.series(plot, window, force_refresh)` interroge le cache `weather_records` pour la
   clé de localité (arrondi de coordonnées à 2 décimales, soit ~1 km).
2. Si le cache est complet et frais (`WEATHER_CACHE_TTL_SECONDS`, 900 s par défaut), il est utilisé tel quel.
3. Sinon appel Open-Meteo (`past_days` ≤ 92 + `forecast_days` ≤ 16, `timezone=UTC`) via `httpx` avec
   délai explicite, puis **upsert** en base. Chaque ligne conserve `source`, `fetched_at`,
   `forecast_flag`, `is_synthetic`.
4. En cas d'échec (délai, réseau, quota, réponse invalide) **et** si
   `WEATHER_ALLOW_DEMO_FALLBACK=true`, la série synthétique embarquée (`data/sample/weather_demo.json`)
   est utilisée avec `source=synthetic_demo` et `is_synthetic=true`. Sinon l'API renvoie une erreur
   `WEATHER_UNAVAILABLE` (503) — jamais de valeurs inventées silencieuses.

### 3.2 Indicateurs → règles → alertes

```
WeatherSeries (observations + prévisions, provenance)
        │
        ├── domain/indicators.compute_indicators(series, window, thresholds)
        │       → 9 indicateurs {code, value, unit, formula, window, missing_days, source}
        │
        └── domain/risk_rules.evaluate_rules(RuleContext …)
                → AlertCandidate(rule_code, severity, title, explanation,
                                 evidence_json, suggested_checks, window)
                        │
                        └── services/plots.refresh_plot_alerts()
                                INSERT … ON CONFLICT (plot_id, rule_code, window_start, window_end) DO NOTHING
```

L'idempotence est garantie **par la base** (contrainte unique `uq_alerts_rule_window`) : rejouer
l'évaluation sur la même fenêtre ne crée pas de doublon et ne réinitialise jamais un acquittement.

### 3.3 Journal de terrain

`POST /plots/{id}/observations` valide le couple type ↔ valeur (numérique/unitaire, condition +
gravité, texte), horodate en UTC, attribue l'auteur, puis invalide le cache de la vue d'ensemble côté
client (React Query). Les observations sont immédiatement visibles dans les règles
`OBSERVATION_NEEDS_CHECK` et `SOIL_MOISTURE_LOW`.

## 4. Sécurité

| Aspect | Mise en œuvre |
| --- | --- |
| Mots de passe | Argon2id (`argon2-cffi`), politiques de longueur vérifiées à l'entrée |
| Sessions | JWT HS256 signé (`SECRET_KEY`), expiration `ACCESS_TOKEN_TTL_MINUTES` (480 min), en-tête `Authorization: Bearer` |
| Rôles | `admin` (tout + suppression), `operator` (écriture, **limité à ses exploitations**), `reader` (lecture + exports, global) |
| Portée des données | `accessible_farm_ids()` filtre chaque requête au niveau SQL (pas de filtrage applicatif après coup) |
| Tentatives de connexion | limitation en mémoire par IP (fenêtre glissante) — remplaçable par Redis, cf. `DECISIONS.md` |
| CORS | liste explicite (`CORS_ORIGINS`), jamais `*` avec credentials |
| Erreurs | format unique `{error:{code,message,details,request_id}}`, jamais de trace interne renvoyée |
| Journalisation | JSON structuré, `request_id` propagé dans chaque ligne et renvoyé dans l'en-tête `X-Request-ID` |
| Secrets | uniquement via variables d'environnement ; `.env` exclu du dépôt ; `/meta/health-details` n'expose aucun secret |

## 5. Frontend (`frontend/src/`)

- **React 19 + TypeScript strict**, Vite 7, React Router 7, TanStack Query 5, react-hook-form + Zod.
- `api/client.ts` : client `fetch` unique (JWT depuis `localStorage`, délai 20 s, `ApiError`
  structurée, redirection automatique sur 401, téléchargement de blobs CSV/PDF).
- `api/hooks.ts` : hooks de requête/mutation ; les clés de cache incluent les filtres (pagination,
  recherche, fenêtre d'indicateurs).
- Composants sans dépendance externe : icônes SVG inline, **carte SVG** (contour simplifié du Bénin,
  projection linéaire, aucune tuile réseau) et **graphique météo SVG** (barres de pluie + courbes
  Tmin/Tmax, prévisions hachurées).
- Accessibilité : lien d'évitement, rôles ARIA sur les onglets et la carte (marqueurs focusables),
  contrastes vérifiés, `prefers-reduced-motion` respecté, libellés explicites sur tous les champs.
- Responsive : barre latérale en colonne ≥ 1080 px, barre horizontale défilante < 860 px.

## 6. Déploiement

- **Images** : `backend/Dockerfile` en deux étapes (build Vite puis runtime Python 3.13-slim, utilisateur
  non privilégié, `HEALTHCHECK` sur `/health`).
- **Orchestration** : `docker-compose.yml` (PostgreSQL 16 + API). Le point d'entrée applique
  `alembic upgrade head`, puis `python -m agrosignal.cli seed` (idempotent) avant de démarrer uvicorn.
- **Sondes** : `/health` (vivacité, aucune dépendance) et `/ready` (exécute `SELECT 1`, renvoie 503 si
  la base est indisponible).
- **Sauvegarde** : volume `agrosignal_pgdata` ; `pg_dump` standard, aucune donnée binaire hors base.
- **Montée en charge** : plusieurs workers uvicorn possibles ; le cache météo et les alertes étant en
  base, l'application est sans état local (seule la limitation de connexions est en mémoire — cf.
  `DECISIONS.md` § Rate limiting).
