# Resume Generation Service

A production-grade FastAPI microservice that renders structured resume JSON into professionally
formatted DOCX documents through a modular, component-based template engine.

An upstream system (typically an LLM) produces resume JSON; this service turns it into a
polished Word document and returns it to the caller. PDF conversion is explicitly out of
scope — another system handles that downstream.

---

## Architecture

```mermaid
flowchart TD
    LLM[LLM / upstream system] -->|Structured resume JSON| API

    subgraph Service["Resume Generation Service"]
        API[FastAPI<br/>middleware · error handlers] --> SVC[ResumeGenerationService<br/>limiter · idempotency · tracking]
        SVC --> ENG[RenderEngine<br/>pagination · page geometry]
        ENG --> TPL[Template registry<br/>modern / executive* / academic*]
        TPL --> CMP[Section components<br/>header · summary · experience · education<br/>skills · projects · certifications · publications<br/>patents · awards · achievements · languages · custom]
        CMP --> STY[StyleSheet + StyleFactory<br/>centralized typography]
        ENG --> VAL[DocxValidator<br/>post-render sanity checks]
    end

    VAL -->|DOCX bytes| CALLER[Caller]
    CALLER -.->|later| PDF[PDF converter<br/>separate system]
```

\* planned template slots — the registry makes adding them trivial (see
[Adding a new template](#adding-a-new-template)).

### Request flow

```mermaid
sequenceDiagram
    participant C as Client
    participant M as Middleware
    participant R as Route
    participant S as Service
    participant E as RenderEngine (thread)
    participant V as DocxValidator (thread)

    C->>M: POST /api/v1/resume/generate
    M->>M: size gate (413) · bind request_id · log start
    M->>R: request
    R->>R: content-type (415) · JSON parse (400) · schema (422)
    R->>S: GenerateResumeRequest
    S->>S: idempotency check (409) · concurrency slot (429)
    S->>E: render (template 404/503, failure 500)
    E-->>S: DOCX bytes + RenderExpectation
    S->>V: validate rendered document
    V-->>S: ValidationReport (failure → 500 + diagnostics)
    S-->>C: 200 DOCX + Content-Disposition
    C->>R: GET /api/v1/resume/status/{request_id}
    R-->>C: in_progress | completed | failed
```

### Design principles

- **Component architecture** — every resume section is a `SectionComponent` producing atomic
  `Block`s (`render()` / `validate()` / `estimate_height()`). Templates are just a stylesheet +
  a component map + a default order; the engine owns all pagination mechanics.
- **Centralized typography** — every font, size, color, and spacing value lives in one
  stylesheet module per template ([app/templates/modern/stylesheet.py](app/templates/modern/stylesheet.py)).
  Components contain **no** layout literals; positions derive from page geometry, so Letter
  and A4 both work from the same code.
- **Pagination contract** — a section that cannot fit in the remaining page space moves
  *entirely* to the next page; a heading is never stranded at a page bottom. Heuristic height
  estimation drives break placement, and Word-native `keep_with_next` / `keepLines` /
  widow-control rules guarantee correctness even when the heuristic is off.
- **Trust nothing you rendered** — every generated document is reopened and checked (margins,
  styles, headings, hyperlinks, orphans, empty tables) before the bytes leave the service.

---

## Folder structure

```
resume_docx_generator/
├── app/
│   ├── main.py                 # App factory; singletons wired in lifespan
│   ├── api/                    # HTTP layer
│   │   ├── deps.py             #   DI providers (app.state-backed, no globals)
│   │   ├── errors.py           #   Central exception handlers → error envelope
│   │   ├── middleware.py       #   Body-size gate, request-context logging
│   │   └── v1/                 #   generate, status, health routes
│   ├── core/                   # Cross-cutting concerns
│   │   ├── config.py           #   pydantic-settings (env-driven)
│   │   ├── logging.py          #   structlog JSON → stdout → CloudWatch
│   │   ├── concurrency.py      #   4-slot non-blocking limiter (429)
│   │   ├── tracking.py         #   TTL request registry (409 + status lookup)
│   │   └── exceptions.py       #   AppError taxonomy → HTTP mapping
│   ├── schemas/                # Pydantic v2 models (strict, PII-aware)
│   ├── styles/                 # Typography: tokens, StyleSheet, StyleFactory
│   ├── components/             # One component per resume section + docx primitives
│   ├── templates/              # Engine, measurer, registry, modern/
│   ├── services/               # ResumeGenerationService orchestrator
│   └── validators/             # Post-render DocxValidator
├── tests/                      # unit / integration / api suites + fixtures
├── infra/terraform/            # modules + staging/production environments
├── .github/workflows/          # ci.yml, deploy.yml
├── Dockerfile · docker-compose.yml · Makefile
└── sample_resume/              # Visual reference for the "modern" template
```

---

## Installation & local setup

Requirements: [uv](https://docs.astral.sh/uv/) (Python 3.13 is provisioned automatically).

```bash
git clone <repo-url> resume_docx_generator
cd resume_docx_generator
uv sync                      # creates .venv with Python 3.13 + all dependencies
```

### Running locally

```bash
make run                     # uvicorn with auto-reload on :8000
# or: uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive API docs: <http://localhost:8000/docs>

### Running with Docker

```bash
make docker-run              # docker compose up --build
# or:
docker build -t resume-generation-service:local .
docker run -p 8000:8000 -e LOG_LEVEL=DEBUG resume-generation-service:local
```

The image is a multi-stage build on `python:3.13-slim`, runs as a non-root user, and ships a
`HEALTHCHECK` against `/health/live`.

> **WSL note:** if `docker` is not found inside WSL, enable *WSL integration* for your distro
> in Docker Desktop → Settings → Resources.

---

## Configuration

All settings come from environment variables (see [.env.example](.env.example)), parsed by
pydantic-settings in [app/core/config.py](app/core/config.py):

| Variable | Default | Description |
|---|---|---|
| `LOG_LEVEL` | `INFO` | Root log level (`DEBUG`/`INFO`/`WARNING`/`ERROR`) |
| `AWS_REGION` | `us-east-1` | Region tag used in deployment metadata |
| `MAX_CONCURRENT_REQUESTS` | `4` | Simultaneous renders; excess requests get **429** |
| `DEFAULT_TEMPLATE` | `modern` | Template when the request omits one |
| `MAX_REQUEST_SIZE_MB` | `2` | Request body limit; larger bodies get **413** |
| `REQUEST_TTL_SECONDS` | `600` | How long request ids are remembered (idempotency + status) |

---

## API

### `POST /api/v1/resume/generate`

- **Consumes:** `application/json`
- **Produces:** `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
  (with a `Content-Disposition: attachment` filename)

Example request:

```bash
curl -X POST http://localhost:8000/api/v1/resume/generate \
  -H "Content-Type: application/json" \
  -d @tests/fixtures/full_resume.json \
  -o resume.docx
```

Body shape (all resume sections optional — send any subset):

```json
{
  "metadata": {
    "request_id": "req-2026-0731-001",
    "template": "modern",
    "document_name": "Arijit De Resume",
    "page_size": "letter",
    "font_family": null,
    "theme": "default",
    "section_order": ["summary", "experience", "education", "skills",
                      "publications", "projects", "certifications"]
  },
  "resume": {
    "personal_information": {
      "name": "Arijit De",
      "location": "Kolkata, India",
      "email": "arijitde2050@gmail.com",
      "phone": "+918981800329",
      "github": "https://github.com/arijitde92",
      "linkedin": "https://www.linkedin.com/in/de-arijit/"
    },
    "summary": "Senior AI Engineer (PhD) with 6+ years building **GenAI** systems...",
    "experience": [
      {
        "job_title": "Senior AI Engineer",
        "company": "Common Lab Ventures",
        "company_url": "https://example.com",
        "location": "Singapore",
        "work_mode": "Remote",
        "start_date": "SEP 2025",
        "end_date": "PRESENT",
        "bullets": ["Architected a multi-agent platform (**LangGraph**, **FastAPI**)..."]
      }
    ],
    "skills": [{"category": "Languages", "skills": ["Python", "C++", "SQL"]}],
    "certifications": [{"name": "Multi AI Agent Systems", "issuer": "CrewAI",
                        "year": "2025", "url": "https://verify.example.com/123"}]
  }
}
```

`**bold**` markers inside bullets, summaries, citations, and custom text render as bold runs.
Email, phone, GitHub, LinkedIn, website, company, project, and certification URLs become real
clickable Word hyperlinks.

### `GET /api/v1/resume/status/{request_id}`

Lifecycle lookup for a previously submitted request — useful when a client timed out and needs
to decide whether to retry (pairs with idempotency):

```json
{
  "request_id": "req-2026-0731-001",
  "status": "completed",
  "template": "modern",
  "submitted_at": "2026-07-31T12:00:00Z",
  "completed_at": "2026-07-31T12:00:01Z",
  "duration_ms": 412.7,
  "error_code": null,
  "sections_rendered": ["summary", "experience", "skills", "certifications"]
}
```

Statuses: `in_progress` · `completed` · `failed` (with `error_code`). Records expire after
`REQUEST_TTL_SECONDS`. A `failed` request id may be retried; in-progress/completed ids are
duplicates (409). The store is per-task — see [Future improvements](#future-improvements).

### Health probes

- `GET /health/live` — process liveness (Docker healthcheck)
- `GET /health/ready` — readiness incl. `active_renders` and loaded templates (ALB target group)

### Status codes & error envelope

Every non-2xx response uses:

```json
{"error": {"code": "TEMPLATE_NOT_FOUND", "message": "Unknown template 'executive'. Available: modern", "details": [{"template": "executive", "available": ["modern"]}]}}
```

| Status | Code | When |
|---|---|---|
| 200 | — | Document generated and validated |
| 400 | `BAD_REQUEST` | Body is not valid JSON |
| 404 | `TEMPLATE_NOT_FOUND` / `REQUEST_NOT_FOUND` | Unknown template / unknown or expired request id |
| 409 | `DUPLICATE_REQUEST` | `request_id` already accepted within the TTL |
| 413 | `PAYLOAD_TOO_LARGE` | Body exceeds `MAX_REQUEST_SIZE_MB` |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Content-Type is not `application/json` |
| 422 | `VALIDATION_FAILED` | Schema violations (details list `loc`/`msg`/`type`; input values are never echoed) |
| 429 | `TOO_MANY_REQUESTS` | All render slots busy (`Retry-After: 1`) |
| 500 | `RENDER_FAILED` / `DOCUMENT_VALIDATION_FAILED` / `INTERNAL_ERROR` | Render crash / post-render check failure (with per-check diagnostics) / unexpected error |
| 503 | `TEMPLATE_UNAVAILABLE` | Template registered but failed to load |

---

## Supported templates

| Template | Status | Description |
|---|---|---|
| `modern` | ✅ implemented | Single-column professional layout: Garamond display type, Calibri body, all-caps section headings, right-aligned dates, justified bullets with bold keywords, blue underlined hyperlinks. 0.75in margins on Letter or A4. |
| `executive`, `academic`, `minimal` | 🧩 planned | Slot in via the registry — see below. |

### Adding a new template

1. Create `app/templates/executive/` with a `stylesheet.py` (your design tokens — fonts,
   colors, spacing) building a `StyleSheet`.
2. Add `template.py`:

   ```python
   @register_template
   class ExecutiveTemplate(TemplateBase):
       name = "executive"

       def make_stylesheet(self, metadata): return build_stylesheet(metadata.page_size)
       def components(self): return {...}           # reuse existing components
       def default_section_order(self): return [...]
   ```

3. Import it in `load_builtin_templates()`
   ([app/templates/registry.py](app/templates/registry.py)).

No engine, API, or validator changes needed — components are template-agnostic because all
styling flows through the `StyleSheet`.

### Adding a new section

1. Add the schema model to [app/schemas/resume.py](app/schemas/resume.py) and a key to
   `SectionKey` ([app/schemas/enums.py](app/schemas/enums.py)).
2. Create a component in `app/components/` extending `SectionComponent` — implement
   `applies()` and `content_blocks()` (see
   [app/components/certifications.py](app/components/certifications.py) for a compact example).
3. Register it in each template's `components()` map and default order.
4. If it renders hyperlinks, add them to `collect_expected_hyperlinks`
   ([app/templates/engine.py](app/templates/engine.py)) so the validator enforces them.

---

## Testing

```bash
make test          # pytest with coverage gate (≥85%; currently ~96%)
make lint          # ruff + black --check
make typecheck     # mypy --strict
make check         # all of the above
```

The suite covers: schema validation, every error status (400/404/409/413/415/422/429/500),
concurrency behavior (exactly one 429 among five parallel requests), idempotency and
retry-after-failure, the status endpoint lifecycle (in-progress observed mid-render),
component-level XML assertions (hyperlink relationships, tab stops, table layout, bold runs),
pagination invariants (no orphan headings, no breaks on empty paragraphs, oversized-section
splitting), sparse resumes (publications-only, no-education, empty experience), post-render
validator detection of deliberately broken documents, and privacy guarantees (no resume
content in error responses, status responses, or logs).

---

## AWS deployment

### Recommended architecture

```mermaid
flowchart LR
    GH[GitHub Actions] -->|OIDC, no static keys| ECR[(ECR)]
    GH -->|update service| ECS
    U[Clients] --> ALB[ALB<br/>HTTPS · health checks]
    subgraph VPC
        ALB --> ECS[ECS Fargate<br/>2+ tasks, private subnets<br/>CPU autoscaling]
    end
    ECS -->|stdout JSON via awslogs| CW[CloudWatch Logs<br/>metric filters + alarms]
    ECS -.->|forward-provisioned| SM[Secrets Manager]
    IAM[IAM roles<br/>execution · task · deploy] --- ECS
```

**Why this shape:** DOCX rendering is CPU-bound Python — ECS Fargate gives per-task CPU
isolation, horizontal scaling, and no servers to patch. The ALB terminates TLS and performs
deep health checks against `/health/ready`. Logging needs no AWS SDK in-process: the app
writes structured JSON to stdout and the `awslogs` driver ships it to CloudWatch, where metric
filters (`level=error`, `DOCUMENT_VALIDATION_FAILED`) feed alarms. API Gateway is *optional*
in front of the ALB — add it only if you need API keys, per-client throttling, or WAF
integration; for internal service-to-service traffic the ALB alone is simpler and cheaper.

Each AWS resource, and why it exists:

| Resource | Purpose |
|---|---|
| **VPC** (2 AZ, public + private subnets) | ALB sits public; tasks are unreachable except through it |
| **ALB** | TLS termination, `/health/ready` checks, HTTP→HTTPS redirect |
| **ECS Fargate** | Runs the container; 1 uvicorn worker per task, scale = more tasks |
| **Application Auto Scaling** | Target-tracking on CPU 60% (rendering is CPU-bound) |
| **ECR** | Image registry; scan-on-push, lifecycle keeps last 10–20 images |
| **CloudWatch** | Log group + error/validation metric filters + 5xx/unhealthy-host alarms |
| **IAM** | Task-execution role (pull/logs/secrets), minimal task role, GitHub-OIDC deploy role |
| **Secrets Manager** | Forward-provisioned secret wired into the task definition for future needs |

### Deploying with Terraform

```bash
cd infra/terraform/environments/staging
# 1. Point backend.tf at your state bucket
# 2. terraform init
terraform apply -var github_repository="your-org/your-repo"

# Outputs: alb_dns_name, ecr_repository_url, deploy_role_arn
```

Then configure GitHub:

| Kind | Name | Value |
|---|---|---|
| Secret | `AWS_DEPLOY_ROLE_ARN` | `deploy_role_arn` output |
| Variable | `AWS_REGION` | e.g. `us-east-1` |
| Variable | `ECR_REPOSITORY` | `resume-generation-service` |
| Variable | `ECS_CLUSTER` / `ECS_SERVICE` / `ECS_TASK_FAMILY` | e.g. `resume-service-staging` |
| Variable | `CONTAINER_NAME` | e.g. `resume-service-staging` |

First deploy: push any image to ECR manually (or run the Deploy workflow once) so the ECS
service has something to start. Production additionally requires `certificate_arn` (ACM) and
uses per-AZ NAT + 2+ tasks. The `production` GitHub environment can require manual approval.

**Rollback:** re-run the Deploy job from a previous commit, or
`aws ecs update-service --task-definition <family>:<previous-revision>`.

---

## CI/CD

**CI** ([.github/workflows/ci.yml](.github/workflows/ci.yml)) on every PR and push to main:

```
lint (ruff + black) ─┐
typecheck (mypy)     ─┼→ test (pytest, ≥85% cov) → docker build → Trivy scan (fail on HIGH/CRITICAL)
terraform fmt+validate┘
```

**Deploy** ([.github/workflows/deploy.yml](.github/workflows/deploy.yml)) after CI succeeds on
main: assume the OIDC role → build & push `sha` + `latest` tags to ECR → render a new task
definition revision → `aws ecs deploy` with wait-for-stability. No long-lived AWS keys
anywhere; required secrets/variables are documented at the top of the workflow file.

---

## Operational notes

- **Concurrency:** the limiter admits `MAX_CONCURRENT_REQUESTS` renders and rejects the rest
  instantly with 429 + `Retry-After` — callers should retry with backoff. Rendering runs in
  worker threads (each request builds its own `Document`), keeping the event loop responsive.
- **Logging privacy:** logs carry request ids, template names, section *keys*, counts,
  durations, status — never names, emails, or resume text. This is asserted by tests.
- **CloudWatch Insights** — find one request end-to-end:
  `fields @timestamp, event, status_code, duration_ms | filter request_id = "req-..." | sort @timestamp`

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| 429 on most requests | Sustained load above 4 concurrent renders | Scale ECS `desired_count`, or raise `MAX_CONCURRENT_REQUESTS` if CPU allows |
| 409 unexpectedly | Same `request_id` reused within the TTL | Use unique ids per logical request; check `GET /status/{id}` before retrying |
| 500 `DOCUMENT_VALIDATION_FAILED` | A renderer bug tripped a post-render check | The `details` array names each failed check; file a bug with the payload shape (not the content) |
| Fonts look wrong in the DOCX | Garamond/Georgia/Calibri not installed on the viewing machine | Install the fonts, or pass `metadata.font_family` to substitute the body font |
| `docker: command not found` (WSL) | Docker Desktop WSL integration disabled | Docker Desktop → Settings → Resources → WSL integration |
| 413 for a reasonable resume | Very large embedded strings | Raise `MAX_REQUEST_SIZE_MB` |
| Terraform apply fails on OIDC provider | Provider already exists in the account | Import it: `terraform import module.iam.aws_iam_openid_connect_provider.github <arn>` |

## Future improvements

- **Shared request store** (Redis/DynamoDB) so idempotency and status lookups work across ECS
  tasks, not just per-task.
- **Async job mode** — `202 Accepted` + polling + S3 result download for very large batches.
- Additional templates (`executive`, `academic`, `minimal`) and theme variants.
- Font embedding in the DOCX for pixel-identical rendering on machines without Garamond.
- OpenTelemetry traces alongside the structured logs.
- Contract tests against the upstream LLM's JSON producer.
