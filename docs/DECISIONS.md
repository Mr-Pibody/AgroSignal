# Décisions d'architecture et arbitrages — AgroSignal 1.0.0

Chaque décision suit le format : **contexte → décision → conséquence → alternatives écartées.**
Les décisions marquées *(ambiguïté du cahier des charges)* ont été prises sans confirmation, comme
demandé, et sont documentées ici.

---

## D1. Monolithe modulaire plutôt que microservices *(ambiguïté du cahier des charges)*

**Contexte** — Le cahier des charges cite PostgreSQL, FastAPI et React sans imposer de découpage, et
exclut explicitement les microservices.
**Décision** — Un seul service applicatif (FastAPI) + un frontend compilé servi par ce service, avec
un découpage interne strict `api → services → domain`.
**Conséquence** — Un conteneur applicatif + une base ; déploiement et débogage simples ; le domaine
reste testable en pur unitaire (aucun import FastAPI/SQLAlchemy dans `domain/`).
**Alternatives** — Microservices (écartés : complexité opérationnelle sans bénéfice à cette échelle),
frontend séparé servi par un serveur statique distinct (écarté : CORS et double configuration).

## D2. Une seule origine HTTP en production

**Décision** — FastAPI sert `frontend/dist` (fichiers statiques + repli SPA), les appels frontend sont
relatifs (`/api/v1/...`).
**Conséquence** — Aucun problème de CORS en production, aucun secret dans le bundle, un seul port ;
le CORS reste configurable pour le mode développement Vite (`:5173`).
**Alternatives** — Nginx en frontal (écarté pour la v1 : un conteneur de plus), proxy Vite en
production (écarté : non prévu pour cet usage).

## D3. JWT HS256 + Argon2id

**Contexte** — Le cahier des charges accepte « JWT ou session sécurisée », avec Argon2id **ou** bcrypt.
**Décision** — JWT signé HS256 (secret unique via `SECRET_KEY`), mots de passe hachés en **Argon2id**
(implémentation de référence `argon2-cffi`), jeton transmis en en-tête `Authorization`.
**Conséquence** — API sans état pour l'authentification, compatible multi-workers ; pas de cookie donc
pas de CSRF sur les routes API ; le frontend stocke le jeton dans `localStorage` et purge la session
sur 401.
**Alternatives** — Cookies `HttpOnly` + CSRF (plus robustes face au XSS, mais imposent une gestion
d'état et une protection CSRF — retenu comme piste d'amélioration), bcrypt (écarté : Argon2id est
l'algorithme recommandé par l'OWASP et explicitement autorisé).

## D4. Portée des données : opérateur = ses exploitations, lecteur/admin = tout

**Décision** — `operator` ne voit et ne modifie que les exploitations dont il est propriétaire ;
`reader` lit tout et exporte ; `admin` ajoute la suppression.
**Conséquence** — Le filtrage est fait **en SQL** (`accessible_farm_ids`) et non après coup ; une
ressource hors portée renvoie `404` (pas `403`) pour ne pas révéler son existence.
**Alternatives** — Permissions par parcelle (surdimensionné pour la v1), un rôle unique (écarté : le
cahier des charges exige des rôles distincts).

## D5. Limitation des tentatives de connexion en mémoire

**Décision** — Compteur en mémoire par adresse IP (fenêtre glissante) dans `security.py`.
**Conséquence** — Suffisant pour un déploiement mono-processus ; **à remplacer par Redis** si
plusieurs workers ou plusieurs instances. Limite documentée, testée (429) et visible.
**Alternatives** — Table SQL (coût d'écriture par tentative), Redis (dépendance supplémentaire non
justifiée pour la v1).

## D6. Météo : adapter + cache base + repli démo étiqueté

**Contexte** — Le cahier des charges impose un mode dégradé explicite avec données de démonstration
clairement identifiables, et une source horodatée pour chaque valeur.
**Décision** — `WeatherService` interroge Open-Meteo (`httpx`, délai 8 s), met en cache dans
`weather_records` (clé de localité arrondie à 2 décimales, TTL 900 s). En cas d'échec **et** si
`WEATHER_ALLOW_DEMO_FALLBACK=true`, la série synthétique embarquée est servie avec
`source = synthetic_demo` et `is_synthetic = true`. Sinon → `503 WEATHER_UNAVAILABLE`.
**Conséquence** — La démo ne casse jamais faute de réseau, sans jamais mentir sur la provenance : le
drapeau remonte dans l'API, l'interface (« mode dégradé ») et les exports.
**Alternatives** — Météo bloquante en cas d'échec (écarté : démo fragile), valeurs nulles silencieuses
(écarté : viole l'invariant « pas de zéro implicite »).

## D7. Jours manquants jamais remplacés par zéro

**Décision** — Toute fenêtre d'indicateur est bornée et explicite ; un jour absent est compté dans
`missing_days`, listé dans `missing_dates`, et **interrompt** les séries « consécutives » au lieu
d'être supposé sec ou nul.
**Conséquence** — Un cumul de pluie porte sur `n` jours **disponibles sur `N`** (mentionné dans la
note de l'indicateur) ; les règles ne se déclenchent jamais sur une donnée inventée.
**Test** — `test_indicators.py` (dont « un jour manquant n'est pas zéro »).

## D8. Règles versionnées, alertes idempotentes

**Décision** — Jeu de règles `1.0.0` (`RULESET_VERSION`), version stockée sur chaque alerte ;
idempotence garantie par la contrainte `UNIQUE(plot_id, rule_code, window_start, window_end)`.
**Conséquence** — Rejouer l'évaluation ne duplique rien et ne réinitialise jamais un acquittement ;
modifier une règle impose un changement de version → les alertes historiques restent explicables.
**Alternatives** — Déduplication applicative (écartée : course possible entre deux workers).

## D9. Calendriers culturaux : profils en base, versionnés, avec avertissement obligatoire

**Décision** — Table `calendar_profiles`, unicité `(crop_code, region_code, version)`,
`CHECK char_length(source_note) > 0`, et avertissement « indicatif — à valider localement » renvoyé
par l'API **et** affiché dans l'interface.
**Conséquence** — Le calendrier est un paramètre modifiable sans redéploiement, mais jamais présenté
comme une vérité agronomique.
**Alternatives** — Constantes codées en dur (écartées : non paramétrables), calendrier absent
(écarté : exigé par le cahier des charges).

## D10. Idempotence du jeu de démonstration via `external_ref`

**Décision** — Chaque entité du seed porte une clé stable (`external_ref` pour les observations,
nom unique par propriétaire/exploitation pour les autres) ; le seed ne crée que ce qui manque.
**Conséquence** — `python -m agrosignal.cli seed` est rejouable à volonté (preuve : second passage →
toutes les créations à 0). Aucune donnée utilisateur n'est écrasée.
**Alternatives** — Purge/rechargement complet (écarté : destructeur), `TRUNCATE` conditionnel
(écarté : perte de données réelles).

## D11. Validation des e-mails : regex permissive plutôt que `EmailStr`

**Contexte** — `pydantic[email]`/`email_validator` refuse les domaines réservés `.local`, utilisés par
les comptes de démonstration (`@demo.agrosignal.local`).
**Décision** — Type `EmailAddress` interne (regex + longueur maximale), documenté et testé.
**Conséquence** — Les comptes de démonstration fonctionnent ; la validation reste stricte sur la
forme. Si des adresses réelles à domaine exotique posent problème, la regex est le seul point à
modifier.
**Alternatives** — Renommer les comptes en `.com` (écarté : laisser croire à un domaine réel), forcer
`check_deliverability=False` (même résultat mais dépendance supplémentaire).

## D12. Énumérations stockées par valeur, en minuscules (`StrEnum`)

**Décision** — `enum.StrEnum` Python + helper `enum_col()` qui force `values_callable`.
**Conséquence** — La base et l'API exposent `"operator"`, `"soil_moisture"`, `"open_meteo"` (et non
les noms Python) ; le contrat est stable et lisible côté TypeScript.
**Piège documenté** — Utiliser `SAEnum` directement stocke les **noms** ; toute évolution nécessite de
régénérer la migration (base recréée en développement).

## D13. Ruff : `line-length = 110`, `RUF001` ignoré

**Décision** — 110 colonnes (lisibilité des signatures FastAPI/SQLAlchemy) et `RUF001` ignoré car
l'apostrophe typographique française `’` déclenche des faux positifs.
**Conséquence** — `ruff check src tests` et `ruff format --check src tests` sont propres.
**Alternatives** — 88 colonnes (écarté : trop de coupures dans les routes), remplacer les apostrophes
par `'` (écarté : typographie française dégradée).

## D14. Carte : SVG schématique embarqué, sans tuiles

**Décision** — Projection linéaire lat/lon sur un contour simplifié du Bénin dessiné dans le bundle,
marqueurs SVG focusables, mention « fond schématique — non cadastral — WGS84 ».
**Conséquence** — Aucune dépendance réseau, aucun quota de fournisseur de tuiles (pas de clé, pas de
CGU à négocier), et l'aperçu fonctionne même sans réseau. En contrepartie, la carte n'est pas
superposable à un fond géographique réel.
**Alternatives** — Leaflet + OpenStreetMap (écarté : dépendance réseau, quota, et aperçu hors ligne
dégradé), carte statique générée côté serveur (écarté : interactions perdues).

## D15. Fenêtre d'indicateurs paramétrable, valeurs par défaut explicites

**Décision** — `window_days` (3–60, défaut `INDICATOR_DEFAULT_WINDOW_DAYS = 14`) accepté par
`/plots/{id}/indicators` et `/plots/{id}/overview` ; l'interface l'expose dans Rapports pour l'aperçu.
**Conséquence** — L'utilisateur sait toujours sur quelle fenêtre un chiffre est calculé (la fenêtre
est renvoyée avec l'indicateur).
**Alternatives** — Fenêtre fixe (écartée : les périodes culturales varient), fenêtre par culture
(prévu pour une version ultérieure via `thresholds_json`).

## D16. Exports : CSV pour les données, PDF pour la lecture

**Décision** — CSV UTF-8 (séparateur `;` par défaut, paramétrable), bloc d'en-tête `#` (parcelle,
surface en hectares, coordonnées, fuseau, date UTC, mention démo) puis sections « journal » et
« alertes » ; PDF via ReportLab pour la lecture humaine.
**Conséquence** — Les deux formats portent la provenance et l'avertissement ; le CSV reste lisible par
un tableur et diff-able.
**Alternatives** — XLSX (écarté : dépendance lourde), PDF pour tout (écarté : difficile à réutiliser).

## D17. Devise des tests d'intégration : vrai PostgreSQL

**Décision** — Base `agrosignal_test` migrée par Alembic ; aucun SQLite, aucun mock de la base.
**Conséquence** — Les `CHECK`, `UNIQUE`, `JSONB` et le comportement transactionnel sont réellement
exercés (par exemple l'idempotence des alertes). Coût : une base de test est nécessaire.
**Alternatives** — SQLite en mémoire (écarté : ne reproduit ni `JSONB` ni les contraintes).

## D18. Frontend sans bibliothèque de composants ni de cartes

**Décision** — Système de composants maison (`ui.tsx`, `icons.tsx`) et CSS avec variables de design.
**Conséquence** — Bundle léger (~429 kB non compressé), zéro dépendance UI externe, identité sobre et
cohérente, aucun blocage de mise à jour d'une lib tierce.
**Alternatives** — MUI/AntD (écartés : poids et surcharge visuelle), Tailwind (écarté : chaînes de
classes moins lisibles pour un rendu très « métier »).

## D19. Honnêteté des preuves

**Décision** — Aucune métrique, capture ou réussite de test n'est annoncée sans exécution réelle. Les
captures de `screenshots/` sont produites par Playwright sur l'application en cours d'exécution ; les
chiffres de `README.md`/`TEST_PLAN.md` proviennent de sorties de commandes conservées dans
`DELIVERY_REPORT.md`. Les écarts (Docker non exécuté, couverture partielle, tests non écrits) sont
listés explicitement.
**Conséquence** — Le lecteur peut rejouer chaque preuve ; les limites sont visibles plutôt que
masquées.

## Pistes d'amélioration (non implémentées, assumées)

1. Cookies `HttpOnly` + CSRF à la place de `localStorage`.
2. Redis pour la limitation de tentatives et le cache météo partagé.
3. Tests axe/accessibilité et multi-navigateurs.
4. Notifications (e-mail/SMS) sur alerte haute gravité.
5. Import/export de relevés de capteurs simples (hors automatisation d'irrigation, exclue du périmètre).
