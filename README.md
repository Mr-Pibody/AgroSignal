# AgroSignal — suivi de parcelles, météo et alertes explicables

**AgroSignal** est une application web d'aide au suivi agronomique pour de petites exploitations
au Bénin. Elle relie le **journal de terrain**, la **météo** (observations + prévisions) et un
**calendrier cultural** pour produire des **indicateurs calculés** et des **alertes explicables** —
c'est-à-dire des signaux de suivi dont chaque déclenchement peut être vérifié (règle appliquée,
période, données d'entrée, gravité, actions de vérification).

> ⚠️ AgroSignal n'est **pas** un outil de diagnostic, ni un outil de prescription. Il ne fournit
> aucun dosage de produit phytosanitaire, ne garantit aucun rendement et ne remplace pas un
> conseil agronomique local. Les seuils et calendriers fournis sont **indicatifs — à valider
> localement** par un professionnel.

---

## 1. Démarrage rapide (Docker)

**Windows 10/11 (méthode recommandée)** — Docker Desktop, Python 3.11+ et Node.js 20+ doivent être installés :

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\setup.ps1
.\scripts\start.ps1
```

Le script crée un `.env` local avec des secrets aléatoires. Ne copie pas directement `.env.example` vers `.env`.

**Linux/macOS** — créer un `.env` local avec des valeurs secrètes fortes avant d'exécuter `docker compose up -d --build`.

- Application : <http://localhost:8000>
- Documentation d'API interactive : <http://localhost:8000/docs>
- Santé : <http://localhost:8000/health> · Préparation : <http://localhost:8000/ready>

### Comptes de démonstration (mot de passe `Demo1234!`)

| Rôle | E-mail | Portée |
| --- | --- | --- |
| Opérateur (écriture) | `exploitant@demo.agrosignal.local` | ses propres exploitations |
| Opérateur (écriture) | `conseiller@demo.agrosignal.local` | ses propres exploitations |
| Lecteur (lecture + exports) | `gestionnaire@demo.agrosignal.local` | toutes les exploitations |
| Administrateur | `admin@demo.agrosignal.local` | toutes les exploitations + suppression |

Les données livrées sont **fictives** et marquées `démo` dans l'interface et dans chaque export.

---

## 2. Démarrage sans Docker (Python + Node)

```bash
# 1) Base PostgreSQL 16 locale (utilisateur/db « agrosignal »)
createdb agrosignal

# 2) Backend
python -m venv .venv && . .venv/bin/activate
pip install -e backend            # dépendances épinglées dans backend/pyproject.toml
export PYTHONPATH=backend/src DATABASE_URL="postgresql+psycopg://agrosignal:agrosignal@127.0.0.1:5432/agrosignal"
cd backend && alembic upgrade head && python -m agrosignal.cli seed

# 3) Frontend (développement : proxy vers l'API sur :8000)
cd ../frontend && npm ci && npm run build     # produit frontend/dist, servi par FastAPI

# 4) Serveur unique (API + SPA)
cd ../backend && uvicorn agrosignal.main:app --host 0.0.0.0 --port 8000
```

En développement frontend avec rechargement à chaud : `npm run dev` (Vite sur :5173, proxy `/api`,
`/health`, `/ready` vers `VITE_API_TARGET`, par défaut `http://127.0.0.1:8000`).

Variables d'environnement : voir `.env.example` (toutes documentées, aucune clé payante requise).

---

## 3. Fonctionnalités

| Domaine | Contenu |
| --- | --- |
| Exploitations & parcelles | CRUD, surface en hectares, coordonnées WGS84, type de sol, irrigation, import CSV avec rapport par ligne |
| Journal de terrain | Observations typées (état de culture, humidité du sol, pluviométrie, symptôme, irrigation, travaux), horodatées, attribuées à leur auteur, persistées en base |
| Météo | Open-Meteo (sans clé), cache base, mode dégradé explicite avec données de démonstration clairement étiquetées ; chaque point porte source + date de récupération + drapeau observation/prévision + unité |
| Indicateurs | 9 indicateurs agro-météorologiques, chacun avec formule, fenêtre, jours manquants, source et caractère synthétique |
| Alertes | 6 règles versionnées, idempotentes par (parcelle, règle, fenêtre), avec explication, preuve JSON, actions de vérification, acquittement et clôture motivée |
| Calendrier cultural | Profils versionnés par culture × zone, avertissement « indicatif — à valider localement » |
| Rapports | Export CSV (journal de terrain, alertes) et PDF lisible, comparaison de parcelles, tableau de bord, carte SVG |
| Sécurité | JWT HS256, Argon2id, rôles admin/opérateur/lecteur, CORS restreint, limitation des tentatives de connexion, journalisation structurée avec `request_id` |

---

## 4. Qualité — état vérifié

| Vérification | Commande | Résultat déclaré dans le rapport de développement initial |
| --- | --- | --- |
| Tests backend (unitaires + intégration sur PostgreSQL migré) | `cd backend && python -m pytest -q` | **100 passed** |
| Couverture backend | `python -m pytest --cov=agrosignal` | **89 %** |
| Lint / format backend | `ruff check src tests` · `ruff format --check src tests` | propre |
| Tests frontend (Vitest + Testing Library) | `cd frontend && npx vitest run` | **15 passed** (4 fichiers) |
| Lint frontend | `npx eslint .` | propre (0 erreur, 0 avertissement) |
| Typage strict + build | `npm run build` | `tsc -b` + `vite build` OK |
| Bout en bout (Playwright, app réelle) | `npx playwright test` | **6 passed** (desktop + mobile) |

Ces résultats sont ceux consignés par l'auteur de l'archive initiale dans son environnement de développement. Ils ne constituent pas une nouvelle exécution par le présent audit. Pour les rejouer sur Windows, utiliser `scripts\test.ps1` après l'installation. Les limites de vérification de cette version préparée sont consignées dans `DELIVERY_REPORT.md`.

---

## 5. Documentation

| Fichier | Contenu |
| --- | --- |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Architecture, flux de données, modèle de sécurité, exploitation |
| [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md) | Tables, colonnes, contraintes, énumérations, conventions de format |
| [`docs/API.md`](docs/API.md) | Surface `/api/v1`, codes d'erreur, pagination, exemples |
| [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) | Stratégie de test, inventaire des cas, résultats reproductibles |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Décisions d'architecture et arbitrages assumés |
| [`docs/SKILLS_AND_REFERENCES.md`](docs/SKILLS_AND_REFERENCES.md) | Compétences mobilisées, sources externes, limites |
| [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) | Guide utilisateur pas à pas (parcours A–D) |
| [`docs/WINDOWS_GUIDE.md`](docs/WINDOWS_GUIDE.md) | Installation, démarrage, tests, sauvegarde sous Windows |
| [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) | Plan de réalisation, phases, restes à faire |
| [`DELIVERY_REPORT.md`](DELIVERY_REPORT.md) | Rapport de livraison : preuves, limites, écarts |
| [`screenshots/`](screenshots/) | Captures réelles de l'application (Playwright) |

---

## 6. Structure du dépôt

```
agrosignal/
├── backend/
│   ├── src/agrosignal/          API FastAPI, domaine, services, modèle SQLAlchemy
│   ├── alembic/                 migration initiale (89a7a18387ec)
│   ├── tests/                   pytest (unitaires + intégration PostgreSQL)
│   ├── Dockerfile               build multi-étapes (frontend + backend)
│   └── pyproject.toml           dépendances épinglées, config ruff/pytest
├── frontend/
│   ├── src/                     React 19 + TypeScript (pages, composants, hooks API)
│   ├── e2e/                     Playwright (parcours métier + captures)
│   └── vite.config.ts           proxy dev, config Vitest
├── data/sample/weather_demo.json  série météo synthétique (10 localités × 370 jours)
├── scripts/                     générateur de météo démo, point d'entrée Docker
├── screenshots/                 captures authentiques (1440 px et mobile)
├── docs/                        documentation détaillée
├── docker-compose.yml           PostgreSQL + API + UI
├── .env.example                 configuration documentée
└── README.md
```

---

## 7. Limites connues

- L'interface et la documentation sont en **français** ; la base de code est commentée en français.
- La carte est un **SVG schématique** (contour simplifié du Bénin), explicitement « non cadastral » :
  aucune tuile cartographique, aucun appel réseau externe.
- Si Open-Meteo est injoignable (réseau, quota, délai), l'application bascule en **mode dégradé** et
  sert la série synthétique embarquée, marquée `synthétique` dans l'API, l'interface et les exports.
  Ce mode est visible et ne doit jamais être confondu avec des observations réelles.
- Aucune fonctionnalité de diagnostic de maladie, de dosage de traitement, d'automatisation
  d'irrigation ou de modèle prédictif n'est fournie (hors périmètre assumé).
- Docker Compose est fourni et documenté, mais **n'a pas pu être exécuté dans l'environnement de
  développement** (absence de démon Docker) : la validation a été faite en natif (PostgreSQL local,
  uvicorn, build Vite). Voir `DELIVERY_REPORT.md` § Limites.

---

## 8. English summary

AgroSignal is an agricultural decision-support web app for smallholder plots in Benin. It combines
a field journal, weather data (Open-Meteo, with caching and an explicitly labelled degraded demo
mode) and versioned crop calendars to compute **traceable agro-meteorological indicators** and
**explainable, idempotent alerts** (rule, period, input data, severity, verification actions).
Stack: FastAPI + Pydantic + SQLAlchemy 2 + Alembic + PostgreSQL, React 19 + TypeScript + Vite,
Docker Compose, versioned `/api/v1` API with JWT auth (Argon2id) and three roles.
It deliberately excludes diagnosis, pesticide dosing, yield guarantees and IoT automation.
All demo data is fictional and flagged as such; no screenshot or metric in this repository was
fabricated. See `docs/` for architecture, API, data dictionary, test plan and decisions.
