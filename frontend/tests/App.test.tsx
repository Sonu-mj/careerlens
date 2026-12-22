import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppRoutes } from "@/App";
import { EmptyState, ErrorState, LoadingState } from "@/components/common/StateBlocks";
import { clearSessionTokens } from "@/lib/apiClient";
import { MAX_RESUME_BYTES, validateResumeFileClient } from "@/services/resumeService";

describe("CareerLens AI Phase 02 Auth & Protected UI", () => {
  beforeEach(() => {
    clearSessionTokens();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              status: "ok",
              service: "CareerLens AI API",
              version: "0.2.0",
              environment: "test",
            }),
          } as Response;
        }
        if (url.endsWith("/api/v1/auth/csrf")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({ csrf_token: "test-csrf" }),
          } as Response;
        }
        // Default: no active refresh cookie
        return {
          ok: false,
          status: 401,
          json: async () => ({
            error: {
              code: "SESSION_EXPIRED",
              message: "No active refresh session found.",
              request_id: "req_test",
              details: [],
            },
          }),
        } as Response;
      }),
    );
  });

  afterEach(() => {
    clearSessionTokens();
    vi.unstubAllGlobals();
  });

  it("renders landing page and redirects unauthenticated protected routes to /login", async () => {
    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Sign in to CareerLens AI/i })).toBeInTheDocument();
    });
  });

  it("validates login credentials and displays invalid credential feedback", async () => {
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByLabelText(/Email address/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Email address/i), {
      target: { value: "invalid-email" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));
    expect(screen.getByText(/Please enter a valid email address/i)).toBeInTheDocument();
  });

  it("restores authenticated session via refresh cookie and allows protected route access + logout", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              status: "ok",
              service: "CareerLens AI API",
              version: "0.2.0",
              environment: "test",
            }),
          } as Response;
        }
        if (url.endsWith("/api/v1/auth/csrf")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({ csrf_token: "csrf-123" }),
          } as Response;
        }
        if (url.endsWith("/api/v1/auth/refresh")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              user: {
                id: "11111111-1111-1111-1111-111111111111",
                email: "aarav@university.edu",
                full_name: "Aarav Sharma",
                is_active: true,
                created_at: "2026-12-10T00:00:00Z",
              },
              tokens: {
                access_token: "jwt-access-token",
                token_type: "bearer",
                expires_in: 900,
                csrf_token: "csrf-456",
              },
            }),
          } as Response;
        }
        if (url.endsWith("/api/v1/auth/logout")) {
          return { ok: true, status: 204, json: async () => ({}) } as Response;
        }
        return { ok: false, status: 404, json: async () => ({}) } as Response;
      }),
    );

    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("Aarav Sharma")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Sign Out/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /Sign in to CareerLens AI/i })).toBeInTheDocument();
    });
  });

  it("renders reusable loading, error, and empty state components", () => {
    const onRetry = vi.fn();
    render(
      <div>
        <LoadingState label="Loading test" />
        <ErrorState message="Network timeout" onRetry={onRetry} />
        <EmptyState title="Nothing here" description="Upload a file later." />
      </div>,
    );

    expect(screen.getByLabelText("Loading test")).toHaveAttribute("aria-busy", "true");
    expect(screen.getByText("Network timeout")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Retry/i })).toBeInTheDocument();
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });

  it("validates resume file extension, empty size, and 8 MB limit client-side", () => {
    const validPdf = new File([new Uint8Array([1, 2, 3])], "resume.pdf", { type: "application/pdf" });
    expect(validateResumeFileClient(validPdf)).toBeNull();

    const wrongExt = new File(["hello"], "resume.txt", { type: "text/plain" });
    expect(validateResumeFileClient(wrongExt)).toMatch(/Unsupported file format/i);

    const emptyFile = new File([], "empty.docx");
    expect(validateResumeFileClient(emptyFile)).toMatch(/empty/i);

    const oversized = new File([new Uint8Array(MAX_RESUME_BYTES + 1)], "huge.pdf");
    expect(validateResumeFileClient(oversized)).toMatch(/8 MB/i);
  });
});
