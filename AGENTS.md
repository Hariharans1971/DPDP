# Engineering Guidelines & Rules

All AI agents and contributors must follow these 14 core rules in every coding prompt:

1. **Build only the requested feature**: Do not implement unrequested features or over-engineer.
2. **Do not change unrelated files**: Only touch files directly relevant to the current task.
3. **Use TypeScript strict mode**: Enforce strict typing with zero implicit `any`.
4. **Use modular services, not giant files**: Maintain clean, single-responsibility files and domain services.
5. **Add validation for every user input**: Validate all inputs using Zod (frontend/APIs) and Pydantic v2 (backend).
6. **Add proper error handling**: Gracefully handle and format errors across client and server boundaries.
7. **Add loading, empty, and error states in the UI**: Ensure UI components explicitly account for loading spinners, zero-record empty states, and error alerts.
8. **Do not store raw personal-data samples**: Strictly adhere to DPDP data minimization principles. Never store unencrypted or raw PII samples in logs, databases, or payloads.
9. **Hash or mask sensitive values**: Redact, mask, or hash sensitive values (e.g., Aadhaar, PAN, phone numbers).
10. **Ensure company-level data isolation**: Enforce tenant isolation by organization ID across all database queries, storage keys, and cache entries.
11. **Add tests for critical logic**: Provide unit and integration tests (Pytest for backend, Vitest for frontend).
12. **Run linting and tests before finishing**: Validate that linting (ESLint, Ruff) and tests pass before completing tasks.
13. **Return a summary of**:
    - Files changed / created
    - APIs added or updated
    - Database changes / migrations
    - Testing steps and outcomes
14. **Clarify unclear requirements**: If any requirement is unclear, ask before implementing.
