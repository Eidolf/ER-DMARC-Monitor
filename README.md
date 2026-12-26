# DMARC Monitoring & Reporting System

A comprehensive, scalable system designed to ingest, process, and analyze DMARC reports (RUA/RUF). This system provides complete visibility into email authentication, unauthorized sender activity, and multi-domain SPF/DKIM compliance policies using an advanced microservices backend and a containerized deployment strategy.

## Project ecosystem

- [Agent instructions](AGENTS.md)
- [Project profile](https://github.com/Eidolf/ER-KnowledgeBase/blob/main/Projects/ER-DMARC-Monitor/README.md) (private)
- [Knowledge-Platform](https://github.com/Eidolf/Knowledge-Platform)

## Architecture

The system follows a microservice-oriented design separated into ingestion, queueing, processing, data storage, and presentation layers.
- **`smtp-ingester`**: The external-facing component to securely receive and validate incoming DMARC emails.
- **`dmarc-parser`**: Asynchronous worker node to uncompress and parse XML payloads.
- **`api`**: REST/GraphQL backend providing policy configurations and data aggregation.
- **`frontend`**: Visualization web dashboard for interacting with domain and intelligence reports.
- **`broker`**: Async task and payload queuing via Redis.

## Deployment & Configuration

The system is configured to run fully containerized via Docker for test, staging, and production environments.

### Docker Compose Reference
Here is the baseline configuration that orchestrates the system:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      - POSTGRES_USER=dmarc_admin
      - POSTGRES_PASSWORD=secure_dmarc_pass
      - POSTGRES_DB=dmarc_monitor
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - dmarc-backend

  redis:
    image: redis:alpine
    restart: unless-stopped
    networks:
      - dmarc-backend

  api:
    build: ./api
    restart: unless-stopped
    environment:
      - DB_DSN=postgresql+psycopg://dmarc_admin:secure_dmarc_pass@postgres:5432/dmarc_monitor
      - REDIS_URL=redis://redis:6379/0
      - JWT_SECRET=change_me_in_production
    ports:
      - "13061:8080"
    depends_on:
      - postgres
      - redis
    networks:
      - dmarc-backend
      - dmarc-frontend

  frontend:
    build: ./frontend
    restart: unless-stopped
    ports:
      - "13060:80"
    networks:
      - dmarc-frontend

  smtp-ingester:
    build: ./smtp-ingester
    restart: unless-stopped
    environment:
      - BROKER_URL=redis://redis:6379/0
      - RECIPIENT_DOMAINS=report.dmarc.domain.com
    ports:
      - "13062:2525"
    volumes:
      - raw-payloads:/data/raw
    networks:
      - dmarc-backend

  dmarc-parser:
    build: ./dmarc-parser
    restart: unless-stopped
    environment:
      - BROKER_URL=redis://redis:6379/0
      - DB_DSN=postgresql+psycopg://dmarc_admin:secure_dmarc_pass@postgres:5432/dmarc_monitor
    depends_on:
      - postgres
      - redis
    volumes:
      - raw-payloads:/data/raw
    networks:
      - dmarc-backend

networks:
  dmarc-backend:
    driver: bridge
  dmarc-frontend:
    driver: bridge

volumes:
  pgdata:
  raw-payloads:
```

### 🔒 Security Setup (Production Readiness)
The default Docker Compose configuration contains hardcoded credentials and secrets intended strictly for **local development only**. Do not run this default setup unchanged in production environments.

Before starting this stack in a live or exposed environment, you **must** update the variables in your configuration and provision production credentials:

1. **Database Passwords:**
   Change `POSTGRES_PASSWORD=secure_dmarc_pass` in `postgres` to a strong, generated password. Ensure both `api` and `dmarc-parser` services reference this single shared secret source in their `DB_DSN` settings (e.g. via environment variable injection). If the database password contains special characters, you MUST URL-encode the password in the connection URI (`DB_DSN`).
2. **API Authentication JWT:**
   Change `JWT_SECRET=change_me_in_production` under the `api` service. This is used to sign authentication tokens for the dashboard.
3. **Ingestion Restrictions:**
   Change `RECIPIENT_DOMAINS=report.dmarc.domain.com` under `smtp-ingester` to your actual reporting domains to reject fast-spam and relay attempts.
4. **Ports:**
   Ensure ports `13060` (Frontend) and `13061` (API) are behind a secure reverse proxy terminating SSL (like Nginx/Traefik). Port `13062` (Mapped to SMTP) should be forwarded from port `25` on your firewall.

## Startup
To build and launch the ecosystem for local development:
```bash
docker compose up -d --build
```

All services use Docker's `unless-stopped` restart policy. After a Docker host restart,
Docker restarts the containers unless they were explicitly stopped. Ensure the Docker
daemon itself is enabled to start on boot; the restart policy cannot start containers
while the daemon is stopped.

> **Note:** Production deployment requires replacing all default secrets and provisioning administrator credentials before startup.

### 🔑 Default Credentials (First Start / Local Development Only)
In local development mode, you can log in to the dashboard at `http://localhost:13060` with the following default administrator credentials:
* **Username**: `admin`
* **Password**: `admin123`
* **Email**: `admin@local`

> [!WARNING]
> These credentials are provided for local testing only. Production environments must provision custom administrator credentials prior to system startup and immediately rotate any default accounts.

## Architecture Documentation

This repository contains arc42-compliant software architecture documentation located under `docs/arc42/`.

### Location & Structure

- `docs/arc42/`: Contains the 12 arc42 chapters in AsciiDoc format (`01-introduction-and-goals.adoc` to `12-glossary.adoc`).
- `docs/diagrams/`: Architecture diagrams and visual resources.
- `docs/generated/`: Build output directory for generated reports, cache, and site artifacts.

### Manual GitHub Actions Workflow

The architecture documentation is maintained and built via a manually startable GitHub Actions workflow (`.github/workflows/architecture-docs-manual.yml`).

> **Note:** The workflow does **NOT** trigger automatically on `push`, `pull_request`, `schedule`, `release`, or `workflow_run` events.

#### How to Run via GitHub UI

1. Navigate to **Actions** tab in GitHub.
2. Select **Architecture Documentation (Manual)** workflow.
3. Click **Run workflow**.
4. Configure optional inputs:
   - **`since_ref`**: Git ref/tag/commit as diff base (default: previous git tag or fallback).
   - **`target_ref`**: Git ref/tag/commit to document (default: current selected branch).
   - **`use_ai`**: Set `true` to enable AI-assisted documentation updates (default: `false`).
   - **`create_pull_request`**: Set `true` to create a Pull Request with updated docs (default: `true`).
   - **`force_full_scan`**: Set `true` to ignore git diff and scan all doc-relevant files (default: `false`).

#### Secrets & AI Configuration

To enable AI-assisted documentation updates when selecting `use_ai=true`, configure one of the following secrets in GitHub Repository Settings (**Settings > Secrets and variables > Actions**):

- `ANTHROPIC_API_KEY`: Anthropic Claude API key.
- `OPENAI_API_KEY`: OpenAI API key (or compatible API).

*If `use_ai=true` is chosen but no AI API key is set in GitHub Secrets, the AI update step emits a warning and gracefully skips without failing the build workflow.*

## Release management

The project follows the ER release standard with SemVer as its explicit
project-level exception: Stable releases use `MAJOR.MINOR.PATCH`, and Nightly
releases use that next Stable candidate with a UTC timestamp and unique Actions
run ID. The first official Stable candidate is `1.0.0`; this change does not
publish it.

Stable Git tags (`vMAJOR.MINOR.PATCH`) are the version source of truth. The
release validator compares every candidate with the highest Stable tag; Nightly
tags never advance that baseline. Container tags omit the leading `v`, and the
mutable `latest` GitHub Release and container aliases are set only for Stable
releases.

Both release workflows are manual and must be started from the `main` branch:

1. Open **Actions** and choose **Release Stable** or **Release Nightly**.
2. Select **Run workflow**. For Stable, enter the next SemVer version; the
   initial version is `1.0.0`. For Nightly, enter the Stable candidate to test.
3. Python unit tests and the frontend production build run first. After version
   validation, all four versioned Docker images are built and published. Only
   after every image succeeds does the workflow create or verify the GitHub
   Release and its immutable `v` tag. Stable then promotes the images to
   `latest`; Nightly is a GitHub pre-release and never updates either `latest`
   alias.

Stable versions must be greater than the highest Stable tag. With no Stable tag,
only `1.0.0` is accepted. Nightlies use `1.0.0` before the first Stable tag;
afterwards they must target a greater Stable candidate. Repeated Nightlies for
that candidate do not change the baseline. Beta and Release Candidate releases
are not supported. The Docker-build workflow is reusable by the Stable and
Nightly release workflows and has no independent trigger, so versioned image
publication cannot be started separately.

If a workflow fails, use the same Actions run to retry. The workflow creates a
GitHub Release (and its tag, if needed) only after all versioned image pushes
succeed. A pre-existing tag must point to the same commit, and an existing
matching Release is reused; conflicting tags or Release types fail explicitly.
Nightly retries reuse the run's existing Nightly tag. A partially completed
versioned registry push is not automatically deleted; those version tags remain
non-`latest` without an official Release. Stable `latest` aliases are promoted
only after the GitHub Release exists; a partial alias promotion can be retried
without deleting tags. An older retry will not move GitHub or container
`latest` back after a newer Stable release has superseded it.

Before a release, ensure repository Actions settings allow the workflow
`GITHUB_TOKEN` to write repository contents and packages. No version file or
separate mutable version value is maintained; the Git tags and published GitHub
Releases provide the release history. For the Pages deployment workflow, set
**Settings > Pages > Build and deployment > Source** to **GitHub Actions**.

#### Downloading Artifacts

After workflow completion:
1. Open the specific workflow run execution page.
2. Scroll to the **Artifacts** section.
3. Download `architecture-docs-site` (contains generated HTML documentation and PDF if available).

#### Building Documentation Locally (Without AI)

To execute the documentation build locally without running AI updates:

```bash
# Make build script executable
chmod +x scripts/build-architecture-docs.sh

# Run documentation build
./scripts/build-architecture-docs.sh
```

Generated outputs will be placed in `docs/generated/site/`.

#### Reviewing AI-Generated Documentation

All updates performed with `use_ai=true` MUST be reviewed by human maintainers. Any uncertain AI inferences will be flagged with `TODO: REVIEW REQUIRED` in the AsciiDoc files.

## Impression
<img width="1127" height="1166" alt="image" src="https://github.com/user-attachments/assets/18b68210-799f-4b57-a3ea-762ca618840b" />
