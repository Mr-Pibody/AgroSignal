# Guide Windows — AgroSignal 1.0.0

## Prérequis

- Windows 10/11 64 bits ;
- Docker Desktop avec le moteur Linux démarré et Docker Compose v2 ;
- Python 3.11 ou supérieur ;
- Node.js 20 ou supérieur et npm ;
- accès Internet lors de la première installation (téléchargement des dépendances et images).

## Installation initiale

Depuis PowerShell, à la racine du dossier AgroSignal :

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\setup.ps1
```

Le script crée un `.env` local avec une clé JWT et un mot de passe PostgreSQL aléatoires, puis installe les dépendances Python et JavaScript. Les valeurs secrètes ne sont jamais affichées. Le fichier `.env` est ignoré par Git et exclu du ZIP. Si un `.env` existe déjà, il est conservé.

## Démarrer et arrêter

```powershell
.\scripts\start.ps1
# Application : http://localhost:8000
# API : http://localhost:8000/docs
.\scripts\stop.ps1
```

L'arrêt conserve le volume PostgreSQL. **Ne lance jamais `docker compose down -v`** si tu veux conserver les données.

## Tests

```powershell
.\scripts\test.ps1
```

Le script utilise une base distincte nommée `agrosignal_test`. Les migrations et nettoyages des tests sont limités à cette base ; ne configure jamais `TEST_DATABASE_URL` vers une base contenant des données utiles.

Pour ajouter les parcours Playwright, démarre d'abord l'application avec `start.ps1`, puis :

```powershell
.\scripts\test.ps1 -E2E
```

## Journaux et diagnostic

```powershell
docker compose ps
docker compose logs --tail=100 api
docker compose logs --tail=100 db
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/ready
```

## Sauvegarde et restauration PostgreSQL

Sauvegarde (PowerShell) :

```powershell
cmd /c "docker compose exec -T db pg_dump -U agrosignal -d agrosignal -Fc > agrosignal-backup.dump"
```

Restauration sur une base cible vide uniquement (la commande peut remplacer des objets existants dans cette base) :

```powershell
cmd /c "docker compose exec -T db pg_restore -U agrosignal -d agrosignal --clean --if-exists < agrosignal-backup.dump"
```

Conserve les sauvegardes en lieu sûr et ne les ajoute pas au dépôt Git.

## Créer le ZIP de livraison

```powershell
.\scripts\package.ps1
```

L'archive est créée dans le dossier parent du projet. Elle exclut `.env`, `.git`, environnements virtuels, dépendances installées et caches, et vérifie l'intégrité du ZIP.

## Comptes de démonstration

Les comptes fictifs et leur mot de passe de démonstration sont indiqués dans `README.md`. Ils ne doivent jamais être réutilisés en production.
