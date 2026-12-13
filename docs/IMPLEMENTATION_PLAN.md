# Plan de réalisation — AgroSignal 1.0.0

Ce document décrit le plan réellement suivi (et non un plan théorique), avec l'état d'avancement de
chaque phase. Les éléments non terminés sont dans la section « Reste à faire ».

## Phase 0 — Cadrage (terminé)

- Lecture du cahier des charges (10 pages), extraction des exigences fonctionnelles, techniques,
  des invariants métier, des scénarios A–D et des exclusions de périmètre.
- Choix du périmètre assumé : monolithe modulaire, une origine HTTP, météo Open-Meteo + repli démo
  étiqueté, carte SVG sans tuiles, alertes versionnées idempotentes.
- Décisions consignées dans `docs/DECISIONS.md` au fur et à mesure (D1 à D19).

## Phase 1 — Socle backend (terminé)

- Environnement Python 3.13, dépendances épinglées (`backend/pyproject.toml`), ruff et pytest configurés.
- PostgreSQL 16 local, base `agrosignal` + base de test `agrosignal_test`.
- Modèles SQLAlchemy 2 (7 tables), énumérations `StrEnum`, contraintes d'intégrité traduisant les
  invariants (surface > 0, lat/lon bornés, unicité des noms, idempotence des alertes).
- Migration Alembic initiale unique `89a7a18387ec`, appliquée et rejouée sur base vierge.

## Phase 2 — Domaine explicable (terminé)

- `domain/indicators.py` : 9 indicateurs avec formule, fenêtre explicite, jours manquants, source,
  caractère synthétique. Aucun zéro implicite.
- `domain/risk_rules.py` : 6 règles versionnées (`1.0.0`) produisant `AlertCandidate` avec explication,
  preuve JSON et actions de vérification ; garde-fou sur les gravités ; catalogue exposé par l'API.
- 25 tests unitaires dédiés.

## Phase 3 — Services et intégration météo (terminé)

- `services/weather.py` : adapter `httpx`, cache `weather_records`, TTL, repli synthétique étiqueté,
  `WeatherSeries` immuable, métadonnées de provenance.
- `services/plots.py` : analyse complète d'une parcelle, rafraîchissement idempotent des alertes.
- `services/reports.py` : CSV (journal + alertes, en-tête `#`) et PDF ReportLab.
- `services/seed.py` + `seed_data.py` : jeu de démonstration idempotent (clés stables).

## Phase 4 — API `/api/v1` (terminé)

- Routers `auth`, `farms`, `plots`, `observations`, `weather`, `alerts`, `reports`, `meta`.
- Sécurité : Argon2id, JWT, rôles, portée des données en SQL, limitation de tentatives, CORS.
- Erreurs structurées, pagination serveur, filtres, import CSV ligne à ligne.
- Sondes `/health` et `/ready`, logs JSON avec `request_id`.
- Tests d'intégration sur PostgreSQL migré (75 tests) → **100 tests backend au total, 89 % de couverture**.

## Phase 5 — Frontend React (terminé)

- Socle : Vite 7, TypeScript strict, Router 7, TanStack Query, styles (design system CSS), icônes SVG.
- Client API unique + hooks typés, gestion d'erreurs et de session (401 → reconnexion).
- Écrans : connexion, tableau de bord, parcelles (+ création, import CSV), fiche parcelle (4 onglets),
  carte, alertes, exploitations, calendrier, rapports.
- Composants métier : carte SVG du Bénin, graphique météo SVG, carte d'alerte explicable, formulaire
  d'observation (react-hook-form + Zod).
- Responsive (barre latérale → barre horizontale < 860 px), accessibilité (rôles ARIA, focus, contrastes,
  `prefers-reduced-motion`).

## Phase 6 — Qualité et vérifications (terminé)

| Vérification | Résultat |
| --- | --- |
| `pytest` | 100 passed |
| `pytest --cov` | 89 % |
| `ruff check` / `ruff format --check` | propres |
| `vitest run` | 15 passed |
| `eslint .` | 0 problème |
| `npm run build` | OK (tsc + vite) |
| `playwright test` | 6 passed (desktop + mobile) |

## Phase 7 — Conditionnement et documentation (terminé)

- `Dockerfile` multi-étapes, `docker-compose.yml` (PostgreSQL + API, `HEALTHCHECK`, migrations + seed
  au démarrage), `scripts/docker-entrypoint.sh`, `.env.example`, `.gitignore`, `.dockerignore`.
- Documentation : `README.md`, `docs/ARCHITECTURE.md`, `docs/DATA_DICTIONARY.md`, `docs/API.md`,
  `docs/TEST_PLAN.md`, `docs/DECISIONS.md`, `docs/SKILLS_AND_REFERENCES.md`, `docs/USER_GUIDE.md`,
  `docs/IMPLEMENTATION_PLAN.md`, `DELIVERY_REPORT.md`.
- Captures authentiques dans `screenshots/` (Playwright, 1440 px + mobile).
- Archive `agrosignal_v1.0.zip` (exclusion de `.venv`, `node_modules`, caches, artefacts de test) et
  vérification par extraction dans un répertoire temporaire.

## Reste à faire / améliorations (hors périmètre de la v1)

1. **Exécution Docker Compose** : fichiers fournis, non exécutés faute de démon Docker dans
   l'environnement de développement ; validation native effectuée à la place (écart documenté).
2. Cookies `HttpOnly` + protection CSRF en remplacement du jeton en `localStorage`.
3. Redis pour la limitation de tentatives et le cache météo partagé (multi-instances).
4. Tests d'accessibilité automatisés (axe) et exécution Firefox/WebKit.
5. Notifications e-mail/SMS sur alerte de gravité haute.
6. Gestion multi-utilisateur avancée (invitations, réinitialisation de mot de passe par e-mail).
7. Traduction de l'interface (EN) et internationalisation des libellés de cultures.
8. Historisation des modifications (audit trail) au-delà de l'horodatage d'acquittement.
