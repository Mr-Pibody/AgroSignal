# Captures d'écran — AgroSignal 1.0.0

Ces captures sont **authentiques** : elles ont été produites par Playwright (Chromium 141) sur
l'application réellement en fonctionnement — build Vite servi par FastAPI, base PostgreSQL amorcée
avec le jeu de démonstration, données météo issues d'Open-Meteo (aucune maquette, aucune retouche de
contenu).

Commande de régénération :

```bash
cd frontend
npx playwright test e2e/captures.spec.ts --project=desktop
npx playwright test e2e/parcours.mobile.spec.ts      # capture mobile
```

| Fichier | Écran | Compte |
| --- | --- | --- |
| `01-connexion.png` | Écran de connexion + comptes de démonstration | — |
| `02-tableau-de-bord.png` | Tableau de bord (compteurs, alertes, mini-carte, prévisions) | exploitant |
| `03-parcelles.png` | Liste des parcelles (filtres serveur, pagination) | exploitant |
| `04-fiche-parcelle.png` | Fiche parcelle — météo, indicateurs avec formule et jours manquants | exploitant |
| `05-journal-terrain.png` | Journal de terrain + formulaire d'observation | exploitant |
| `06-calendrier-cultural.png` | Calendrier cultural indicatif (avertissement « à valider localement ») | exploitant |
| `07-carte.png` | Carte SVG des parcelles + fiche de la parcelle sélectionnée | exploitant |
| `08-centre-alertes.png` | Centre d'alertes (règles actives, explications, preuves) | exploitant |
| `09-rapports.png` | Rapports, comparaison de parcelles, exports CSV/PDF | exploitant |
| `10-exploitations.png` | Exploitations (régions, nombre de parcelles) | exploitant |
| `11-alerte-explication.png` | Alerte détaillée : preuve JSON dépliée | conseiller |
| `12-mobile-observation.png` | Vue mobile (390 × 844) — saisie d'une observation | exploitant |

**Note technique** — Pour les captures pleine page, la barre latérale et la barre supérieure sont
rendues en flux statique le temps de la capture (`position: static`), afin d'éviter que Chromium ne
les répète à chaque raccord de défilement. Aucun contenu, texte ou donnée n'est modifié : seule la
position de ces deux éléments d'habillage change pendant la prise de vue.
