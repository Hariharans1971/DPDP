import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import LandingPage from "@/app/page";

describe("LandingPage", () => {
  it("renders the main DPDP Ready headings and branding", () => {
    render(<LandingPage />);
    expect(
      screen.getByText(/Automated DPDP Compliance for Modern Indian Enterprises/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Enterprise Pillars for DPDP Readiness/i)).toBeInTheDocument();
  });

  it("renders call to action buttons", () => {
    render(<LandingPage />);
    expect(screen.getByRole("button", { name: /Get Started Free/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /View Demo Dashboard/i })).toBeInTheDocument();
  });
});
