import { describe, it, expect, beforeEach } from "vitest";
import { UserService } from "@/lib/services/user-service";
import { CompanyService } from "@/lib/services/company-service";
import { dbStore } from "@/lib/db-store";

describe("Authentication & Multi-Tenant Company Workspaces", () => {
  beforeEach(() => {
    // Clean test state if needed
  });

  it("creates a Company automatically after signup and assigns the user OWNER role", async () => {
    const signupData = {
      name: "Aaditya Patel",
      email: "aaditya@dataprivacy.in",
      organization: "Data Privacy Technologies",
      password: "SuperSecretPassword123!",
    };

    const result = await UserService.registerOwnerWithCompany(signupData);

    expect(result.user).toBeDefined();
    expect(result.company).toBeDefined();
    expect(result.user.name).toBe("Aaditya Patel");
    expect(result.user.email).toBe("aaditya@dataprivacy.in");
    expect(result.user.role).toBe("OWNER"); // Requirement 3: First user is OWNER
    expect(result.company.name).toBe("Data Privacy Technologies"); // Requirement 2: Company auto-created
    expect(result.user.company_id).toBe(result.company.id);
  });

  it("hashes password with bcrypt and verifies credentials successfully", async () => {
    const signupData = {
      name: "Rohit Deshmukh",
      email: "rohit@fintechindia.org",
      organization: "FinTech India Payments",
      password: "SecurePassword999!",
    };

    await UserService.registerOwnerWithCompany(signupData);

    // Verify valid credentials
    const authSuccess = await UserService.authenticateCredentials(
      "rohit@fintechindia.org",
      "SecurePassword999!"
    );
    expect(authSuccess).not.toBeNull();
    expect(authSuccess?.user.role).toBe("OWNER");
    expect(authSuccess?.companyName).toBe("FinTech India Payments");

    // Verify invalid password fails
    const authFail = await UserService.authenticateCredentials(
      "rohit@fintechindia.org",
      "WrongPassword123"
    );
    expect(authFail).toBeNull();
  });

  it("provisions Google OAuth users automatically with Company workspace and OWNER role", async () => {
    const googleUser = {
      name: "Sunita Rao",
      email: "sunita.rao@gmail.com",
    };

    const res = await UserService.handleGoogleUser(googleUser);
    expect(res.user.role).toBe("OWNER");
    expect(res.user.company_id).toBe(res.company.id);
    expect(res.company.name).toBe("Sunita Rao's Organization");
  });

  it("enforces company-level tenant isolation across team queries", async () => {
    // Create Tenant 1
    const tenant1 = await UserService.registerOwnerWithCompany({
      name: "Owner One",
      email: "owner1@tenant1.com",
      organization: "Tenant 1 Enterprise",
      password: "Password1234!",
    });

    // Create Tenant 2
    const tenant2 = await UserService.registerOwnerWithCompany({
      name: "Owner Two",
      email: "owner2@tenant2.com",
      organization: "Tenant 2 Enterprise",
      password: "Password1234!",
    });

    // Add member to Tenant 1
    await UserService.addTeamMember(
      tenant1.company.id,
      {
        name: "Member One",
        email: "member1@tenant1.com",
        role: "MEMBER",
      },
      "OWNER"
    );

    // Retrieve teams
    const tenant1Team = await UserService.getCompanyTeam(tenant1.company.id);
    const tenant2Team = await UserService.getCompanyTeam(tenant2.company.id);

    // Tenant 1 should only have Tenant 1 members
    expect(tenant1Team.length).toBe(2);
    expect(tenant1Team.every((u) => u.company_id === tenant1.company.id)).toBe(true);

    // Tenant 2 should only have Tenant 2 members
    expect(tenant2Team.length).toBe(1);
    expect(tenant2Team.every((u) => u.company_id === tenant2.company.id)).toBe(true);
    expect(tenant2Team.some((u) => u.email === "member1@tenant1.com")).toBe(false);
  });

  it("enforces RBAC: OWNER & ADMIN can manage settings, MEMBER cannot", async () => {
    const signup = await UserService.registerOwnerWithCompany({
      name: "Kavita Krishnan",
      email: "kavita@privacyfirst.io",
      organization: "Privacy First Org",
      password: "SecurePass1234!",
    });

    // OWNER can update
    const ownerUpdate = await CompanyService.updateCompanySettings(
      signup.company.id,
      { name: "Privacy First Technologies", state: "Karnataka" },
      "OWNER"
    );
    expect(ownerUpdate.success).toBe(true);
    expect(ownerUpdate.company?.name).toBe("Privacy First Technologies");

    // ADMIN can update
    const adminUpdate = await CompanyService.updateCompanySettings(
      signup.company.id,
      { website: "https://privacyfirst.io" },
      "ADMIN"
    );
    expect(adminUpdate.success).toBe(true);

    // MEMBER cannot update
    const memberUpdate = await CompanyService.updateCompanySettings(
      signup.company.id,
      { name: "Hacked Company Name" },
      "MEMBER"
    );
    expect(memberUpdate.success).toBe(false);
    expect(memberUpdate.error).toContain("Forbidden");
  });

  it("enforces RBAC: OWNER & ADMIN can manage team members, MEMBER cannot", async () => {
    const signup = await UserService.registerOwnerWithCompany({
      name: "Deepak Chawla",
      email: "deepak@dataguard.co",
      organization: "DataGuard Compliance",
      password: "SecurePass1234!",
    });

    // MEMBER cannot invite team member
    const memberInvite = await UserService.addTeamMember(
      signup.company.id,
      { name: "Unauthorized Add", email: "unauth@dataguard.co", role: "MEMBER" },
      "MEMBER"
    );
    expect(memberInvite.success).toBe(false);
    expect(memberInvite.error).toContain("Forbidden");

    // OWNER can invite team member
    const ownerInvite = await UserService.addTeamMember(
      signup.company.id,
      { name: "Dev Engineer", email: "dev@dataguard.co", role: "MEMBER" },
      "OWNER"
    );
    expect(ownerInvite.success).toBe(true);
    expect(ownerInvite.user?.role).toBe("MEMBER");

    // Protect last OWNER from being deleted or demoted
    const demoteOwner = await UserService.updateTeamMemberRole(
      signup.company.id,
      signup.user.id,
      "MEMBER",
      "OWNER",
      signup.user.id
    );
    expect(demoteOwner.success).toBe(false);
    expect(demoteOwner.error).toContain("at least one OWNER");
  });
});
