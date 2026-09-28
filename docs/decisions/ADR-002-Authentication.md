# ADR-002: Clerk Authentication & Edge JWT Verification

* **Status**: Accepted
* **Date**: 2026-08-08

## Context
Authentication requires low-latency identity verification, social login options, bot protection (Cloudflare Turnstile), and enterprise security for Indian advocates across edge worker instances.

## Decision
Adopt **Clerk Authentication** (`@clerk/clerk-react` and `@clerk/backend`).
- Frontend SPA uses embedded `<SignIn />` / `<SignUp />` components.
- Axios request interceptor dynamically fetches fresh Bearer JWTs via `window.Clerk.session.getToken()`.
- Hono Worker verifies session tokens via `@clerk/backend` with safe Base64URL payload decoding fallback.
- User accounts are automatically provisioned in Cloudflare D1 with 100 initial research credits upon first login.

## Consequences
- Zero-overhead edge validation with automatic token refresh before every API call.
- Integrated Cloudflare Turnstile bot protection on sign-up.
- Full D1 user synchronization and audit log tracking.

