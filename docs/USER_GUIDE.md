# Guide utilisateur — AgroSignal 1.0.0

Ce guide suit les quatre parcours de démonstration exigés (A à D). Il décrit ce que fait l'écran,
ce qu'il ne fait pas, et comment vérifier ce qui est affiché.

> **À retenir avant de commencer** — AgroSignal est un outil de **suivi et d'alerte**. Il ne pose
> aucun diagnostic, ne prescrit aucun produit et ne garantit aucun rendement. Les seuils et les
> calendriers affichés sont **indicatifs — à valider localement** avec un professionnel.

---

## 0. Se connecter

1. Ouvrir <http://localhost:8000> → redirection vers `/connexion`.
2. Saisir un e-mail et le mot de passe `Demo1234!`, ou cliquer sur une carte de compte de
   démonstration pour pré-remplir le formulaire.
3. Selon le rôle, les possibilités diffèrent :

| Rôle | Peut créer/modifier | Voit |
| --- | --- | --- |
| Opérateur (`exploitant@`, `conseiller@`) | exploitations, parcelles, observations, alertes | ses exploitations uniquement |
| Lecteur (`gestionnaire@`) | rien (lecture seule) | toutes les exploitations, exports inclus |
| Administrateur (`admin@`) | tout, y compris suppressions | tout |

Un bandeau **« Données de démonstration »** rappelle en permanence que les données livrées sont
fictives. Il disparaît dès que vos propres données remplacent celles du jeu de démonstration.

---

## Parcours A — Créer une exploitation et des parcelles, les voir sur la carte et le tableau de bord

1. **Exploitations** (menu *Gestion*) → bouton **Nouvelle exploitation**.
   Renseigner le nom, la région (liste issue de `/meta/enums`), le pays (code ISO, `BJ` par défaut).
2. **Parcelles** → **Nouvelle parcelle** : nom, superficie **en hectares**, latitude, longitude
   (WGS84), type de sol (facultatif), irrigation, culture, date de plantation, récolte prévisionnelle
   (facultative), variété et stade (facultatifs).
   - La surface doit être **strictement positive** ; la latitude doit être comprise entre −90 et 90,
     la longitude entre −180 et 180 ; la récolte prévisionnelle doit suivre la plantation.
   - Le nom d'une parcelle est unique **au sein de son exploitation**.
3. Vérifications :
   - la parcelle apparaît dans la liste (filtres serveur : recherche, culture, région, irrigation) ;
   - elle apparaît sur la **Carte** (`/carte`) sous forme de marqueur dimensionné par la surface ;
   - les compteurs du **Tableau de bord** (exploitations, parcelles, surface totale) augmentent.
4. Alternative en masse : **Importer un CSV** (séparateur `;`, colonnes `farm_name`, `plot_name`,
   `area_ha`, `latitude`, `longitude`, …). Le résultat est affiché **ligne par ligne** : les lignes
   fautives n'annulent pas les autres. Modèle fourni : `data/sample/plots_import_example.csv`.

---

## Parcours B — Enregistrer une observation de terrain qui survit au redémarrage

1. Ouvrir la parcelle depuis **Parcelles** (ou depuis la carte) → onglet **Journal de terrain**.
2. Choisir le **type** d'observation : état de culture, humidité du sol, pluviométrie, symptôme,
   irrigation, travaux, autre. Les champs affichés s'adaptent :

| Type | Saisie attendue |
| --- | --- |
| État de culture | état (bon/moyen/mauvais) + gravité 1–5 |
| Symptôme (p. ex. chenilles) | état + gravité 1–5 + description |
| Humidité du sol, pluviométrie, irrigation | valeur numérique ≥ 0 + unité |
| Travaux, autre | texte libre |

3. La date/heure est pré-remplie à l'instant courant (modifiable). **Enregistrer l'observation**.
4. Le message « Observation enregistrée » confirme l'écriture **en base** — pas dans le navigateur.
   Recharger la page (F5) : l'observation est toujours là.
5. Une observation avec gravité ≥ 3 peut déclencher une alerte « Observation de terrain à vérifier »
   (voir parcours D).

---

## Parcours C — Météo, indicateurs et calendrier : ce qui est affiché, d'où ça vient

Onglet **Vue d'ensemble** d'une parcelle :

- **Météo observée et prévue** : barres de pluie + courbes Tmin/Tmax ; la zone hachurée correspond
  aux **prévisions** ; sous le graphique, la **source** et l'heure de récupération sont affichées
  (par exemple « Source : open_meteo — récupérée le … »). Si la série est synthétique, la mention
  « données synthétiques » apparaît.
- **Indicateurs calculés** : 9 indicateurs (cumul de pluie, jours consécutifs sans pluie, Tmin/Tmax
  moyennes, amplitude thermique, pluie prévue, jours de chaleur, écart au cumul de référence,
  couverture des données). Chaque ligne porte **valeur + unité**, **période**, **nombre de jours
  manquants** et la **formule** (survolez ou lisez la colonne de gauche). Un jour sans donnée n'est
  **jamais** compté comme zéro : il apparaît dans « jours manquants ».
- **Seuils utilisés** : rappel en bas de tableau, avec la mention « indicatif — à valider localement ».
- **Calendrier cultural** (onglet dédié) : stades du cycle, dates estimées, stade courant et
  avertissements. Ces durées sont des **paramètres de démonstration** : elles doivent être validées
  localement.
- **Mode dégradé** : si le fournisseur météo est injoignable, l'application le signale et sert une
  série synthétique clairement étiquetée. Aucune valeur n'est inventée sans le dire.

Bouton **Réévaluer les alertes** : relance les règles sur la fenêtre courante (opération idempotente).

---

## Parcours D — Ouvrir, acquitter et clôturer une alerte

1. **Alertes** (`/alertes`) : filtres *Statut* (ouvertes/acquittées/clôturées) et *Gravité*.
2. Chaque carte d'alerte affiche :
   - le **titre** et la **gravité** ;
   - le **code de règle + sa version** et la **fenêtre** évaluée (ex. `DRY_SPELL v1.0.0`, 20/11 → 03/12) ;
   - une **explication** en langage clair (règle, période, données) ;
   - les **vérifications possibles** (observer la parcelle, contrôler l'état des plants, comparer les
     relevés pluviométriques…) — **jamais** de traitement ni de dosage ;
   - un bloc dépliable **« Données utilisées (preuve) »** avec les valeurs exactes ayant déclenché la règle.
3. **Acquitter** : l'alerte passe en *Acquittée*, avec l'heure et l'auteur enregistrés. Elle reste
   dans l'historique.
4. **Clôturer** : une **note de résolution est obligatoire** (par exemple « vérifié sur place, sol
   humide en profondeur »). La note reste dans l'historique et figure dans l'export CSV.
5. Une alerte clôturée ne peut pas être rouverte (protection de l'historique) ; un nouveau
   déclenchement produit une **nouvelle alerte** sur une nouvelle fenêtre.

---

## Rapports et exports

- **Rapports** (`/rapports`) : tableau de comparaison des parcelles (culture, surface, plantation,
  dernière observation, alertes) avec, par parcelle, un export **CSV** (journal de terrain) et **PDF**
  (rapport lisible). La **période** choisie s'applique aux indicateurs de l'aperçu.
- **Alertes (CSV)** : export de toutes les alertes filtrées.
- Chaque export contient un bloc d'en-tête : parcelle, surface en hectares, coordonnées, fuseau,
  date de génération en UTC, mention « données de démonstration » le cas échéant, et une ligne
  d'avertissement finale rappelant que l'outil ne fournit ni diagnostic ni prescription.

---

## Bonnes pratiques de saisie

- Saisir les superficies en **hectares** avec un point décimal (`2.5`) ; l'affichage utilise la virgule.
- Les dates saisies dans le formulaire sont converties en **UTC** pour le stockage ; l'interface les
  réaffiche en heure de Cotonou (`Africa/Porto-Novo`).
- Décrire les symptômes factuellement (« chenilles sur jeunes feuilles, 3 plants sur 20 ») : cette
  description sert la vérification humaine, elle ne produit pas de diagnostic automatique.
- Préférer plusieurs observations datées à une seule observation générale : les indicateurs et les
  alertes s'appuient sur la chronologie.

---

## En cas de problème

| Symptôme | Cause probable | Action |
| --- | --- | --- |
| « Identifiants invalides » | mot de passe erroné | réessayer ; après plusieurs échecs, attendre la fin de la fenêtre de limitation |
| Bandeau « mode dégradé » sur la météo | fournisseur météo injoignable | les indicateurs restent calculés sur la série synthétique étiquetée ; réessayer plus tard |
| Aucune alerte | aucune règle déclenchée sur la fenêtre | bouton **Réévaluer les alertes** ; consulter le panneau « Règles actives » |
| Bouton de création absent | compte lecteur | utiliser un compte opérateur ou administrateur |
| « Parcelle introuvable » | parcelle appartenant à un autre opérateur | demander l'accès à l'administrateur |
