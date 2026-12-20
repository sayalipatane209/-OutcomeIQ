import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "@/contexts/AuthContext";
import { ThemeProvider } from "@/contexts/ThemeContext";
import { ToastProvider } from "@/contexts/ToastContext";
import { LoginPage } from "@/pages/AuthPages";
import { BrandLogo } from "@/components/BrandLogo";
import { Badge, Button, EmptyState, ErrorState } from "@/components/ui/Primitives";

vi.mock("@/services/api", () => ({
  api: {
    get: vi.fn().mockResolvedValue({ data: { demo_enabled: true } }),
    post: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
  extractErrorMessage: (e: any) => e?.message || "Error",
}));

describe("OutcomeIQ Frontend Components", () => {
  it("renders LoginPage sign-in controls and demo panel", async () => {
    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <ThemeProvider>
          <ToastProvider>
            <AuthProvider>
              <MemoryRouter>
                <LoginPage />
              </MemoryRouter>
            </AuthProvider>
          </ToastProvider>
        </ThemeProvider>
      </QueryClientProvider>
    );

    expect(screen.getByText(/Sign in to your account/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/faculty\.ml@outcomeiq\.edu/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Sign In/i })).toBeInTheDocument();
    expect(await screen.findByText(/Local Development Demo Accounts/i)).toBeInTheDocument();
  });

  it("renders BrandLogo in expanded and collapsed states", () => {
    const { container, rerender } = render(<BrandLogo />);
    expect(screen.getByText(/OBE Analytics/i)).toBeInTheDocument();
    rerender(<BrandLogo collapsed />);
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it("renders UI primitives (Badge, Button, EmptyState, ErrorState)", () => {
    render(
      <div>
        <Badge variant="success">Level 3</Badge>
        <Button loading>Saving</Button>
        <EmptyState title="No records" description="Upload data first" />
        <ErrorState message="Backend offline" />
      </div>
    );
    expect(screen.getByText("Level 3")).toBeInTheDocument();
    expect(screen.getByText("Saving")).toBeInTheDocument();
    expect(screen.getByText("No records")).toBeInTheDocument();
    expect(screen.getByText("Backend offline")).toBeInTheDocument();
  });
});
