/**
 * Captures d'écran authentiques de l'application exécutée.
 * Écrites dans ../screenshots (à la racine du dépôt).
 */

import { test } from "@playwright/test";
import path from "node:path";
import { ACCOUNTS, login, nav } from "./helpers";

const OUT = path.resolve(process.cwd(), "..", "screenshots");

/**
 * Captures pleine page : la barre latérale est rendue en flux statique pendant la capture
 * (sinon Chromium la répète à chaque « couture » du défilement). Aucun contenu n'est modifié.
 */
async function freezeChrome(page: import("@playwright/test").Page) {
  await page.addStyleTag({
    content:
      ".sidebar{position:static !important;height:auto !important;min-height:100vh}" +
      ".topbar{position:static !important}",
  });
}

test("captures — parcours exploitant", async ({ page }) => {
  await page.goto("/connexion");
  await page.waitForTimeout(400);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "01-connexion.png"), fullPage: true });

  await login(page, ACCOUNTS.exploitant);
  await page.waitForTimeout(900);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "02-tableau-de-bord.png"), fullPage: true });

  await nav(page, "Parcelles");
  await page.waitForTimeout(700);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "03-parcelles.png"), fullPage: true });

  await page.getByRole("link", { name: /Houéyiho Est/ }).first().click();
  await page.waitForTimeout(1200);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "04-fiche-parcelle.png"), fullPage: true });

  await page.getByRole("tab", { name: "Journal de terrain" }).click();
  await page.waitForTimeout(700);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "05-journal-terrain.png"), fullPage: true });

  await page.getByRole("tab", { name: "Calendrier cultural" }).click();
  await page.waitForTimeout(600);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "06-calendrier-cultural.png"), fullPage: true });

  await nav(page, "Carte");
  await page.waitForTimeout(700);
  const marker = page.locator(".map-marker").first();
  if (await marker.isVisible().catch(() => false)) {
    await marker.click({ force: true });
    await page.waitForTimeout(400);
  }
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "07-carte.png"), fullPage: true });

  await nav(page, "Alertes");
  await page.waitForTimeout(800);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "08-centre-alertes.png"), fullPage: true });

  await nav(page, "Rapports");
  await page.waitForTimeout(800);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "09-rapports.png"), fullPage: true });

  await nav(page, "Exploitations");
  await page.waitForTimeout(600);
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "10-exploitations.png"), fullPage: true });
});

test("captures — alerte détaillée et précision des règles", async ({ page }) => {
  await login(page, ACCOUNTS.conseiller);
  await nav(page, "Alertes");
  await page.waitForTimeout(900);
  const card = page.locator(".alert-card").first();
  if (await card.isVisible().catch(() => false)) {
    await card.locator("summary").first().click();
    await page.waitForTimeout(300);
  }
  await freezeChrome(page);
  await page.screenshot({ path: path.join(OUT, "11-alerte-explication.png"), fullPage: true });
});
