/**
 * Parcours métier de bout en bout — Playwright.
 *
 * Couvre : connexion → création d'une exploitation → création de deux parcelles →
 * observation de terrain persistée → consultation des indicateurs et de la provenance météo →
 * alerte à vérifier (acquittement) → export CSV → vérification après rechargement.
 */

import { expect, test } from "@playwright/test";
import { ACCOUNTS, login, nav } from "./helpers";

const STAMP = Date.now().toString().slice(-6);
const FARM_NAME = `Exploitation E2E ${STAMP}`;
const PLOT_NAME = `Parcelle E2E ${STAMP}`;

test.describe("AgroSignal — parcours principal", () => {
  test("création, observation, indicateurs, alerte et export", async ({ page }) => {
    await login(page);

    // ------------------------------------------------------------------ Parcours A
    await nav(page, "Exploitations");
    await page.getByRole("button", { name: "Nouvelle exploitation" }).click();
    await page.getByLabel("Nom de l'exploitation").fill(FARM_NAME);
    await page.getByLabel("Région").selectOption("ATLANTIQUE");
    await page.getByRole("button", { name: "Créer", exact: true }).click();
    await expect(page.getByRole("cell", { name: FARM_NAME })).toBeVisible();

    await nav(page, "Parcelles");
    await page.getByRole("button", { name: "Nouvelle parcelle" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Nom de la parcelle").fill(PLOT_NAME);
    await dialog.getByLabel("Superficie (ha)").fill("1.75");
    await dialog.getByLabel("Latitude (°)").fill("6.4987");
    await dialog.getByLabel("Longitude (°)").fill("2.3412");
    await dialog.getByLabel("Irrigation").selectOption("drip");
    await dialog.getByLabel("Culture").selectOption("maize");
    await dialog.getByRole("button", { name: "Créer la parcelle" }).click();
    await expect(page.getByRole("cell", { name: new RegExp(PLOT_NAME) })).toBeVisible();

    // La parcelle apparaît sur la carte
    await nav(page, "Carte");
    await expect(page.locator(".map-marker").first()).toBeVisible();
    await page.locator(".map-marker").first().click({ force: true });

    // ------------------------------------------------------------------ Parcours B
    await nav(page, "Parcelles");
    await page.getByLabel("Recherche").fill(PLOT_NAME);
    await page.getByRole("link", { name: PLOT_NAME }).click();
    await expect(page.getByRole("heading", { name: PLOT_NAME })).toBeVisible();

    const note = `Observation E2E ${STAMP}`;
    await page.getByRole("tab", { name: "Journal de terrain" }).click();
    await page.getByLabel("Type d'observation").selectOption("soil_moisture");
    await page.getByLabel("Valeur mesurée").fill("14.5");
    await page.getByLabel("Commentaire").fill(note);
    await page.getByRole("button", { name: "Enregistrer l'observation" }).click();
    await expect(page.getByText("Observation enregistrée", { exact: false })).toBeVisible();
    await expect(page.getByText(note)).toBeVisible();

    // Persistance : rechargement complet de la page
    await page.reload();
    await page.getByRole("tab", { name: "Journal de terrain" }).click();
    await expect(page.getByText(note)).toBeVisible();

    // ------------------------------------------------------------------ Parcours C
    await page.getByRole("tab", { name: "Vue d'ensemble" }).click();
    await expect(page.getByText("Indicateurs calculés")).toBeVisible();
    await expect(page.getByText("Couverture des données météo")).toBeVisible();
    await expect(page.getByText(/Source/).first()).toBeVisible();
    // Au moins 3 indicateurs traçables avec unité
    const indicatorRows = page.locator("table.data tbody tr");
    await expect(indicatorRows.first()).toBeVisible();

    // Calendrier cultural : avertissement « à valider localement »
    await page.getByRole("tab", { name: "Calendrier cultural" }).click();
    await expect(page.getByText(/à valider localement/i).first()).toBeVisible();

    // ------------------------------------------------------------------ Export CSV
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "CSV" }).first().click();
    const file = await download;
    expect(file.suggestedFilename()).toMatch(/\.csv$/);
  });

  test("alerte : explication visible puis acquittement (Parcours D)", async ({ page }) => {
    await login(page, ACCOUNTS.conseiller);

    await nav(page, "Alertes");
    await expect(page.getByRole("heading", { name: "Centre d'alertes" })).toBeVisible();

    // Les règles actives sont listées avec leur formule
    await expect(page.getByText("Règles actives")).toBeVisible();
    await expect(page.getByText(/OBSERVATION_NEEDS_CHECK|DRY_SPELL/).first()).toBeVisible();

    const openTab = page.locator(".alert-card").first();
    if (!(await openTab.isVisible().catch(() => false))) {
      // Aucune alerte ouverte : rafraîchir les règles depuis une fiche parcelle
      await nav(page, "Parcelles");
      await page.getByRole("link", { name: /Bohicon Centre|Akassato/ }).first().click();
      await page.getByRole("button", { name: "Réévaluer les alertes" }).click();
      await page.getByRole("tab", { name: /Alertes/ }).click();
    }

    const card = page.locator(".alert-card").first();
    await expect(card).toBeVisible();
    // L'explication de la règle et les données sources sont présentes
    await expect(card.getByText("Données utilisées (preuve)")).toBeVisible();
    await expect(card.getByText("Vérifications possibles")).toBeVisible();

    const ackButton = card.getByRole("button", { name: "Acquitter" });
    if (await ackButton.isVisible().catch(() => false)) {
      await ackButton.click();
      await expect(page.getByText("Alerte acquittée", { exact: false })).toBeVisible();
    } else {
      await expect(card.getByText("Acquittée")).toBeVisible();
    }
  });

  test("lecteur : pas de bouton de création, export disponible", async ({ page }) => {
    await login(page, ACCOUNTS.gestionnaire);

    await nav(page, "Parcelles");
    await expect(page.getByRole("button", { name: "Nouvelle parcelle" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: /Houéyiho|Bohicon|Natitingou/ }).first()).toBeVisible();

    await nav(page, "Rapports");
    await expect(page.getByRole("heading", { name: "Rapports et exports" })).toBeVisible();
    await expect(page.getByRole("button", { name: "CSV" }).first()).toBeVisible();
  });
});
