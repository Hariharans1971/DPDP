import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t bg-muted/40">
      <div className="container py-12 md:py-16">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="space-y-3 md:col-span-1">
            <div className="flex items-center space-x-2">
              <div className="flex h-7 w-7 items-center justify-center rounded-md bg-emerald-600 text-white">
                <ShieldCheck className="h-4 w-4" />
              </div>
              <span className="font-bold text-base tracking-tight">DPDP Ready</span>
            </div>
            <p className="text-xs text-muted-foreground leading-relaxed">
              Autonomous personal data discovery, consent governance, and audit trails tailored for India&apos;s Digital Personal Data Protection Act, 2023.
            </p>
          </div>

          <div>
            <h4 className="text-sm font-semibold mb-3">Product</h4>
            <ul className="space-y-2 text-xs text-muted-foreground">
              <li><Link href="/#scanner" className="hover:text-foreground">Data Scanner</Link></li>
              <li><Link href="/#consent" className="hover:text-foreground">Consent Manager</Link></li>
              <li><Link href="/#dpo" className="hover:text-foreground">DPO Audit Portal</Link></li>
              <li><Link href="/#breach" className="hover:text-foreground">Breach Notification</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="text-sm font-semibold mb-3">Compliance Resources</h4>
            <ul className="space-y-2 text-xs text-muted-foreground">
              <li><Link href="/docs/dpdp_compliance" className="hover:text-foreground">DPDP Act Checklist</Link></li>
              <li><Link href="/docs/architecture" className="hover:text-foreground">Data Flow Diagram</Link></li>
              <li><Link href="/docs/api" className="hover:text-foreground">API Specifications</Link></li>
              <li><Link href="/#security" className="hover:text-foreground">Security Baseline</Link></li>
            </ul>
          </div>

          <div>
            <h4 className="text-sm font-semibold mb-3">Company</h4>
            <ul className="space-y-2 text-xs text-muted-foreground">
              <li><Link href="/#about" className="hover:text-foreground">About Us</Link></li>
              <li><Link href="/#privacy" className="hover:text-foreground">Privacy Policy</Link></li>
              <li><Link href="/#terms" className="hover:text-foreground">Terms of Service</Link></li>
              <li><Link href="/#contact" className="hover:text-foreground">Contact Support</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-8 pt-8 border-t flex flex-col md:flex-row items-center justify-between text-xs text-muted-foreground">
          <p>© {new Date().getFullYear()} DPDP Ready Inc. All rights reserved.</p>
          <p className="mt-2 md:mt-0">Built for Enterprise Compliance with DPDP Act, 2023</p>
        </div>
      </div>
    </footer>
  );
}
