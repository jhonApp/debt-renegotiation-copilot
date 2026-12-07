# ADR-013 — CI/CD with GitHub Actions

Status: Accepted · Date: 2026-12-07 · Extends [ADR-010](ADR-010-test-levels.md)

## Context
The repository is public on GitHub and runs locally through docker compose. Tests already run through `make check`. There is no hosting target.

## Decision
- **CI** (`.github/workflows/ci.yml`) on every pull request and push to `main`: job `stack` copies `.env.example` to `.env.local` (throwaway placeholder values), runs `make up` and `make check`, so CI and a developer machine run the same targets; job `web` builds the frontend; job `secrets` runs gitleaks. CodeQL runs for Go, Python and TypeScript (`codeql.yml`).
- **No secrets in CI.** No LLM key is used. Live checks ([ADR-010](ADR-010-test-levels.md)) stay manual.
- **CD** (`cd.yml`) on push to `main` and `v*` tags publishes the three images to GHCR with SBOM and provenance. It does not deploy.
- Third-party actions are pinned by commit SHA; Dependabot updates them weekly with the Go, Python, npm and Docker dependencies.
- Workflows use `pull_request`, never `pull_request_target`, and default to read-only permissions.
- Branch protection on `main` requires the `stack`, `web` and `secrets` jobs and a pull request.
- Human-review gates stay local: owner approvals live outside the repository and CI does not read them.

## Alternatives
- Separate Go and Python jobs with service containers: duplicates the compose setup and drifts from `make check`.
- Deploy job: no environment exists.

## Consequences
- The `stack` job is the slowest (image builds); Docker layer caching is not used there.
- Images in GHCR are public because the repository is public.
