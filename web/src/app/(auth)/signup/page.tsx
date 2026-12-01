import Link from "next/link";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { SignupForm } from "@/components/auth/signup-form";

export const metadata = {
  title: "Create Account | DPDP Ready",
  description: "Register your organization for DPDP Act compliance",
};

export default function SignupPage() {
  return (
    <Card className="border shadow-lg">
      <CardHeader className="space-y-1 text-center">
        <CardTitle className="text-2xl font-bold">Register Organization</CardTitle>
        <CardDescription>
          Onboard your Data Fiduciary workspace and start continuous compliance scanning
        </CardDescription>
      </CardHeader>
      <CardContent>
        <SignupForm />
      </CardContent>
      <CardFooter className="flex justify-center text-xs text-muted-foreground border-t pt-4">
        <div>
          Already registered?{" "}
          <Link
            href="/login"
            className="font-semibold text-emerald-600 hover:underline"
          >
            Sign in
          </Link>
        </div>
      </CardFooter>
    </Card>
  );
}
