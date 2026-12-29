# Engineering case studies — Jad Haidar

These summaries describe publicly documented projects in my personal portfolio. They distinguish implemented or documented scope from planned capabilities; they do not assert exclusive authorship, client results or production readiness.

## Dentisflow — healthcare business systems

**Problem:** Coordinate patient records, appointments, treatment planning and billing in a dental practice.

**Architecture:** FastAPI, Nuxt, PostgreSQL and modular application layers. Modules communicate through an event bus; the AI copilot uses application operations rather than a separate data path.

**Engineering focus:** Module boundaries, authorization, workflow integration and agentic tooling.

**Evidence and limits:** [Repository and architecture documentation](https://github.com/jadh1/dentalsystem). No public software license is granted; clinical readiness is not asserted.

## Dentisflow Mobile — patient experience

**Problem:** Present dental information and clinic-link workflows on mobile devices.

**Architecture:** Expo, React Native, TypeScript and SVG illustrations; English, Arabic and French interfaces.

**Engineering focus:** Cross-platform UI, responsive layouts, localization and integration boundaries.

**Evidence and limits:** [README, screenshots and development checks](https://github.com/jadh1/dentialsystemapplication). Development build with fictional sample data; native device acceptance remains pending.

## Learning management system — AI-assisted education

**Problem:** Deliver courses, video lessons, quizzes, progress tracking and contextual tutoring.

**Architecture:** Next.js, Convex, Clerk, Mux and AI SDK. Server-side access checks distinguish public, enrolled, paid and administrative workflows.

**Engineering focus:** Subscription entitlements, reactive data, content delivery and AI tool integration.

**Evidence and limits:** [Setup, data model and tutor architecture](https://github.com/jadh1/lms). External integrations require configuration; the README documents known limitations.

## Property-listing — real estate workflows

**Problem:** Connect property discovery with agent listing and lead management.

**Architecture:** Next.js, React, Sanity CMS, Clerk and Mapbox; typed content queries and server actions.

**Engineering focus:** Content modeling, map-based discovery, role-specific dashboards and subscription workflows.

**Evidence and limits:** [Features, diagrams and setup](https://github.com/jadh1/Property-listing). Refer to the repository license and original attribution; commercial rights are not asserted.

## Private company cloud — collaboration infrastructure

**Problem:** Provide controlled file sharing and browser-based document collaboration.

**Architecture:** Nextcloud, ONLYOFFICE, Traefik, MariaDB, Redis and containerized services.

**Engineering focus:** Storage preflight checks, isolated administration, backup validation and staged deployment.

**Evidence and limits:** [Architecture and operational documentation](https://github.com/jadh1/Copmany-Nas-server). Offsite backup and production infrastructure readiness remain subject to deployment and verification.

## Learnixy

[Learnixy](https://github.com/jadh1/Learnixy) is an early-stage professional networking concept, not an implemented product case study.
