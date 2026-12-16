import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AbebaLogo, StatusBadge, WeaveBand } from "../components/ui";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";
import "../i18n";
import { am } from "../i18n/am";
import { en } from "../i18n/en";
import * as api from "../lib/api";
import { computeHoldbackPreview, formatBirr, shortHash } from "../lib/format";
import { LoginPage } from "../pages/LoginPage";

describe("format helpers", () => {
  it("formats ETB values with 2 decimals and truncates hashes", () => {
    expect(formatBirr("7100.00")).toBe("Br 7,100.00");
    expect(formatBirr(null)).toBe("Br 0.00");
    expect(shortHash("abcdef1234567890", 6)).toBe("abcdef…");
  });

  it("matches Charter 6.9 worked payout example (N=10, C=1000, slot=1)", () => {
    const preview = computeHoldbackPreview(1000, 10, 1);
    expect(preview).toEqual({
      gross: 10000,
      premium: 200,
      holdback: 2700,
      net: 7100,
    });
  });
});

describe("i18n parity", () => {
  it("keeps top-level English and Amharic translation sections aligned", () => {
    expect(Object.keys(am).sort()).toEqual(Object.keys(en).sort());
  });
});

describe("UI primitives and LoginPage", () => {
  it("renders status badges, logo, weave band, and login form", async () => {
    vi.spyOn(api, "refreshAccessToken").mockResolvedValue(null);
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <ThemeProvider>
          <AuthProvider>
            <MemoryRouter>
              <AbebaLogo />
              <WeaveBand />
              <StatusBadge value="paid" />
              <LoginPage />
            </MemoryRouter>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("paid")).toBeInTheDocument();
    });
    expect(screen.getByLabelText(/phone number/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });
});
