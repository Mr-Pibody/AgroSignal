# Compétences mobilisées et références — AgroSignal 1.0.0

## 1. Compétences techniques mises en œuvre

| Domaine | Mise en œuvre concrète dans le projet |
| --- | --- |
| Conception d'API REST | Contrat `/api/v1` versionné, pagination serveur, erreurs structurées, OpenAPI documenté, séparation lecture/écriture |
| Modélisation de données | 7 tables, contraintes `CHECK`/`UNIQUE` reflétant les invariants métier, `JSONB` pour les charges hétérogènes, index de lecture |
| SQLAlchemy 2 / Alembic | Modèles typés `Mapped[]`, relations, migration initiale unique et rejouable, base de test migrée |
| FastAPI / Pydantic 2 | Schémas d'entrée/sortie séparés, validation conditionnelle par type d'observation, dépendances d'authentification et de configuration |
| Sécurité applicative | Argon2id, JWT HS256, RBAC à trois rôles, portée des données en SQL, limitation de tentatives, CORS restreint, non-divulgation d'existence |
| Domaine métier | Indicateurs agro-météorologiques explicables, fenêtres temporelles strictes, traitement explicite des données manquantes, règles versionnées et idempotentes |
| Intégration externe | Client `httpx` avec délais et gestion d'erreurs, cache en base, mode dégradé étiqueté, attribution de licence (Open-Meteo CC BY 4.0) |
| React / TypeScript | React 19, typage strict (`noUncheckedIndexedAccess`), Router 7, TanStack Query, react-hook-form + Zod |
| Visualisation | Carte SVG (projection, marqueurs focusables, légende) et graphique SVG (barres + courbes, prévisions distinguées) écrits à la main |
| Tests | pytest (unitaire + intégration PostgreSQL), Vitest + Testing Library, Playwright (parcours métier + captures), couverture mesurée |
| Qualité de code | Ruff (lint + format), ESLint 9 (config plate), TypeScript strict, build de production vérifié |
| Conteneurisation | `Dockerfile` multi-étapes (build Vite → runtime Python non privilégié), `docker-compose.yml`, `HEALTHCHECK`, point d'entrée migrations + seed |
| Rédaction technique | Documentation FR structurée (architecture, dictionnaire de données, API, plan de test, décisions, guide utilisateur, plan de réalisation, rapport de livraison) |

## 2. Sources externes consultées et utilisées

| Source | Usage | Vérification effectuée |
| --- | --- | --- |
| **Open-Meteo — `api.open-meteo.com/v1/forecast`** | Source météo principale (observations récentes + prévisions dans un seul appel, sans clé) | Requête réelle exécutée depuis l'environnement (`past_days=14`, `forecast_days=3`, `timezone=UTC` → 200) ; champs `precipitation_sum`, `temperature_2m_max/min`, `relative_humidity_2m_mean`, `wind_speed_10m_max` confirmés |
| **Open-Meteo — `archive-api.open-meteo.com/v1/archive`** | Historique long (utilisé par le générateur de démonstration comme référence de plage) | Requête réelle exécutée (`start_date`/`end_date` → 200) |
| Open-Meteo, licence **CC BY 4.0** | Attribution obligatoire affichée dans l'interface et `/meta/health-details` | Mention « Données météo : Open-Meteo (licence CC BY 4.0) » |
| Références agronomiques générales (zones agro-écologiques du Bénin, cycles maïs/riz/tomate/piment/soja/coton) | **Paramétrage indicatif** des calendriers culturaux de démonstration | Explicitement présenté comme *indicatif — à valider localement* ; aucune source normative citée comme vérité, aucune recommandation de traitement |

> Aucune donnée météo réelle n'est redistribuée dans le dépôt : la série livrée
> (`data/sample/weather_demo.json`) est **entièrement synthétique** (`meta.synthetic = true`,
> générateur `scripts/generate_demo_weather.py`, graine `20261204`) et ne provient d'aucune station.

## 3. Bibliothèques et outils (versions épinglées)

Backend : `fastapi 0.165.1`, `uvicorn[standard] 0.40.0`, `sqlalchemy 2.1.10`, `alembic 1.20.1`,
`psycopg[binary] 3.3.9`, `pydantic 2.14.4`, `pydantic-settings 2.13.1`, `httpx 0.29.0`,
`argon2-cffi 25.1.0`, `pyjwt 2.12.0`, `python-multipart 0.0.20`, `reportlab 5.1.3` ;
dev : `pytest 9.0.1`, `pytest-cov 7.0.0`, `ruff 0.14.4`.
Frontend : `react 19.2`, `react-router-dom 7.9`, `@tanstack/react-query 5.90`, `react-hook-form 7.65`,
`zod 4.1`, `vite 7.1`, `vitest 3.2`, `@testing-library/*`, `@playwright/test 1.56`, `eslint 9.38`,
`typescript 5.9`.

## 4. Ce que ce projet ne prétend pas savoir faire

- **Diagnostic phytosanitaire** : aucun modèle, aucune reconnaissance d'image. Une observation de
  symptôme déclenche seulement une alerte « à vérifier » avec des actions d'observation.
- **Prescription de traitement** : aucune molécule, aucun dosage, aucune recommandation de produit —
  exclusion explicite du cahier des charges, vérifiée par test sur le contenu des alertes.
- **Prévision de rendement** : aucune garantie, aucun modèle prédictif présenté comme scientifiquement
  validé.
- **Automatisation d'irrigation / IoT** : hors périmètre ; l'application ne pilote aucun équipement.
- **Validité agronomique universelle des seuils** : les seuils (jour sec 0,5 mm, pluie forte 40 mm/72 h,
  chaleur 38 °C, froid 15 °C, période sèche 10 jours, humidité du sol 20 %) sont **des paramètres de
  démonstration**, modifiables et explicitement étiquetés « indicatif — à valider localement ».

## 5. Assistance et vérification

Le code, la documentation et les tests ont été produits dans le cadre de cette livraison avec
l'assistance d'un agent IA ; **toutes les affirmations techniques de ce dépôt sont rattachées à une
exécution réelle** (commandes reproductibles dans `docs/TEST_PLAN.md`, sorties consignées dans
`DELIVERY_REPORT.md`, captures produites par Playwright sur l'application en fonctionnement).
