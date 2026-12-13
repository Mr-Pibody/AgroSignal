# Référence API — AgroSignal 1.0.0

Base : `/api/v1` (hors sondes). Documentation interactive générée : `/docs` (Swagger UI) et
`/redoc`. Le schéma OpenAPI est servi sur `/openapi.json`.

## 1. Principes

- **Authentification** : `Authorization: Bearer <jwt>` sauf `POST /auth/login`, `/health`, `/ready`,
  `/openapi.json`, `/docs`, `/redoc`. Jeton valable `ACCESS_TOKEN_TTL_MINUTES` (480 min par défaut).
- **Versionnement** : tout est sous `/api/v1` ; toute rupture de contrat passe par `/api/v2`.
- **Pagination** : paramètres `page` (≥ 1) et `page_size` (1–100, défaut 20). Réponse :
  `{items, page, page_size, total, pages}`.
- **Erreurs** : format unique, jamais de trace interne.
  ```json
  {"error": {"code": "VALIDATION_ERROR", "message": "Données invalides.",
             "details": [{"field": "area_ha", "message": "doit être > 0"}],
             "request_id": "46c57a61244e40f59a84ab6bdbceddad"}}
  ```
- **Traçabilité** : chaque réponse porte `X-Request-ID` ; la même valeur figure dans les logs
  structurés et dans l'enveloppe d'erreur.

### Codes d'erreur

| Code | HTTP | Situation |
| --- | --- | --- |
| `VALIDATION_ERROR` | 422 | Champ manquant/invalide, incohérence métier (surface ≤ 0, latitude hors bornes, dates incohérentes…) |
| `UNAUTHORIZED` | 401 | Jeton absent, expiré ou invalide |
| `FORBIDDEN` | 403 | Rôle insuffisant (ex. lecteur qui tente une écriture) ou donnée hors de sa portée |
| `NOT_FOUND` | 404 | Ressource inexistante **ou non accessible** (pas de fuite d'existence) |
| `CONFLICT` | 409 | Doublon (nom de parcelle déjà utilisé), transition de statut interdite (réouverture d'une alerte clôturée) |
| `RATE_LIMITED` | 429 | Trop de tentatives de connexion |
| `WEATHER_UNAVAILABLE` | 503 | Fournisseur météo indisponible **et** repli démo désactivé |
| `INTERNAL_ERROR` | 500 | Erreur non prévue (journalisée avec `request_id`) |

## 2. Authentification

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `POST` | `/auth/login` | — | `{email, password}` → `{access_token, token_type, expires_in, user}` |
| `GET` | `/auth/me` | authentifié | Profil courant (utilisé au démarrage de la SPA) |

```bash
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'content-type: application/json' \
  -d '{"email":"exploitant@demo.agrosignal.local","password":"Demo1234!"}'
```

Limitation : 8 tentatives par IP et par fenêtre de 300 s (`LOGIN_RATE_LIMIT_ATTEMPTS` / `LOGIN_RATE_LIMIT_WINDOW_SECONDS`), réponse `429`.

## 3. Exploitations — `/farms`

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `GET` | `/farms` | lecteur | Liste paginée (`search`), filtrée selon la portée du compte |
| `POST` | `/farms` | opérateur/admin | `{name, region, country_code}` |
| `GET` | `/farms/{farm_id}` | lecteur | Détail + nombre de parcelles |
| `PATCH` | `/farms/{farm_id}` | propriétaire/admin | Mise à jour partielle |
| `DELETE` | `/farms/{farm_id}` | admin | Suppression en cascade des parcelles |

## 4. Parcelles — `/plots`

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `GET` | `/plots` | lecteur | Filtres serveur : `farm_id`, `crop_code`, `region`, `irrigation_type`, `search`, pagination |
| `POST` | `/plots` | opérateur | `{farm_id, name, area_ha, latitude, longitude, soil_type?, irrigation_type?, crop_code?, planting_date?, expected_harvest_date?, variety?, growth_stage?}` |
| `GET` | `/plots/{plot_id}` | lecteur | Détail |
| `PATCH` | `/plots/{plot_id}` | opérateur propriétaire | Mise à jour partielle |
| `DELETE` | `/plots/{plot_id}` | admin | Suppression en cascade |
| `POST` | `/plots/import` | opérateur | `multipart/form-data` fichier CSV `;` → rapport **par ligne** `{total_lines, created, errors, rows[]}` |
| `POST` | `/plots/{plot_id}/cycles` | opérateur | Nouveau cycle cultural (devient le cycle actif) |
| `GET` | `/plots/{plot_id}/calendar` | lecteur | Calendrier indicatif : stades, dates estimées, stade courant, avertissements |
| `GET` | `/plots/{plot_id}/indicators` | lecteur | Indicateurs calculés (`window_days` 3–60, `force_refresh`) |
| `GET` | `/plots/{plot_id}/overview` | lecteur | Agrégat écran fiche : parcelle, cycle, calendrier, météo, indicateurs, seuils, alertes, compteurs |

### Invariants vérifiés côté API et en base

- `area_ha > 0` (arrondi 4 décimales, affichage en hectares) ;
- `-90 ≤ latitude ≤ 90`, `-180 ≤ longitude ≤ 180` ;
- `expected_harvest_date ≥ planting_date` ;
- unicité `(farm_id, name)` — un doublon renvoie `409 CONFLICT`.

### Import CSV de parcelles

En-tête attendu (séparateur `;`, décimales avec point), colonnes obligatoires en gras :
**`farm_name`** ; **`plot_name`** ; **`area_ha`** ; **`latitude`** ; **`longitude`** ;
`soil_type` ; `irrigation_type` ; `crop_code` ; `variety` ; `planting_date` ;
`expected_harvest_date` ; `growth_stage`.

L'exploitation est désignée par son **nom** et doit appartenir au compte connecté (sinon la ligne est
refusée avec un message explicite). Les lignes invalides n'interrompent pas l'import : elles sont
listées avec leur numéro de ligne et leur message (limite : 500 lignes, 2 Mo, UTF-8).
Un fichier d'exemple — dont une ligne volontairement invalide — est fourni :
`data/sample/plots_import_example.csv`.

## 5. Observations — `/plots/{plot_id}/observations`

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `GET` | `/plots/{id}/observations` | lecteur | Filtres `observation_type`, `date_from`, `date_to`, `order` (`desc` par défaut), pagination |
| `POST` | `/plots/{id}/observations` | opérateur | `{observed_at, observation_type, value, notes?}` |
| `GET` | `/plots/{id}/observations/{obs_id}` | lecteur | Détail |
| `DELETE` | `/plots/{id}/observations/{obs_id}` | auteur/admin | Suppression |

Formes de `value` (validées) : `{"numeric": 18.5, "unit": "%"}`, `{"condition": "bon", "severity": 1}`,
`{"text": "Désherbage manuel"}` — voir `DATA_DICTIONARY.md` § 6.1.

## 6. Météo — `/weather`

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `GET` | `/weather/forecast?lat&lon&days` | lecteur | Prévisions journalières (≤ 16 jours) |
| `GET` | `/weather/history?lat&lon&start&end` | lecteur | Historique (cache base + fournisseur, ≤ 92 jours) |
| `GET` | `/weather/status` | lecteur | État du service, fournisseur actif, repli démo |

Chaque point renvoie : `date`, `precipitation_mm`, `temperature_min`, `temperature_max`,
`humidity_pct`, `wind_speed_kmh`, `forecast`, `source`, `is_synthetic` — plus un bloc `meta`
(`source`, `fetched_at`, `is_synthetic`, `coverage_pct`, `attribution`).

## 7. Alertes — `/alerts`

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `GET` | `/alerts` | lecteur | Filtres `status`, `severity`, `plot_id`, `farm_id`, `rule_code`, `date_from`, `date_to`, pagination |
| `GET` | `/alerts/{alert_id}` | lecteur | Détail + explication + preuve |
| `GET` | `/alerts/rules` | lecteur | Catalogue des règles actives (code, version, gravité, formule, entrées) |
| `GET` | `/alerts/summary/counts` | lecteur | Compteurs par statut et gravité |
| `POST` | `/alerts/plots/{plot_id}/refresh` | opérateur | Réévalue les règles → `{triggered, total_open, alerts[]}` (idempotent) |
| `PATCH` | `/alerts/{alert_id}` | opérateur | `{status: "acknowledged"}` ou `{status: "closed", resolution_note: "…"}` |

Règles de transition :

- `open → acknowledged` (enregistre `acknowledged_at`, `acknowledged_by`) ;
- `open|acknowledged → closed` **exige** `resolution_note` (sinon `422`) ; la note reste dans
  l'historique et l'export ;
- `closed → *` renvoie `409 CONFLICT` (l'historique est immuable) ;
- rejouer `refresh` sur la même fenêtre ne crée pas de doublon (contrainte unique en base).

## 8. Rapports — `/reports`

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `GET` | `/reports/plots/{plot_id}?format=csv\|pdf` | lecteur | Journal de terrain (CSV, séparateur paramétrable) ou rapport lisible (PDF) |
| `GET` | `/reports/alerts?status=` | lecteur | Export CSV des alertes filtrées |

Le CSV commence par un bloc d'en-tête `#` (parcelle, surface en hectares, coordonnées, fuseau,
date de génération UTC, mention « données de démonstration »), suivi de deux sections : journal puis
alertes, avec une ligne d'avertissement finale. Les exports indiquent la source météo utilisée.

## 9. Méta — `/meta`

| Méthode | Chemin | Rôle | Description |
| --- | --- | --- | --- |
| `GET` | `/meta/enums` | authentifié | Libellés français des énumérations |
| `GET` | `/meta/crops-in-use` | authentifié | Cultures et régions réellement présentes |
| `GET` | `/meta/dashboard` | authentifié | `{farms, plots, area_ha, open_alerts, observations_last_7_days, demo_data}` |
| `GET` | `/meta/health-details` | authentifié | Configuration publique sans secret (version, fuseau, fournisseur, attribution) |

## 10. Sondes

| Méthode | Chemin | Description |
| --- | --- | --- |
| `GET` | `/health` | Vivacité — ne contacte aucune dépendance : `{"status":"ok","app":"AgroSignal","version":"1.0.0","rule_set_version":"1.0.0"}` |
| `GET` | `/ready` | Préparation — `SELECT 1` + état fournisseur : `{"status":"ready","checks":{…},"request_id":"…"}`, HTTP 503 si la base est indisponible |

## 11. Exemples vérifiés

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login -H 'content-type: application/json' \
  -d '{"email":"exploitant@demo.agrosignal.local","password":"Demo1234!"}' | jq -r .access_token)

curl -s localhost:8000/api/v1/plots?page_size=3 -H "Authorization: Bearer $TOKEN"
curl -s localhost:8000/api/v1/plots/$PLOT/overview -H "Authorization: Bearer $TOKEN"
curl -s -X POST localhost:8000/api/v1/alerts/plots/$PLOT/refresh -H "Authorization: Bearer $TOKEN"
curl -s -o rapport.pdf "localhost:8000/api/v1/reports/plots/$PLOT?format=pdf" -H "Authorization: Bearer $TOKEN"
```

Sans jeton, `/api/v1/plots` renvoie :

```json
{"error":{"code":"UNAUTHORIZED","message":"Authentification requise.","details":[],"request_id":"…"}}
```
