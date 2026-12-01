import { withAuth } from "next-auth/middleware";
import { NextResponse } from "next/server";

export default withAuth(
  function middleware(req) {
    const res = NextResponse.next();
    if (req.nextUrl.pathname.startsWith("/api/")) {
      res.headers.set("X-API-Version", "1");
      res.headers.set("Cache-Control", "no-store");
    }
    return res;
  },
  {
    callbacks: {
      authorized: ({ token, req }) => {
        const pathname = req.nextUrl.pathname;
        // Allow NextAuth endpoints, public registration, health/metrics probes, widget/rights portal, and bearer-authenticated SCIM
        if (
          pathname === "/api/health" ||
          pathname === "/api/v1/health" ||
          pathname === "/api/metrics" ||
          pathname.startsWith("/api/widget/") ||
          pathname.startsWith("/api/v1/widget/") ||
          pathname.startsWith("/api/privacy-rights/") ||
          pathname.startsWith("/api/v1/privacy-rights/") ||
          pathname.startsWith("/api/scim/") ||
          pathname.startsWith("/api/v1/scim/") ||
          pathname.startsWith("/api/auth/") ||
          pathname.startsWith("/api/v1/auth/")
        ) {
          return true;
        }
        return Boolean(token?.companyId);
      },
    },
    pages: {
      signIn: "/login",
    },
  }
);

export const config = {
  matcher: [
    "/dashboard",
    "/dashboard/:path*",
    "/api/:path*",
  ],
};
