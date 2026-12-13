# Dictionnaire de données — AgroSignal 1.0.0

Base : **PostgreSQL 16**, schéma public, migration initiale `89a7a18387ec`.
Tous les identifiants sont des `UUID v4`. Tous les horodatages sont stockés en **UTC**
(`timestamptz`), les dates sans heure en `date`.

## 1. Conventions générales

| Élément | Convention |
| --- | --- |
| Identifiants | UUID v4 (`uuid.uuid4`), jamais d'entier auto-incrémenté exposé |
| Horodatages | `timestamptz` en UTC, suffixe `_at` (`created_at`, `observed_at`, `acknowledged_at`, `closed_at`) |
| Dates calendaires | `date` (pas de fuseau), suffixe `_date` ou `_on` (`planting_date`, `observed_on`) |
| Booléens | préfixe `is_` (`is_demo`, `is_active`, `is_synthetic`) sauf `forecast_flag` (convention météo) |
| Énumérations | `StrEnum` Python, stockées via `enum_col()` (valeurs en minuscules, pas les noms) |
| Montants/quantités | `Numeric` (jamais `float` en base) ; arrondis à l'affichage |
| Flexibilité | `JSONB` pour les charges hétérogènes (`value_json`, `evidence_json`, `stages_json`) |
| Suppression | `ON DELETE CASCADE` parcelle → cycles/observations/alertes ; exploitation → parcelles |

## 2. `users`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | Identifiant |
| `email` | varchar(255) | NOT NULL, UNIQUE, index | Identifiant de connexion (unicité insensible à la casse applicative) |
| `full_name` | varchar(160) | NOT NULL | Nom affiché |
| `password_hash` | varchar(255) | NOT NULL | Argon2id (`$argon2id$…`), jamais renvoyé par l'API |
| `role` | enum `user_role` | NOT NULL | `admin` \| `operator` \| `reader` |
| `is_active` | boolean | NOT NULL, défaut `true` | Compte désactivé = connexion refusée |
| `is_demo` | boolean | NOT NULL, défaut `false` | Compte du jeu de démonstration |
| `created_at` | timestamptz | NOT NULL | Création |

## 3. `farms`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | |
| `name` | varchar(160) | NOT NULL, index, UNIQUE(`owner_id`,`name`) | Nom de l'exploitation |
| `owner_id` | uuid | FK `users.id` ON DELETE CASCADE | Propriétaire (détermine la portée des droits) |
| `region` | varchar(120) | NOT NULL, index | Région administrative (ex. `LITTORAL`, `ATACORA`) |
| `country_code` | char(2) | NOT NULL, défaut `BJ` | Code ISO 3166-1 alpha-2 |
| `is_demo` | boolean | NOT NULL | Donnée fictive |
| `created_at` | timestamptz | NOT NULL | |

## 4. `plots`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | |
| `farm_id` | uuid | FK `farms.id` ON DELETE CASCADE, UNIQUE(`farm_id`,`name`) | Rattachement |
| `name` | varchar(160) | NOT NULL, index | Nom de la parcelle |
| `area_ha` | numeric(10,4) | NOT NULL, **CHECK > 0** | Superficie en **hectares**, 4 décimales |
| `latitude` | numeric(9,6) | NOT NULL, **CHECK −90…90** | WGS84 décimal |
| `longitude` | numeric(9,6) | NOT NULL, **CHECK −180…180** | WGS84 décimal |
| `soil_type` | varchar(80) | NULL | Texte libre (ex. `argileux`) |
| `irrigation_type` | enum `irrigation_type` | NULL | `rain_fed` \| `drip` \| `furrow` \| `sprinkler` \| `manual` |
| `active_cycle_id` | uuid | FK `crop_cycles.id` (usage différé), NULL | Cycle courant |
| `is_demo` | boolean | NOT NULL | |
| `created_at` | timestamptz | NOT NULL | |

Index spatial simple : `ix_plots_lat_lon(latitude, longitude)` (suffisant pour la carte).

## 5. `crop_cycles`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | |
| `plot_id` | uuid | FK `plots.id` ON DELETE CASCADE | |
| `crop_code` | varchar(40) | NOT NULL, index | `maize`, `rice`, `tomato`, `pepper`, `cotton`, `soybean` |
| `variety` | varchar(120) | NULL | Variété déclarée |
| `planting_date` | date | NOT NULL, index | Date de plantation |
| `expected_harvest_date` | date | NULL, **doit être ≥ `planting_date`** (contrôle service) | Récolte prévisionnelle |
| `growth_stage` | varchar(60) | NULL | Stade déclaré (le stade calculé vient du calendrier) |
| `status` | enum `crop_cycle_status` | NOT NULL | `active` \| `harvested` \| `abandoned` |
| `calendar_profile_id` | uuid | FK `calendar_profiles.id` | Profil appliqué |
| `is_demo` | boolean | NOT NULL | |
| `created_at` | timestamptz | NOT NULL | |

## 6. `field_observations`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | |
| `plot_id` | uuid | FK `plots.id` ON DELETE CASCADE, index | |
| `crop_cycle_id` | uuid | FK `crop_cycles.id`, NULL | Cycle au moment de la saisie |
| `observed_at` | timestamptz | NOT NULL, index | Horodatage de l'observation (UTC) |
| `observation_type` | enum `observation_type` | NOT NULL | `crop_condition` \| `soil_moisture` \| `rainfall` \| `pest_symptom` \| `irrigation` \| `field_work` \| `other` |
| `value_json` | jsonb | NOT NULL, défaut `{}` | Charge typée (voir § 6.1) |
| `notes` | text | NULL | Commentaire libre |
| `photo_key` | varchar(255) | NULL | **Référence** d'image, jamais de contenu binaire en base (non utilisé par l'UI en v1) |
| `external_ref` | varchar(120) | UNIQUE, NULL | Clé d'idempotence du jeu de démonstration |
| `created_by` | uuid | FK `users.id` | Auteur |
| `is_demo` | boolean | NOT NULL | |
| `created_at` | timestamptz | NOT NULL | |

### 6.1 Formes de `value_json`

| Type | Forme | Validation |
| --- | --- | --- |
| `soil_moisture` | `{"numeric": 18.5, "unit": "%"}` | numérique ≥ 0 requis, unité `%` |
| `rainfall` | `{"numeric": 8.0, "unit": "mm"}` | numérique ≥ 0 requis |
| `irrigation` | `{"numeric": 12, "unit": "mm"}` | numérique ≥ 0 (volume/durée selon unité) |
| `crop_condition` | `{"condition": "bon", "severity": 1}` | condition ∈ {`bon`,`moyen`,`mauvais`}, gravité 1–5 |
| `pest_symptom` | `{"condition": "chenilles", "severity": 3, "text": "…"}` | condition + gravité 1–5 |
| `field_work` / `other` | `{"text": "Désherbage manuel"}` | texte non vide |

## 7. `weather_records`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | |
| `location_key` | varchar(40) | NOT NULL, index | Clé de localité `lat,lon` arrondie à 2 décimales |
| `observed_on` | date | NOT NULL, index | Jour concerné |
| `source` | enum `weather_source` | NOT NULL | `open_meteo` \| `demo_dataset` \| `manual` |
| `temperature_min` / `temperature_max` | numeric(5,2) | NULL, **CHECK max ≥ min** | °C |
| `precipitation_mm` | numeric(7,2) | NULL, **CHECK ≥ 0** | mm/jour |
| `humidity_pct` | numeric(5,2) | NULL | % |
| `wind_speed_kmh` | numeric(5,2) | NULL | km/h |
| `forecast_flag` | boolean | NOT NULL | `false` = observation, `true` = prévision |
| `is_synthetic` | boolean | NOT NULL | Série générée (démo) |
| `fetched_at` | timestamptz | NOT NULL | Date de récupération auprès du fournisseur |

Unicité : `(location_key, observed_on, forecast_flag, source)` — le même jour peut coexister en
observation et en prévision, mais jamais deux fois pour la même source.

## 8. `alerts`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | |
| `plot_id` | uuid | FK `plots.id` ON DELETE CASCADE, index | |
| `rule_code` | varchar(60) | NOT NULL, index | `RAIN_HEAVY_FORECAST_72H`, `DRY_SPELL`, `HEAT_STRESS_FORECAST`, `COLD_NIGHT_FORECAST`, `OBSERVATION_NEEDS_CHECK`, `SOIL_MOISTURE_LOW` |
| `rule_version` | varchar(20) | NOT NULL | Version du jeu de règles au moment du déclenchement |
| `severity` | enum `alert_severity` | NOT NULL | `low` \| `medium` \| `high` |
| `status` | enum `alert_status` | NOT NULL | `open` \| `acknowledged` \| `closed` |
| `title` | varchar(200) | NOT NULL | Titre lisible |
| `explanation` | text | NOT NULL | Explication en langage naturel (règle, période, données) |
| `evidence_json` | jsonb | NOT NULL | Preuve : règle, formule, version, période, valeurs/observations utilisées |
| `window_start` / `window_end` | date | NOT NULL | Fenêtre temporelle évaluée |
| `suggested_checks` | jsonb | NOT NULL | Liste d'actions de vérification (jamais de prescription) |
| `created_at` | timestamptz | NOT NULL | |
| `acknowledged_at` / `acknowledged_by` | timestamptz / uuid | NULL | Acquittement |
| `closed_at` | timestamptz | NULL | Clôture |
| `resolution_note` | text | NULL, **obligatoire à la clôture** (contrôle API) | Motif conservé dans l'historique |

**Idempotence** : `UNIQUE(plot_id, rule_code, window_start, window_end)` (`uq_alerts_rule_window`).
Index de lecture : `ix_alerts_plot_status`, `ix_alerts_status_created`.

## 9. `calendar_profiles`

| Colonne | Type | Contraintes | Description |
| --- | --- | --- | --- |
| `id` | uuid | PK | |
| `crop_code` | varchar(40) | NOT NULL, index | Culture |
| `crop_label` | varchar(120) | NOT NULL | Libellé français |
| `region_code` | varchar(40) | NOT NULL, index | Zone agro-écologique (`LITTORAL`, `ZOU`, `ATACORA`…) |
| `stages_json` | jsonb | NOT NULL | `[{"code","label","start_day","end_day"}]` |
| `thresholds_json` | jsonb | NOT NULL | Seuils indicatifs associés |
| `source_note` | text | NOT NULL, **CHECK longueur > 0** | Provenance + mention « à valider localement » |
| `version` | varchar(20) | NOT NULL | Version du profil |
| `is_demo` | boolean | NOT NULL, défaut `true` | |
| `created_at` | timestamptz | NOT NULL | |

Unicité : `(crop_code, region_code, version)`.

## 10. Énumérations exposées

`GET /api/v1/meta/enums` renvoie les libellés français de : rôles, types d'irrigation, statuts de
cycle, types d'observation, gravités, statuts d'alerte, cultures, régions, sources météo. Toute
évolution d'énumération est **additive** et versionnée dans ce document.

## 11. Jeu de données de démonstration (`data/sample/`, `services/seed_data.py`)

| Élément | Volume | Marquage |
| --- | --- | --- |
| Utilisateurs | 4 (1 par rôle + 1 second opérateur) | `is_demo = true` |
| Exploitations | 3 (`Exploitation Houéyiho (démo)`, `Coopérative Zou (démo)`, `Ferme Natitingou (démo)`) | `is_demo = true` |
| Parcelles | 10 (Littoral, Zou, Atacora) | `is_demo = true` |
| Cycles culturaux | 10 (maïs, riz, tomate, piment, soja, coton) | `is_demo = true` |
| Observations | 17 | `is_demo = true`, `external_ref` unique |
| Profils de calendrier | 9 | `is_demo = true` |
| Série météo synthétique | 10 localités × 370 jours | `meta.synthetic = true` dans `data/sample/weather_demo.json` |

Le jeu est **versionné** (fichiers du dépôt) et **idempotent** : `python -m agrosignal.cli seed`
exécuté deux fois renvoie `{'users_created': 0, …, 'skipped': []}` au second passage (preuve dans
`docs/TEST_PLAN.md`).

## 12. Formats exposés par l'API (conventions)

| Élément | Format |
| --- | --- |
| Dates | ISO 8601 UTC, suffixe `Z` (`2026-12-04T09:00:00Z`) |
| Dates calendaires | `AAAA-MM-JJ` |
| Nombres décimaux | JSON number ; arrondis d'affichage côté client (2 décimales, `,` français) |
| Surfaces | hectares, 4 décimales en base, affichage `« 2,40 ha »` |
| Coordonnées | WGS84 décimaux, 6 décimales en base, affichage `6,3654° N, 2,4183° E` |
| Fuseau d'affichage | `Africa/Porto-Novo` (UTC+1) côté interface ; stockage et API toujours en UTC |
| Pagination | `{items, page, page_size, total, pages}`, `page_size` ≤ 100 |
| Erreurs | `{"error": {"code", "message", "details", "request_id"}}` |
