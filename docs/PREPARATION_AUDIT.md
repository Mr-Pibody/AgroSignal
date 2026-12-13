# Audit de préparation — AgroSignal 1.0.0

## Périmètre inspecté

L'archive source `agrosignal_v1.0.zip` a été extraite et examinée : backend FastAPI, frontend React/TypeScript, schéma et migration Alembic, PostgreSQL, Docker Compose, scripts, données d'exemple, tests, documentation et captures. L'archive d'origine contenait 116 fichiers réguliers et 12 captures PNG.

## Corrections apportées à la préparation

- Le CLI ignorait auparavant l'argument de mot de passe fourni au seed : il transmet maintenant le mot de passe à `seed_demo_data`.
- Le mot de passe de seed peut être lu depuis `SEED_PASSWORD`, sans le placer dans les arguments de processus ; le CLI ne l'affiche plus dans les journaux.
- Ajout d'un test de régression pour le mot de passe de seed personnalisé.
- Ajout de garde-fous de configuration en `APP_ENV=production` : clé JWT forte, CORS sans wildcard ni origine localhost, seed de démonstration désactivé.
- Le mot de passe PostgreSQL et la clé JWT ne disposent plus de valeurs de secours faibles dans Docker Compose : ils doivent être définis dans `.env`.
- Les ports PostgreSQL et API sont publiés sur l'interface locale `127.0.0.1` uniquement.
- Ajout d'un healthcheck de préparation sur l'API.
- Le conteneur échoue désormais si l'amorçage de démonstration demandé échoue, au lieu de masquer l'erreur.
- Ajout de scripts PowerShell pour l'installation, le démarrage, l'arrêt, les tests et la création du ZIP.
- Ajout d'un guide Windows, d'un workflow GitHub Actions et d'une procédure de sauvegarde/restauration.
- Ajout de tests de configuration de production.

## Vérifications effectuées pendant cette préparation

- Intégrité et extraction de l'archive ZIP source.
- Inspection manuelle des configurations Compose, Dockerfile, entrypoint, dépendances, paramètres, seed et fixtures de tests.
- Vérification de cohérence des chemins de projet utilisés par l'application et l'image Docker.
- Revue des exclusions Git/Docker et de la configuration d'environnement.
- Les fichiers Python ont été compilés syntaxiquement avec `compileall` après corrections.
- Le workflow YAML et le manifeste Compose ont été analysés syntaxiquement.

## Vérifications non exécutables dans l'environnement de préparation

Le poste de préparation ne disposait pas de Docker Engine, PostgreSQL, PowerShell ni d'un accès réseau aux registres de dépendances. En conséquence, les éléments suivants restent à exécuter sur le PC Windows de recette :

1. `docker compose config` et construction de l'image Docker ;
2. démarrage complet PostgreSQL + migrations + API ;
3. tests pytest contre PostgreSQL ;
4. installation npm, tests Vitest, ESLint et build TypeScript/Vite ;
5. parcours Playwright desktop/mobile ;
6. workflow GitHub Actions sur le dépôt distant.

Les nombres de tests et résultats figurant dans le rapport initial sont conservés comme historique fourni par l'auteur de l'archive. Ils ne sont pas présentés comme une nouvelle exécution de cet audit. Cinq tests supplémentaires ont été ajoutés à la suite source ; leur réussite doit être confirmée lors de la recette.

## Limites fonctionnelles conservées

Cette livraison reste un outil de suivi et d'aide à la décision, pas un diagnostic agronomique. Les seuils, alertes et calendriers culturaux sont indicatifs et doivent être validés localement par des professionnels. Les limitations initiales — notamment JWT en `localStorage`, rate limiting en mémoire, absence de tests de charge et d'audit de sécurité externe — restent à traiter avant une mise en production réelle.
