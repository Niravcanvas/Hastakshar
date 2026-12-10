import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ArtisanSessionProvider } from "@/components/artisan/ArtisanSessionContext";
import { OnboardingScreen } from "@/components/artisan/OnboardingScreen";
import { LOCALE_STORAGE_KEY } from "@/lib/i18n";
import { setSessionToken } from "@/lib/session";

const NEW_ARTISAN = {
  id: "art-new",
  phone_masked: "+91******4444",
  name_native: null,
  name_en: null,
  locale: "en-IN",
  village: null,
  cluster: null,
  cluster_native: null,
  craft: null,
  looms: 1,
  days_per_piece_default: 5,
  wage_rate_inr_hr: "75",
  onboarded: false,
};

describe("OnboardingScreen days and wage steps", () => {
  beforeEach(() => {
    setSessionToken("valid-token");
    localStorage.setItem(LOCALE_STORAGE_KEY, "en-IN");
  });

  it("asks days per piece and hourly wage separately and never stores default wage when a number is given", async () => {
    let currentArtisan = { ...NEW_ARTISAN };
    const patchPayloads: Array<Record<string, unknown>> = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/api/v1/me") && method === "GET") {
        return new Response(JSON.stringify(currentArtisan), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith("/api/v1/me") && method === "PATCH") {
        const body = JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>;
        patchPayloads.push(body);
        currentArtisan = { ...currentArtisan, ...body };
        return new Response(JSON.stringify(currentArtisan), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("Not found", { status: 404 });
    });

    render(
      <ArtisanSessionProvider>
        <OnboardingScreen />
      </ArtisanSessionProvider>
    );

    // Step 1-4: name, village, craft, looms (advance through)
    await screen.findByText("What is your name?");
    fireEvent.click(screen.getByRole("button", { name: "Looks right, next" }));
    await screen.findByText("Which village or cluster do you work in?");
    fireEvent.click(screen.getByRole("button", { name: "Looks right, next" }));
    await screen.findByText("What do you make?");
    fireEvent.click(screen.getByRole("button", { name: "Looks right, next" }));
    await screen.findByText("How many workstations or looms do you have?");
    fireEvent.click(screen.getByRole("button", { name: "Looks right, next" }));

    // Step 5: days per piece (not pre-filled with default 5, parses "4 days" -> 4)
    await screen.findByText("How many days for one piece?");
    const daysInput = screen.getByLabelText("You said") as HTMLInputElement;
    expect(daysInput.value).toBe("");
    fireEvent.change(daysInput, { target: { value: "do teen din" } });
    fireEvent.click(screen.getByRole("button", { name: "Looks right, next" }));
    await screen.findByText("Please give the answer as a number.");
    fireEvent.change(daysInput, { target: { value: "four days" } });
    fireEvent.click(screen.getByRole("button", { name: "Looks right, next" }));

    // Step 6: hourly wage (not pre-filled with default 75, parses "one hundred twenty rupees" -> "120")
    await screen.findByText("What is your hourly wage (₹)?");
    const wageInput = screen.getByLabelText("You said") as HTMLInputElement;
    expect(wageInput.value).toBe("");
    fireEvent.change(wageInput, { target: { value: "one hundred twenty rupees" } });
    fireEvent.click(screen.getByRole("button", { name: "Finish setup" }));

    await waitFor(() => {
      expect(patchPayloads).toContainEqual({ days_per_piece_default: 4 });
      expect(patchPayloads).toContainEqual({ wage_rate_inr_hr: "120" });
    });
    expect(currentArtisan.days_per_piece_default).toBe(4);
    expect(currentArtisan.wage_rate_inr_hr).toBe("120");
  });
});
