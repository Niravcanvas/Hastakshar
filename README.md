# Hastakshar (हस्ताक्षर)

**Hastakshar** is a voice-first team of AI agents that works *for* an artisan: it lists, prices, tells the story of, and sells their work, and never commits to anything without the artisan's spoken **"haan"**.
*The maker's signature, carried all the way to the buyer.*

> **Note:** This repository is a **hackathon prototype** under active construction. External integrations that are not yet connected to live networks (such as the ONDC Beckn sandbox / mock BPP and local demo channels) are explicitly labelled as mocks.

## Design

[Figma file: HS-Dev](https://www.figma.com/design/ROjqKIMjEyHnf4N363GSx2/HS-Dev?node-id=2-6) holds the brand guidelines and the screens for the website, buyer, artisan and admin sides. [docs/SCREENS.md](docs/SCREENS.md) maps each screen to its frame.

## Quick start

```bash
cp .env.example .env
make up
make migrate
make seed
make verify
```

- API health check: `http://localhost:8000/healthz`
- Web app: `http://localhost:3000`
- Object storage (S3 API, versitygw): `http://localhost:9000`

## Repository layout

```text
├── Makefile                  # up, down, migrate, seed, dev, test, verify
├── compose.yaml              # db (pgvector), redis, storage (+ bucket init), api, web
├── .env.example              # Environment template (no secrets)
├── infra/                    # Multi-stage Dockerfiles for api and web
├── apps/
│   ├── api/                  # FastAPI backend, migrations, domain/agent skeletons, tests
│   └── web/                  # Next.js frontend (artisan PWA, buyer storefront, story, admin)
├── docs/                     # Product context, architecture, decisions, brand
└── research/                 # Market and technology research
```

## Documentation

- [Handover](docs/HANDOVER.md): what works, what is untested, what to fix next
- [Contributing](docs/CONTRIBUTING.md): invariants and how to verify a change
- [docs/](docs/): [Context](docs/CONTEXT.md), [Architecture](docs/ARCHITECTURE.md), [Decisions](docs/DECISIONS.md), [Brand](docs/BRAND.md), [Survey](docs/SURVEY.md)
