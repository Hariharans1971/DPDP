import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { signIn } from "next-auth/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { LoginForm } from "@/components/auth/login-form";
import { SignupForm } from "@/components/auth/signup-form";
import { SettingsForm } from "@/components/dashboard/settings-form";
import { TeamManager } from "@/components/dashboard/team-manager";
import { NewDataSourceForm } from "@/components/data-sources/new-data-source-form";

describe("Frontend Component Flows", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders LoginForm, validates empty inputs, and handles credentials error", async () => {
    vi.mocked(signIn).mockResolvedValue({
      error: "CredentialsSignin",
      status: 401,
      ok: false,
      url: null,
    });

    render(<LoginForm />);
    fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));

    await waitFor(() => {
      expect(screen.getByText(/Email is required/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Work Email/i), {
      target: { value: "dpo@acme.in" },
    });
    fireEvent.change(screen.getByLabelText(/Password/i), {
      target: { value: "wrongpass" },
    });
    fireEvent.click(screen.getByRole("button", { name: /^Sign In$/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Invalid email or password\. Please try again\./i)
      ).toBeInTheDocument();
    });
  });

  it("renders SignupForm and validates mismatched passwords", async () => {
    render(<SignupForm />);

    fireEvent.change(screen.getByLabelText(/Full Name/i), {
      target: { value: "Priya Sharma" },
    });
    fireEvent.change(screen.getByLabelText(/Organization/i), {
      target: { value: "Acme FinTech" },
    });
    fireEvent.change(screen.getByLabelText(/Work Email/i), {
      target: { value: "priya@acme.in" },
    });
    fireEvent.change(screen.getByLabelText(/^Password$/i), {
      target: { value: "StrongPass123" },
    });
    fireEvent.change(screen.getByLabelText(/Confirm Password/i), {
      target: { value: "DifferentPass123" },
    });

    fireEvent.click(screen.getByRole("button", { name: /Create Fiduciary Account/i }));

    await waitFor(() => {
      expect(screen.getByText(/Passwords do not match/i)).toBeInTheDocument();
    });
  });

  it("renders NewDataSourceForm, validates file extensions, and switches to manual entry", async () => {
    render(<NewDataSourceForm />);

    expect(screen.getByText(/1\. Data Source Details/i)).toBeInTheDocument();

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    expect(fileInput).toBeTruthy();

    const badFile = new File(["MZ..."], "malware.exe", {
      type: "application/octet-stream",
    });
    fireEvent.change(fileInput, { target: { files: [badFile] } });

    await waitFor(() => {
      expect(screen.getByText(/Invalid file type '\.exe'/i)).toBeInTheDocument();
    });

    // Switch to Manual Entry and add a field row
    fireEvent.click(screen.getByText("Manual Entry"));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Add Another Field/i })).toBeInTheDocument();
    });
    const beforeInputs = screen.getAllByPlaceholderText(/Field Name/i).length;
    fireEvent.click(screen.getByRole("button", { name: /Add Another Field/i }));
    expect(screen.getAllByPlaceholderText(/Field Name/i).length).toBe(beforeInputs + 1);
  });

  it("enforces MEMBER read-only UI and OWNER invite flow in TeamManager", async () => {
    const members = [
      {
        id: "u1",
        name: "Priya Owner",
        email: "priya@acme.in",
        role: "OWNER" as const,
        company_id: "c1",
        created_at: new Date(),
        updated_at: new Date(),
      },
      {
        id: "u2",
        name: "Rahul Member",
        email: "rahul@acme.in",
        role: "MEMBER" as const,
        company_id: "c1",
        created_at: new Date(),
        updated_at: new Date(),
      },
    ];

    const { unmount } = render(
      <TeamManager
        initialMembers={members}
        currentUserId="u2"
        currentUserRole="MEMBER"
        companyName="Acme FinTech"
      />
    );
    expect(screen.getByText(/View-Only Permissions/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Add Team Member/i })).not.toBeInTheDocument();
    unmount();

    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            success: true,
            data: {
              id: "u3",
              name: "Arjun Nair",
              email: "arjun@acme.in",
              role: "ADMIN",
              company_id: "c1",
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
          }),
          { status: 201 }
        )
      )
    );

    render(
      <TeamManager
        initialMembers={members}
        currentUserId="u1"
        currentUserRole="OWNER"
        companyName="Acme FinTech"
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /Add Team Member/i }));
    fireEvent.change(screen.getByLabelText(/Full Name/i), {
      target: { value: "Arjun Nair" },
    });
    fireEvent.change(screen.getByLabelText(/Work Email/i), {
      target: { value: "arjun@acme.in" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Confirm & Add/i }));

    await waitFor(() => {
      expect(screen.getByText(/Team member Arjun Nair added successfully/i)).toBeInTheDocument();
      expect(screen.getByText("Arjun Nair")).toBeInTheDocument();
    });
  });

  it("enforces MEMBER read-only mode and OWNER save flow in SettingsForm", async () => {
    const company = {
      id: "a0000000-0000-0000-0000-000000000001",
      name: "Acme FinTech",
      industry: "FinTech",
      website: "https://acmefintech.in",
      country: "IN",
      state: "Maharashtra",
      brand_color: "#059669",
      ai_enabled: true,
      dpdp_readiness_score: 82.5,
    };

    const { unmount } = render(<SettingsForm initialCompany={company} userRole="MEMBER" />);
    expect(screen.getByText(/Read-only Workspace Access/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Save Changes/i })).not.toBeInTheDocument();
    unmount();

    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify({ success: true, data: company }), { status: 200 })
      )
    );

    render(<SettingsForm initialCompany={company} userRole="OWNER" />);
    fireEvent.change(screen.getByLabelText(/Company Name/i), {
      target: { value: "Acme FinTech India Pvt Ltd" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Save Changes/i }));

    await waitFor(() => {
      expect(screen.getByText(/Company settings successfully updated/i)).toBeInTheDocument();
    });
  });
});
