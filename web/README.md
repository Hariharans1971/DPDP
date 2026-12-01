# DPDP Ready - Web Application

Production-grade Next.js 14+ SaaS web portal for DPDP compliance orchestration, data discovery insights, and Data Fiduciary management.

## Tech Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript (Strict Mode enabled)
- **Styling**: Tailwind CSS, PostCSS, Autoprefixer
- **UI Components**: shadcn/ui design patterns, Lucide React icons
- **Form Handling & Validation**: React Hook Form, Zod
- **Authentication**: NextAuth.js (Email/Password credentials and Google OAuth)
- **API Client**: Separate frontend HTTP client targeting the Scanner service
- **Testing**: Vitest + React Testing Library + JSDOM
- **Linting & Formatting**: ESLint, Prettier

## Directory Structure

```
web/
├── src/
│   ├── app/
│   │   ├── (auth)/             # Login & Signup routes
│   │   ├── (dashboard)/        # Protected dashboard route
│   │   ├── api/auth/           # NextAuth route handler
│   │   ├── layout.tsx
│   │   └── page.tsx            # Clean enterprise landing page
│   ├── components/
│   │   ├── auth/               # LoginForm, SignupForm
│   │   ├── layout/             # Navbar, Footer, DashboardHeader, DashboardNav
│   │   ├── providers/          # NextAuth SessionProvider
│   │   └── ui/                 # Button, Input, Label, Card, Badge, Alert
│   ├── lib/
│   │   ├── api-client.ts       # Frontend API client
│   │   ├── auth.ts             # NextAuth configuration
│   │   ├── utils.ts            # Tailwind merge & clsx utility
│   │   └── validations/        # Zod validation schemas
│   └── types/                  # TypeScript interface definitions
├── tests/                      # Vitest test suite
├── package.json
└── tsconfig.json
```

## Running Locally

1. Install dependencies:
   ```bash
   npm install
   ```

2. Start the development server:
   ```bash
   npm run dev
   ```
   Open [http://localhost:3000](http://localhost:3000) in your browser.

3. Run tests:
   ```bash
   npm run test
   ```

4. Build for production:
   ```bash
   npm run build
   ```
