import Link from "next/link";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { LoginForm } from "@/components/auth/login-form";

export const metadata = {
  title: "Sign In | DPDP Ready",
  description: "Sign in to your DPDP Ready Compliance Workspace",
};

export default function LoginPage() {
  return (
    <Card className="border shadow-lg">
      <CardHeader className="space-y-1 text-center">
        <CardTitle className="text-2xl font-bold">Welcome back</CardTitle>
        <CardDescription>
          Sign in to access your DPDP compliance portal and scanner controls
        </CardDescription>
      </CardHeader>
      <CardContent>
        <LoginForm />
      </CardContent>
      <CardFooter className="flex flex-col space-y-2 text-center text-xs text-muted-foreground border-t pt-4">
        <div>
          Don&apos;t have an account?{" "}
          <Link
            href="/signup"
            className="font-semibold text-emerald-600 hover:underline"
          >
            Create Fiduciary Account
          </Link>
        </div>
        <div className="text-[11px] text-muted-foreground/80">
          Demo login: <span className="font-mono text-emerald-700 dark:text-emerald-400">admin@acmefintech.in</span> / <span className="font-mono text-emerald-700 dark:text-emerald-400">password123</span>
        </div>
      </CardFooter>
    </Card>
  );
}
