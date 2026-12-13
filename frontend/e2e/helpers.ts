/** Utilitaires partagés des tests E2E. */

import { expect, type Page } from "@playwright/test";

export const PASSWORD = "Demo1234!";

export const ACCOUNTS = {
  exploitant: "exploitant@demo.agrosignal.local",
  conseiller: "conseiller@demo.agrosignal.local",
  gestionnaire: "gestionnaire@demo.agrosignal.local",
  admin: "admin@demo.agrosignal.local",
} as const;

export const ROUTES: Record<string, string> = {
  "Tableau de bord": "/",
  Parcelles: "/parcelles",
  Carte: "/carte",
  Alertes: "/alertes",
  Exploitations: "/exploitations",
  Calendrier: "/calendrier",
  Rapports: "/rapports",
};

export async function login(page: Page, email: string = ACCOUNTS.exploitant): Promise<void> {
  await page.goto("/connexion");
  await page.getByLabel("Adresse e-mail").fill(email);
  await page.getByLabel("Mot de passe").fill(PASSWORD);
  await page.getByRole("button", { name: "Se connecter" }).click();
  await expect(page.getByRole("heading", { name: /Bonjour/i })).toBeVisible();
}

/** Navigation par la barre latérale, ciblée par href (robuste aux badges de compteur). */
export async function nav(page: Page, label: keyof typeof ROUTES): Promise<void> {
  const href = ROUTES[label] ?? `/${label}`;
  await page.locator(`.sidebar a[href="${href}"]`).click();
  await expect(page).toHaveURL(new RegExp(`${href === "/" ? "/" : href}$`));
}
