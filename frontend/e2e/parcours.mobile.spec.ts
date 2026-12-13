/** Vérification mobile : le formulaire d'observation reste utilisable sur téléphone. */

import { expect, test } from "@playwright/test";
import path from "node:path";
import { login, nav } from "./helpers";

const OUT = path.resolve(process.cwd(), "..", "screenshots");

test("mobile — saisie d'une observation", async ({ page }) => {
  await login(page);
  await nav(page, "Parcelles");
  await page.getByRole("link", { name: /Houéyiho Est/ }).first().click();
  await page.getByRole("tab", { name: "Journal de terrain" }).click();

  await expect(page.getByLabel("Type d'observation")).toBeVisible();
  await expect(page.getByLabel("Date et heure")).toBeVisible();
  await expect(page.getByRole("button", { name: "Enregistrer l'observation" })).toBeVisible();

  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT, "12-mobile-observation.png"), fullPage: true });
});
