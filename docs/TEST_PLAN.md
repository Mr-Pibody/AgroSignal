# Plan de test — AgroSignal 1.0.0

Tous les résultats de ce document proviennent d'**exécutions réelles** dans l'environnement de
développement : PostgreSQL 16 natif (`127.0.0.1:5432`), Python 3.13, Node 20, Chromium 141
(Playwright). Aucun résultat n'est extrapolé.

## 1. Stratégie

| Niveau | Outil | Portée | Volume |
| --- | --- | --- | --- |
| Unitaire (domaine pur) | pytest | indicateurs, règles, fenêtres, jours manquants | 25 tests |
| Intégration API | pytest + FastAPI `TestClient` + PostgreSQL migré | auth, RBAC, CRUD, invariants, pagination, imports, exports | 64 tests |
| Rapports & amorçage | pytest | CSV (structure et contenu), PDF (en-tête `%PDF`), idempotence du seed | 11 tests |
| Composants UI | Vitest + Testing Library | formats, badges, carte d'alerte, graphique, formulaire, connexion | 15 tests |
| Bout en bout | Playwright (Chromium) | parcours A–D sur l'application réellement servie | 6 tests |

Les tests d'intégration n'utilisent **pas** SQLite : la base de test `agrosignal_test` est créée par
`alembic upgrade head`, ce qui valide aussi la migration.

## 2. Commandes reproductibles

```bash
# Backend (PostgreSQL démarré, base agrosignal_test disponible)
cd backend
. ../.venv/bin/activate && export PYTHONPATH=src
python -m pytest -q                                   # 100 passed
python -m pytest -q --cov=agrosignal --cov-report=term-missing   # 89 %
ruff check src tests && ruff format --check src tests

# Frontend
cd frontend
npx vitest run                                        # 15 passed (4 files)
npx eslint .                                          # 0 problème
npm run build                                         # tsc -b + vite build

# Bout en bout (application servie sur :8000)
npx playwright test                                   # 6 passed
```

## 3. Résultats mesurés (dernière exécution)

| Commande | Résultat |
| --- | --- |
| `python -m pytest -q` | **100 passed**, 2 warnings (dépréciations tierces) |
| `python -m pytest --cov=agrosignal` | **89 %** de couverture de lignes |
| `ruff check src tests` | `All checks passed!` |
| `ruff format --check src tests` | `39 files already formatted` |
| `npx vitest run` | **15 passed** (Test Files 4 passed) |
| `npx eslint .` | 0 erreur, 0 avertissement |
| `npm run build` | `✓ built in ~2,7 s` — bundle JS ≈ 429 kB (gzip ≈ 132 kB), CSS ≈ 18 kB (gzip ≈ 4,9 kB) |
| `npx playwright test` | **6 passed** (5 desktop + 1 mobile), ≈ 29 s |

### Répartition des 100 tests backend

| Fichier | Tests | Contenu |
| --- | --- | --- |
| `test_indicators.py` | 10 | Cumuls, jours consécutifs secs, fenêtres, jours manquants **jamais** remplacés par zéro, couverture, prévisions séparées, unités |
| `test_risk_rules.py` | 15 | Déclenchement/non-déclenchement des 6 règles, versions, gravités, preuves, absence de prescription dans les actions suggérées |
| `test_api_auth.py` | 14 | Connexion, jeton invalide/expiré, `/me`, rôles, limitation des tentatives (429), mot de passe erroné, compte inactif |
| `test_api_farms_plots.py` | 17 | CRUD, portée par propriétaire, invariants (surface > 0, lat/lon bornés, dates cohérentes), 409 doublons, pagination/filtres serveur, import CSV (dont lignes en erreur) |
| `test_api_observations.py` | 8 | Validation par type, horodatage UTC, auteur, persistance, filtres, suppression, 403 inter-rôles |
| `test_api_weather.py` | 15 | Adapter (fake provider), cache, mode dégradé étiqueté, métadonnées de provenance, `/status`, indisponibilité → 503 |
| `test_api_alerts.py` | 10 | Idempotence (règle, parcelle, fenêtre), acquittement, clôture motivée obligatoire, réouverture → 409, filtres, catalogue de règles |
| `test_reports_and_seed.py` | 11 | En-tête CSV, contenu des sections, échappement, PDF (`%PDF`), seed exécuté deux fois (0 création au second passage) |

### 15 tests frontend

| Fichier | Tests | Contenu |
| --- | --- | --- |
| `src/lib/format.test.ts` | 5 | Dates `Africa/Porto-Novo`, nombres fr-FR, hectares, coordonnées N/S/E/W, libellés de gravité |
| `src/components/components.test.tsx` | 4 | Carte d'alerte (règle, version, fenêtre, preuve, vérifications), badges, graphique météo (unités, légende, source), état vide |
| `src/components/ObservationForm.test.tsx` | 3 | Champ numérique obligatoire, refus des valeurs négatives, envoi valide (corps JSON vérifié) + confirmation |
| `src/pages/Login.test.tsx` | 3 | Comptes de démonstration, validation client, message d'erreur API affiché |

### 6 tests bout en bout (Playwright)

| Test | Couverture |
| --- | --- |
| `parcours.spec.ts` — création/observation/indicateurs/export | **Parcours A** (exploitation + parcelle créées, visibles en liste et sur la carte), **Parcours B** (observation enregistrée puis toujours présente après `reload()`), **Parcours C** (indicateurs + couverture météo + source affichés, avertissement « à valider localement » sur le calendrier), export CSV téléchargé avec extension `.csv` |
| `parcours.spec.ts` — alerte (Parcours D) | Explication, preuve et actions de vérification visibles ; acquittement si l'alerte est ouverte |
| `parcours.spec.ts` — rôle lecteur | Aucun bouton de création pour un lecteur, exports disponibles |
| `captures.spec.ts` ×2 | Parcours de captures sur 11 écrans (voir `screenshots/`) |
| `parcours.mobile.spec.ts` | Formulaire d'observation utilisable en 390 × 844, barre de navigation adaptée |

## 4. Cas limites explicitement testés

| Cas | Comportement attendu (vérifié) |
| --- | --- |
| Jour météo manquant | Compté dans `missing_days`, **jamais** transformé en 0 ; interrompt les séries consécutives |
| Série météo entièrement synthétique | `is_synthetic = true` propagé jusqu'à l'API et l'affichage |
| Fournisseur météo indisponible, repli activé | Réponse servie avec `source = synthetic_demo` + avertissement ; jamais silencieux |
| Fournisseur indisponible, repli désactivé | `503 WEATHER_UNAVAILABLE` |
| Surface = 0 ou négative | `422` (API) **et** `CHECK` en base |
| Latitude > 90 / longitude > 180 | `422` + `CHECK` en base |
| `expected_harvest_date < planting_date` | `422` |
| Rejouer `refresh` sur la même fenêtre | 0 doublon (contrainte unique) |
| Clôture sans note | `422` |
| Réouverture d'une alerte clôturée | `409` |
| Accès à la parcelle d'un autre opérateur | `404` (pas de fuite d'existence) |
| Écriture par un lecteur | `403` |
| Plus de 8 tentatives de connexion | `429` |
| Export d'une parcelle sans observation | CSV avec sections vides mais en-tête complet (pas d'erreur) |

## 5. Ce qui n'est **pas** testé (limites assumées)

- **Docker Compose** : fichier fourni, non exécuté (aucun démon Docker dans l'environnement de
  développement). La même application a été validée en natif ; c'est un écart documenté, pas une
  réussite annoncée à tort.
- **Open-Meteo réel en test automatisé** : les tests utilisent un `FakeProvider` (déterminisme, pas
  de dépendance réseau) ; l'appel réel a été vérifié manuellement (`/weather/forecast`,
  `weather_demo`), et le rafraîchissement d'alertes réel a produit 4 alertes sur données en ligne.
- **Charge / performance** : aucun test de charge ; le volume visé (dizaines d'exploitations) rend la
  question non critique en v1.
- **Accessibilité automatisée (axe)** : non branchée ; les vérifications sont manuelles (rôles ARIA,
  contrastes, navigation clavier, lien d'évitement).
- **Navigateurs autres que Chromium** : non exécuté (Firefox/WebKit pourraient être ajoutés en
  changeant `projects` dans `playwright.config.ts`).
- **Sécurité offensive** : pas de test d'intrusion ; les contrôles couverts sont l'authentification,
  les rôles, la portée des données, la limitation de tentatives et la validation d'entrées.

## 6. Définition de « terminé » appliquée

1. Le code existe et démarre (uvicorn + build Vite servis sur la même origine).
2. Les tests annoncés ont été exécutés et leurs sorties sont reportées ici.
3. Chaque fonctionnalité annoncée possède une preuve (test, capture ou commande reproductible).
4. Les limites et écarts sont listés (§ 5 et `DELIVERY_REPORT.md`).
5. La livraison a été extraite dans un répertoire temporaire et inspectée (`DELIVERY_REPORT.md` § 5).


## 7. Addendum de préparation

Six tests backend supplémentaires ont été ajoutés après le rapport initial : cinq tests de garde-fous de configuration de production et un test de mot de passe personnalisé pour le seed. Cinq tests de configuration ont été exécutés isolément avec succès dans l'environnement de préparation. Le test de seed dépend de PostgreSQL et reste à rejouer avec la suite complète. Les résultats historiques de la section 3 ne sont donc pas réécrits comme s'ils provenaient de cette nouvelle exécution.
