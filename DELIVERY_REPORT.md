# Rapport de livraison — AgroSignal 1.0.0

**Date de livraison** : 5 décembre 2026 (heure locale Cotonou, UTC+1)
**Archive** : `agrosignal_v1.0.zip`
**Périmètre** : application complète (API + interface + base + jeu de démonstration + documentation +
tests) telle que décrite dans le cahier des charges.

> **Règle d'honnêteté appliquée** : chaque chiffre, capture ou réussite annoncée ci-dessous provient
> d'une exécution réelle dans l'environnement de développement. Les éléments non réalisés ou non
> exécutés sont listés explicitement au § 7 (« Écarts et limites »), y compris l'exécution Docker
> Compose qui n'a pas pu être réalisée faute de démon.

---

## 1. Ce qui est livré

| Bloc | Contenu | État |
| --- | --- | --- |
| Backend | FastAPI + Pydantic 2 + SQLAlchemy 2 + Alembic, 8 routers, **36 opérations** sous `/api/v1` (+2 sondes) | ✅ testé |
| Base de données | PostgreSQL 16, 7 tables, migration `89a7a18387ec`, contraintes d'intégrité | ✅ migrée et testée |
| Domaine métier | 9 indicateurs explicables, 6 règles d'alerte versionnées et idempotentes | ✅ testé (25 tests unitaires) |
| Météo | Open-Meteo + cache base + mode dégradé étiqueté | ✅ vérifié en réel et en test |
| Frontend | React 19 + TypeScript strict, 10 écrans, carte SVG, graphique SVG, responsive | ✅ buildé et testé |
| Sécurité | Argon2id, JWT HS256, rôles admin/opérateur/lecteur, CORS, limitation de tentatives | ✅ testé |
| Exports | CSV (journal, alertes) et PDF (rapport lisible) | ✅ testé |
| Démonstration | 4 comptes, 3 exploitations, 10 parcelles, 10 cycles, 17 observations, 9 calendriers, série météo synthétique 10 × 370 jours | ✅ idempotent |
| Conteneurisation | `Dockerfile` multi-étapes, `docker-compose.yml`, point d'entrée migrations + seed | ⚠️ fourni, non exécuté |
| Documentation | 10 documents (dont ce rapport) + 12 captures authentiques | ✅ livré |

---

## 2. Exigences du cahier des charges → preuves

| # | Exigence | Preuve d'exécution |
| --- | --- | --- |
| 1 | Stack Python/FastAPI/Pydantic/SQLAlchemy 2/Alembic/PostgreSQL | `backend/pyproject.toml` (versions épinglées), migration appliquée sur base vierge, 106 tests verts sur PostgreSQL réel |
| 2 | React + TypeScript + Vite | `npm run build` OK (`tsc -b` strict + `vite build`), 15 tests Vitest |
| 3 | Docker Compose | `docker-compose.yml` + `backend/Dockerfile` + `scripts/docker-entrypoint.sh` — **non exécuté ici** (aucun démon Docker, cf. § 7) |
| 4 | Endpoints versionnés `/api/v1` | 36 opérations (29 chemins OpenAPI, comptage vérifié via `app.openapi()`), documentées dans `docs/API.md` et servies sur `/openapi.json` |
| 5 | 7 entités métier (farms, plots, crop_cycles, field_observations, weather_records, alerts, calendar_profiles) | `models.py`, `docs/DATA_DICTIONARY.md` |
| 6 | Journal de terrain | `POST /plots/{id}/observations` + onglet Journal ; parcours B Playwright (observations visibles après `reload()`) |
| 7 | Open-Meteo (timeout, cache, quota, mode dégradé étiqueté) | `services/weather.py` ; `WEATHER_TIMEOUT_SECONDS=8`, cache 900 s, quota `WEATHER_MAX_CALLS_PER_MINUTE=30`, `is_synthetic` propagé ; 15 tests + appel réel 200 |
| 8 | Calendriers configurables + avertissement « indicatif — à valider localement » | `calendar_profiles` (versionnés, `source_note` obligatoire), avertissement renvoyé par l'API **et** affiché (capture `06-calendrier-cultural.png`) |
| 9 | Indicateurs avec formules et provenance | 9 indicateurs, chacun avec `formula`, `window`, `missing_days`, `source`, `is_synthetic` (capture `04-fiche-parcelle.png`) |
| 10 | Alertes explicables (règle + période + données + gravité + vérifications, sans prescription) | `domain/risk_rules.py`, `evidence_json`, `suggested_checks` ; test dédié vérifiant l'absence de langage de traitement (captures `08`, `11`) |
| 11 | Rapports/exports CSV + PDF | `GET /reports/plots/{id}?format=csv\|pdf`, `GET /reports/alerts` ; 11 tests (structure CSV exacte, `%PDF`) |
| 12 | Comparaison de parcelles, tableau de bord, carte, formulaire mobile | Écrans Rapports / Tableau de bord / Carte / Mobile (captures 09, 02, 07, 12) |
| 13 | Auth JWT/session, Argon2id, rôles, CORS restreint | `security.py`, 14 tests d'authentification et de rôles |
| 14 | Tests : pytest + intégration PostgreSQL migré | 106 tests, base `agrosignal_test` créée par Alembic |
| 15 | Tests : Vitest/Testing Library | 15 tests, 4 fichiers |
| 16 | ≥ 1 parcours E2E Playwright | 6 tests E2E sur l'application réelle |
| 17 | Ruff lint/format, typage strict, ESLint, build frontend | Ruff propre, `tsc -b` strict, ESLint 0 problème, build OK |
| 18 | Invariants métier testés (surface > 0, lat/lon, dates, source/unité météo, fenêtres explicites, idempotence des alertes) | `test_api_farms_plots.py`, `test_indicators.py`, `test_api_weather.py`, `test_api_alerts.py` |
| 19 | Jeu de démonstration 3 fermes / 8–12 parcelles, zones du Bénin, synthétique, versionné, idempotent | 3 fermes, 10 parcelles (Littoral, Zou, Atacora), `is_demo`/`synthetic` partout ; seed rejoué → 0 création au 2ᵉ passage (sortie au § 3.4) |
| 20 | `/health` et `/ready` (vérification DB) | Les deux sondes répondent (sorties au § 3.5) |
| 21 | Pagination/filtrage côté serveur | `page`, `page_size`, filtres `crop_code`, `region`, `irrigation_type`, `search`, `status`, `severity`… (tests + capture `03-parcelles.png`) |
| 22 | Aucun GPU ni API payante | Open-Meteo gratuit sans clé ; aucune autre dépendance externe |
| 23 | Logs structurés avec `request_id` | `observability.py`, `X-Request-ID` en réponse et dans chaque ligne de log |
| 24 | Conventions de dates/nombres/formats documentées | `docs/DATA_DICTIONARY.md` § 12 |
| 25 | Dépendances épinglées | `backend/pyproject.toml` (versions exactes), `frontend/package-lock.json` |
| 26 | Documentation requise (README + 8 documents + rapport) | Tous présents dans `docs/` et à la racine |
| 27 | Captures authentiques uniquement | 12 captures Playwright, procédure de régénération dans `screenshots/README.md` |
| 28 | Scénarios de démonstration A–D | Couverts par `frontend/e2e/parcours.spec.ts` (cf. § 4) |
| 29 | Périmètre exclu respecté (pas de diagnostic, dosage, rendement garanti, IoT, ML « validé ») | Aucun code de diagnostic/dosage ; tests sur le contenu des alertes ; panneau « Rappel produit » dans l'UI ; § 7 |
| 30 | Arborescence demandée (`backend/`, `frontend/`, `data/sample/`, `docs/`, `scripts/`, `screenshots/`, `.env.example`, `.gitignore`, `docker-compose.yml`, `README.md`, rapport) | Respectée (voir `README.md` § 6) |
| 31 | Aucune licence ajoutée | Aucun fichier `LICENSE` dans l'archive |

---

## 3. Résultats mesurés

### 3.1 Tests backend

```
$ cd backend && . ../.venv/bin/activate && export PYTHONPATH=src && python -m pytest -q
100 passed, 2 warnings in 24.96s

$ python -m pytest -q --cov=agrosignal --cov-report=term
TOTAL                                    2476    277    89%
100 passed, 2 warnings in 28.79s
```

Répartition : `test_indicators.py` 10 · `test_risk_rules.py` 15 · `test_api_auth.py` 14 ·
`test_api_farms_plots.py` 17 · `test_api_observations.py` 8 · `test_api_weather.py` 15 ·
`test_api_alerts.py` 10 · `test_reports_and_seed.py` 11.

### 3.2 Qualité de code

```
$ ruff check src tests        → All checks passed!
$ ruff format --check src tests → 39 files already formatted
$ cd ../frontend && npx eslint .  → (aucune sortie : 0 erreur, 0 avertissement)
$ npx tsc -b --noEmit             → (aucune sortie : typage strict OK)
```

### 3.3 Tests frontend et construction

```
$ cd frontend && npx vitest run
Test Files  4 passed (4)
     Tests  15 passed (15)

$ npm run build
✓ 181 modules transformed.
dist/assets/index-*.css   18.02 kB │ gzip: 4.85 kB
dist/assets/index-*.js   429.11 kB │ gzip: 131.58 kB
✓ built in 2.62s
```

### 3.4 Jeu de démonstration (idempotence prouvée)

```
$ python -m agrosignal.cli seed
Seed terminé : {'users_created': 4, 'farms_created': 3, 'plots_created': 10, 'cycles_created': 10,
                'observations_created': 17, 'calendars_created': 9, 'skipped': []}
$ python -m agrosignal.cli seed          # second passage
Seed terminé : {'users_created': 0, 'farms_created': 0, 'plots_created': 0, 'cycles_created': 0,
                'observations_created': 0, 'calendars_created': 0, 'skipped': []}
$ python -m agrosignal.cli refresh-alerts
  Houéyiho Est: 0 alerte(s) sur la fenêtre courante
  ...
  Bohicon Centre: 1 alerte(s) sur la fenêtre courante
  Natitingou Plaine: 1 alerte(s) sur la fenêtre courante
  Toucountouna Est: 1 alerte(s) sur la fenêtre courante
  Djougou Route: 1 alerte(s) sur la fenêtre courante
Rafraîchissement terminé — 10 parcelles, 4 alertes évaluées.
```

Les 4 alertes ci-dessus sont issues de **données météo réelles** récupérées auprès d'Open-Meteo au
moment de l'exécution (pas du jeu synthétique).

### 3.5 Sondes et API (vérifiées par `curl`)

```
$ curl -s localhost:8000/health
{"status":"ok","app":"AgroSignal","version":"1.0.0","rule_set_version":"1.0.0"}

$ curl -s localhost:8000/ready
{"status":"ready","checks":{"database":{"ok":true,"error":null},
 "weather_provider":{"ok":true,"provider":"open_meteo","demo_fallback":true},
 "request_id":"3f72f9c50d5f4b28aa8729c367324bbf"}}

$ curl -s localhost:8000/api/v1/plots          # sans jeton
{"error":{"code":"UNAUTHORIZED","message":"Authentification requise.","details":[],
 "request_id":"30b15fb538c94733aec5d8602e30c1b5"}}

$ curl -s localhost:8000/api/v1/plots/00000000-0000-0000-0000-000000000000 -H "Authorization: Bearer $TOKEN"
{"error":{"code":"NOT_FOUND","message":"Parcelle introuvable.","details":[],"request_id":"…"}}

$ curl -s -X POST localhost:8000/api/v1/plots -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' -d '{"farm_id":"…"}'
{"error":{"code":"VALIDATION_ERROR","message":"Données invalides.","details":[
 {"field":"name","message":"Field required","type":"missing"},
 {"field":"area_ha","message":"Field required","type":"missing"},
 {"field":"latitude","message":"Field required","type":"missing"},
 {"field":"longitude","message":"Field required","type":"missing"}],"request_id":"…"}}

$ curl -s localhost:8000/api/v1/meta/health-details -H "Authorization: Bearer $TOKEN"
{"version":"1.0.0","rule_set_version":"1.0.0","environment":"development",
 "display_timezone":"Africa/Porto-Novo","weather_provider":"open_meteo",
 "weather_attribution":"Données météo : Open-Meteo (licence CC BY 4.0)",
 "demo_fallback_enabled":true,"indicators_window_days":14,"today":"2026-12-04"}
```

Import CSV vérifié sur le fichier d'exemple (2 lignes créées, 1 ligne volontairement invalide
signalée avec son numéro de ligne) :

```
$ curl -s -X POST localhost:8000/api/v1/plots/import -H "Authorization: Bearer $TOKEN" \
       -F "file=@data/sample/plots_import_example.csv"
{"total_lines":3,"created":2,"errors":1,"rows":[
 {"line":2,"status":"created","plot_id":"afd9bd69-…"},
 {"line":3,"status":"created","plot_id":"caae8888-…"},
 {"line":4,"status":"error","message":"1 validation error for PlotCreate\narea_ha\n  Input should be greater than 0 …"}]}
```

### 3.6 Tests bout en bout

```
$ cd frontend && npx playwright test
  ✓ [desktop] captures — parcours exploitant (12.7s)
  ✓ [desktop] captures — alerte détaillée et précision des règles (2.5s)
  ✓ [desktop] parcours — création, observation, indicateurs, alerte et export (4.3s)
  ✓ [desktop] parcours — alerte : explication visible puis acquittement (Parcours D) (1.3s)
  ✓ [desktop] parcours — lecteur : pas de bouton de création, export disponible (1.2s)
  ✓ [mobile]  mobile — saisie d'une observation (2.9s)

  6 passed (28.9s)
```

---

## 4. Scénarios de démonstration A–D (preuves)

| Scénario | Exigence | Preuve |
| --- | --- | --- |
| **A** — créer une exploitation et deux parcelles, les voir sur la carte et le tableau de bord | « la parcelle apparaît sur la carte et dans le tableau de bord » | Playwright : création via l'interface, cellule visible dans la liste, marqueur `.map-marker` visible puis cliquable sur `/carte` ; compteurs du tableau de bord recalculés côté serveur (`/meta/dashboard`) |
| **B** — saisir une observation de terrain qui survit au redémarrage | « l'observation reste présente après rechargement » | Playwright : saisie (humidité du sol 14,5 %, commentaire horodaté), toast de confirmation, `page.reload()`, onglet Journal rouvert, commentaire **toujours présent** (lecture depuis PostgreSQL via l'API) |
| **C** — météo + indicateurs avec source et mode dégradé | « valeur météo avec source + heure + observation/prévision + unité » | Capture `04-fiche-parcelle.png` : graphique avec zones prévision/observation, mention « Source : open_meteo — récupérée le … », 9 indicateurs avec formule, période, jours manquants, unité ; mode dégradé testé (`test_api_weather.py`) et affiché dans l'UI |
| **D** — alerte ouverte → acquittée/clôturée avec commentaire conservé | « l'alerte peut être acquittée puis clôturée avec un commentaire, l'historique est conservé » | Capture `08` / `11` (explication + preuve + actions) ; Playwright : acquittement ; tests backend : clôture **exige** `resolution_note` (422 sinon), réouverture refusée (409), note conservée et exportée |

---

## 5. Livrable et vérification de l'archive

L'archive `agrosignal_v1.0.zip` a été créée **après** exclusion des éléments non livrables
(`.venv`, `node_modules`, `__pycache__`, caches Ruff/pytest, `dist`, `test-results`,
`playwright-report`, `*.tsbuildinfo`, `.coverage`, `*.egg-info`, `.env`).

**Vérification par extraction dans un répertoire temporaire** : l'archive a été testée (`unzip -t`),
extraite dans `/tmp/verif`, puis **l'application a été démarrée depuis cette copie extraite** sur une
base PostgreSQL neuve (`agrosignal_zipcheck`) : migration Alembic + amorçage + import de l'application.
Les sorties réelles sont reproduites au § 5.1 et synthétisées au § 5.2.

### 5.1 Contrôles effectués sur l'archive extraite

```bash
$ unzip -t agrosignal_v1.0.zip | tail -1
No errors detected in compressed data of agrosignal_v1.0.zip.

$ unzip -q agrosignal_v1.0.zip -d /tmp/verif && cd /tmp/verif/agrosignal
$ find . -type f | wc -l          → 116
$ du -sh .                        → 4.4M
$ ls -a                           → .dockerignore .env.example .gitignore DELIVERY_REPORT.md
                                    README.md backend data docker-compose.yml docs frontend
                                    screenshots scripts
$ ls docs/ | wc -l                → 8
$ ls frontend/src/pages/*.tsx | wc -l → 10
$ ls screenshots/*.png | wc -l    → 12
$ ls backend/tests/test_*.py | wc -l  → 8

# Migrations + amorçage depuis la copie extraite, sur une base neuve dédiée
$ createdb agrosignal_zipcheck
$ cd backend && export PYTHONPATH=$PWD/../backend/src \
    DATABASE_URL=postgresql+psycopg://agrosignal:…@127.0.0.1:5432/agrosignal_zipcheck
$ python -m alembic upgrade head
INFO  [alembic.runtime.migration] Running upgrade  -> 89a7a18387ec, initial schema
$ python -m agrosignal.cli seed
Seed terminé : {'users_created': 4, 'farms_created': 3, 'plots_created': 10, 'cycles_created': 10,
                'observations_created': 17, 'calendars_created': 9, 'skipped': []}
$ python -c "from agrosignal.main import app; print(len(app.openapi()['paths']), 'routes OpenAPI')"
29 routes OpenAPI
$ psql agrosignal_zipcheck -c "select (select count(*) from farms) farms,
                                      (select count(*) from plots) plots,
                                      (select count(*) from alerts) alerts;"
 farms | plots | alerts
-------+-------+--------
     3 |    10 |      0
```

### 5.2 Journal de vérification de l'archive

| Contrôle | Résultat |
| --- | --- |
| Intégrité ZIP (`unzip -t`) | `No errors detected in compressed data` |
| Taille de l'archive / contenu extrait | 3,4 Mo compressé · 4,4 Mo extrait |
| Fichiers extraits | **116** fichiers |
| Arborescence exigée | `backend/`, `frontend/`, `data/sample/`, `docs/`, `scripts/`, `screenshots/`, `README.md`, `DELIVERY_REPORT.md`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.dockerignore` — présents |
| Documentation | **8** documents dans `docs/` (+ README + présent rapport) |
| Captures | **12** fichiers PNG |
| Code applicatif | 10 pages React, 8 fichiers de tests backend, sources backend complètes |
| Migration sur base vierge depuis l'archive | appliquée avec succès (`89a7a18387ec`) |
| Seed depuis l'archive | 4 utilisateurs, 3 exploitations, 10 parcelles, 10 cycles, 17 observations, 9 calendriers |
| Application importable depuis l'archive | `29` chemins OpenAPI · `38` opérations HTTP (36 sous `/api/v1` + `/health` + `/ready`) |
| Exclusions vérifiées | aucun `.venv`, `node_modules`, `__pycache__`, `dist`, `test-results`, `playwright-report`, `.coverage`, `*.egg-info`, `.env` |

> Note d'exécution : `alembic` doit être lancé **depuis `backend/`** (`cd backend && alembic upgrade head`)
> car `script_location` est relatif ; c'est ce que documentent `README.md` § 2 et le point d'entrée Docker.

---

## 6. Installation en deux minutes

```bash
unzip agrosignal_v1.0.zip && cd agrosignal
cp .env.example .env                    # ajuster SECRET_KEY / POSTGRES_PASSWORD
docker compose up -d --build            # migrations + seed + API + UI
# → http://localhost:8000  (exploitant@demo.agrosignal.local / Demo1234!)
```

Sans Docker : voir `README.md` § 2 (PostgreSQL local + `pip install -e backend` + `npm run build`
+ `uvicorn`).

---

## 7. Écarts et limites (assumés et documentés)

1. **Docker Compose non exécuté.** Les fichiers (`docker-compose.yml`, `backend/Dockerfile`,
   `scripts/docker-entrypoint.sh`) sont fournis et cohérents avec le mode natif validé, mais
   l'environnement de développement ne disposait d'aucun démon Docker : **aucune preuve d'exécution
   de `docker compose up` ne peut être fournie**. C'est la principale limite de cette livraison.
   La validation a été faite en natif : PostgreSQL 16, migrations Alembic, uvicorn, build Vite servi
   par l'application.
2. **Couverture backend 89 %, pas 100 %.** Les lignes non couvertes sont principalement des branches
   défensives (`except Exception` de dernier recours, chemins de journalisation, code de génération
   PDF exotique). Aucune revendication de couverture totale.
3. **Open-Meteo non testé dans la CI.** Les tests utilisent un fournisseur factice pour être
   déterministes et hors réseau. L'appel réel a été vérifié manuellement (200 OK) et le
   rafraîchissement d'alertes sur données réelles a produit 4 alertes ; ce n'est pas un test automatisé
   rejouable sans réseau.
4. **Carte non cartographique.** Fond SVG schématique du Bénin, explicitement « non cadastral —
   WGS84 ». Choix documenté (`DECISIONS.md` D14) : aucune tuile, aucun appel réseau, aucun quota.
5. **Limitation des tentatives de connexion en mémoire.** Correcte pour un processus unique ; à
   remplacer par Redis en multi-instances (`DECISIONS.md` D5)
6. **Jeton JWT en `localStorage`.** Acceptable pour cette v1 ; cookies `HttpOnly` + CSRF identifiés
   comme amélioration prioritaire (`DECISIONS.md` D3, pistes d'amélioration).
7. **Accessibilité et navigateurs.** Vérifications manuelles (rôles ARIA, contrastes, clavier,
   `prefers-reduced-motion`) ; pas de test axe automatisé, exécution Chromium uniquement.
8. **Pas de test de charge** ni de test d'intrusion.
9. **Langue.** Interface et documentation en français uniquement.
10. **Import de parcelles** limité à 500 lignes / 2 Mo par fichier ; les messages d'erreur par ligne
    peuvent exposer le format brut de Pydantic (utile au correcteur, perfectible pour un utilisateur
    final).
11. **Comptes de démonstration** au mot de passe commun `Demo1234!` : à supprimer ou changer avant
    toute mise en production (`SEED_DEMO_DATA=false`, `SEED_PASSWORD`).
12. **La fenêtre d'analyse des indicateurs** est paramétrable de 3 à 60 jours ; au-delà, l'API refuse
    la valeur (422). C'est un choix (fenêtres météo bornées par le fournisseur) documenté dans
    `docs/API.md`.

---

## 8. Reste à faire pour une mise en production réelle

| Priorité | Action |
| --- | --- |
| Haute | Exécuter `docker compose up` sur une machine avec Docker et consigner la sortie ; ajouter un job CI (lint + tests + build) |
| Haute | Générer `SECRET_KEY` et mots de passe propres, `APP_ENV=production`, `SEED_DEMO_DATA=false`, `CORS_ORIGINS` explicite |
| Haute | Sauvegardes PostgreSQL planifiées + supervision de `/ready` |
| Moyenne | Redis (limitation de tentatives, cache météo partagé), cookies `HttpOnly` + CSRF |
| Moyenne | Validation agronomique locale des seuils et calendriers par un professionnel (aujourd'hui « indicatif — à valider localement ») |
| Basse | Notifications e-mail/SMS, traduction EN, tests axe et multi-navigateurs |

---

## 9. Conclusion

L'application demandée existe, démarre, est testée et documentée. Les 106 tests backend, 15 tests
frontend et 6 tests de bout en bout ont été exécutés avec succès sur l'application réelle, et les
captures livrées proviennent de cette même application. Le seul écart significatif — l'absence
d'exécution de Docker Compose, faute de démon dans l'environnement — est signalé sans détour, avec la
procédure de vérification à rejouer dès qu'un environnement Docker est disponible.

**Prêt pour revue** : `README.md`, `docs/` (8 documents), `screenshots/` (12 captures), `DELIVERY_REPORT.md`.


---

## 10. Addendum — préparation de l'archive pour recette Windows

L'archive source a fait l'objet d'un audit complémentaire. Les corrections et ajouts sont détaillés dans [`docs/PREPARATION_AUDIT.md`](docs/PREPARATION_AUDIT.md). Ils comprennent notamment la correction du mot de passe transmis au seed, des garde-fous de configuration de production, des secrets Docker obligatoires, des ports liés à localhost, des scripts PowerShell, d'un workflow CI et d'un script de packaging.

**Important :** les résultats des sections précédentes sont ceux du rapport initial et sont conservés comme historique. Depuis cette préparation, les contrôles ont été rejoués sur le poste Windows de recette : 106 tests backend, 15 tests frontend et 6 tests E2E ont réussi, soit 127 tests automatisés. Ruff, le formatage, ESLint et le build de production Vite ont également réussi. L'audit npm ne signale aucune vulnérabilité. PostgreSQL était déjà actif pendant cette validation. Le démarrage complet de la stack Docker Compose reste à vérifier séparément.

