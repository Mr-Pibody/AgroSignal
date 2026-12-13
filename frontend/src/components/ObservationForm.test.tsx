import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ObservationForm } from "./ObservationForm";
import { ToastProvider } from "./ui";

function renderForm() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <ObservationForm plotId="plot-1" />
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe("formulaire d'observation", () => {
  it("demande une valeur numérique pour l'humidité du sol", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderForm();
    const user = userEvent.setup();

    await user.selectOptions(screen.getByLabelText("Type d'observation"), "soil_moisture");
    await user.click(screen.getByRole("button", { name: "Enregistrer l'observation" }));

    await waitFor(() => {
      expect(screen.getByText("Valeur numérique requise")).toBeInTheDocument();
    });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("refuse une valeur négative", async () => {
    renderForm();
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText("Type d'observation"), "rainfall");
    await user.type(screen.getByLabelText("Valeur mesurée"), "-5");
    await user.click(screen.getByRole("button", { name: "Enregistrer l'observation" }));

    await waitFor(() => {
      expect(screen.getByText("La valeur doit être positive")).toBeInTheDocument();
    });
  });

  it("envoie une observation valide et affiche une confirmation", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ id: "obs-1" }), {
        status: 201,
        headers: { "content-type": "application/json" },
      }),
    );
    renderForm();
    const user = userEvent.setup();

    await user.selectOptions(screen.getByLabelText("Type d'observation"), "soil_moisture");
    await user.type(screen.getByLabelText("Valeur mesurée"), "18.5");
    await user.click(screen.getByRole("button", { name: "Enregistrer l'observation" }));

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledTimes(1);
    });
    const init = fetchSpy.mock.calls[0]?.[1] as RequestInit;
    expect(init.method).toBe("POST");
    const body = JSON.parse(String(init.body)) as Record<string, unknown>;
    expect(body.observation_type).toBe("soil_moisture");
    expect((body.value as { numeric: number }).numeric).toBe(18.5);

    await waitFor(() => {
      expect(screen.getByText(/Observation enregistrée/)).toBeInTheDocument();
    });
  });
});
