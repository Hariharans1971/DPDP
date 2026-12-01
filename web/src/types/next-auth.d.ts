import "next-auth";
import { DefaultSession } from "next-auth";

export type UserRole =
  | "OWNER"
  | "ADMIN"
  | "MEMBER"
  | "SUPER_ADMIN"
  | "TENANT_OWNER"
  | "TENANT_ADMIN"
  | "COMPLIANCE_MANAGER"
  | "DPO"
  | "IT_ADMIN"
  | "AUDITOR";

declare module "next-auth" {
  interface Session {
    user: {
      id: string;
      role: UserRole;
      companyId: string;
      companyName?: string;
    } & DefaultSession["user"];
  }

  interface User {
    id: string;
    role: UserRole;
    companyId: string;
    companyName?: string;
  }
}

declare module "next-auth/jwt" {
  interface JWT {
    id: string;
    role: UserRole;
    companyId: string;
    companyName?: string;
  }
}
