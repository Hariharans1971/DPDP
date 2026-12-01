import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen flex flex-col justify-center items-center p-4 bg-muted/30">
      <div className="mb-6">
        <Link href="/" className="flex items-center space-x-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-600 text-white shadow">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <span className="font-extrabold text-2xl tracking-tight text-foreground">
            DPDP<span className="text-emerald-600">Ready</span>
          </span>
        </Link>
      </div>

      <div className="w-full max-w-md">{children}</div>

      <div className="mt-8 text-center text-xs text-muted-foreground">
        <Link href="/" className="hover:underline">
          ← Back to Homepage
        </Link>
      </div>
    </div>
  );
}
