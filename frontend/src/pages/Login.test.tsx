import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth";
import { ToastProvider } from "../components/ui";
import { LoginPage } from "./Login";

function renderLogin() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/connexion"]}>
        <AuthProvider>
          <ToastProvider>
            <LoginPage />
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("écran de connexion", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("propose les comptes de démonstration et pré-remplit le formulaire", async () => {
    renderLogin();
    expect(screen.getByRole("heading", { name: "Connexion" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Conseiller agricole/ })).toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Conseiller agricole/ }));
    expect(screen.getByLabelText("Adresse e-mail")).toHaveValue(
      "conseiller@demo.agrosignal.local",
    );
  });

  it("affiche les erreurs de validation côté client", async () => {
    renderLogin();
    const user = userEvent.setup();
    await user.clear(screen.getByLabelText("Adresse e-mail"));
    await user.clear(screen.getByLabelText("Mot de passe"));
    await user.click(screen.getByRole("button", { name: "Se connecter" }));

    await waitFor(() => {
      expect(screen.getByText("Adresse e-mail requise")).toBeInTheDocument();
    });
    expect(screen.getByText("Mot de passe requis")).toBeInTheDocument();
  });

  it("affiche un message clair lorsque l'API refuse la connexion", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "INVALID_CREDENTIALS",
            message: "Adresse e-mail ou mot de passe incorrect.",
            details: [],
            request_id: "test-123",
          },
        }),
        { status: 401, headers: { "content-type": "application/json" } },
      ),
    );

    renderLogin();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Se connecter" }));

    await waitFor(() => {
      expect(
        screen.getByText("Adresse e-mail ou mot de passe incorrect."),
      ).toBeInTheDocument();
    });
  });
});
