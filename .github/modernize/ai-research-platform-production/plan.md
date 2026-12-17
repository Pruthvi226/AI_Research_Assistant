# Implementation Plan: Private Production AI Research Platform

**Project**: AI Research Summarizer
**Workspace**: `C:\Users\pruthviraj\Desktop\AI-Research_Summerizer`
**Plan scope**: Confirmed audit roadmap; no new assessment performed.

## Technical Framework

- **Backend**: Python 3.9+; Flask (per the backend dependency manifest)
- **Frontend**: JavaScript/React with Vite; npm
- **Current persistence**: To be confirmed against existing application code during execution; do not assume local files are durable in production
- **Hosting target**: Render backend and GitHub Pages frontend

## Overview

Evolve the research application into a private, multi-user production service while
preserving clear ownership boundaries for user data and research jobs. The work
will first establish identity, authorization, security, and durable application
foundations, then improve document-grounded research and discovery workflows,
and finally add operational visibility and release safeguards.

Implementation and automated verification are in scope. Production account
configuration, service provisioning, secret entry, live deployment, and changes
to external hosting settings are not authorized by this plan. The Render and
GitHub Pages targets guide compatibility and deployment readiness only.

## Hosting and Change Impact

| Component | Current / target | Planned outcome | External action |
|---|---|---|---|
| Backend | Flask / Render | Secure, durable, observable API and jobs | Render account/service setup excluded |
| Frontend | React + Vite / GitHub Pages | Private-user workflows and production build | Pages settings/domain setup excluded |
| Data and jobs | Existing behavior to verify | Durable, restart-safe data and job lifecycle | Approved database/queue configuration required |
| Identity | Existing behavior to verify | Authenticated users with tenant-scoped access | Identity provider configuration required |

## Phases

### Phase 1 — Secure platform foundation (tasks 001–003)

Implement authentication and deny-by-default authorization across every data
route, remediate the high npm advisory and enforce dependency auditing in CI,
then establish restart-safe persistence and job-processing boundaries compatible
with Render. Cover tenant isolation, migrations, failure/retry behavior, and
security checks with automated tests. No production service is provisioned.

### Phase 2 — Evidence-grounded research (tasks 004–008)

Make retrieval, answers, and briefings document-specific and evidence-backed;
support complex PDF layouts and OCR; improve citation exploration; and add
context-sensitive equation understanding and rendering. Test both supported
evidence paths and safe abstention when sources are insufficient.

### Phase 3 — Discovery and reproducibility (tasks 009–011)

Improve GitHub-based discovery with verifiable source evidence, provide
reproducible research code bundles, and refine discovery UX. External API use
must be configurable and tested without requiring live credentials.

### Phase 4 — Production operations (task 012)

Add privacy-conscious health, structured diagnostics, and operational signals
for API and job processing. Validate behavior locally and in CI without
connecting to or deploying a production environment.

## Execution and Verification Approach

- Execute in task order; each task has focused automated tests and must preserve
  prior task coverage. Do not mark a task complete based only on a successful
  build.
- Add unit and API-level tests for access control, ownership, failure modes,
  evidence attribution, and data/job lifecycle. Use deterministic fixtures or
  test doubles for external providers; never use live user data or credentials.
- Keep secrets out of source, plans, logs, and test fixtures. Never read `.env`.
- Preserve unrelated and untracked workspace content; limit edits to this
  checkout and the requested plan artifacts.
- Before release, obtain explicit owner configuration for the identity provider,
  durable database/job services, Render environment, GitHub Pages settings, and
  any external API access. Validate only after those approvals and configuration
  are supplied; this plan does not provision, deploy, commit, or push.

## Release Gates and External Configuration

The following are release prerequisites, not locally provisioned tasks:

1. Select and configure the production identity provider and trusted callback or
   origin settings.
2. Approve and configure durable production database and job-service resources
   supported by the selected Render setup; configure backups and retention.
3. Configure Render and GitHub Pages deployment settings, domains, CORS, and
   environment variables through their authorized owners.
4. Approve any GitHub API credentials or other third-party integrations.

Local implementation must fail clearly when required production configuration
is missing; it must not silently substitute mock integrations or ephemeral
storage in production mode.

## Scope and Safety Boundaries

- Implement the twelve roadmap items as sequenced in `.metadata/tasks.json`.
- No new assessment, production provisioning, live deployment, secret handling,
  commits, or pushes.
- Do not read `.env`; do not alter unrelated or untracked data.
- External identity, storage, queue, and API services may be exercised only with
  explicitly approved configuration; tests otherwise use controlled fixtures.
