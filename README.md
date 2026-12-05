# RSL Compass

Compares restricted substance lists (AFIRM, bluesign, ZDHC) and checks whether finished products (polymer and fabric) pass them, using lab test results. It answers: *does this product pass, against which lists, and how sure are we?*

> Work in progress. See [docs/PLAN.md](docs/PLAN.md) for the build plan and [AGENTS.md](AGENTS.md) for the project rules.

## Local setup

Needs Docker, uv (`brew install uv`) and Node 22.

```bash
# database (Postgres + pgvector)
docker compose up -d db

# backend
cd backend && cp -n .env.example .env   # -n: never overwrite an existing .env
uv sync && uv run pytest
uv run uvicorn rsl_compass.api.main:app --reload

# frontend
cd frontend && npm install && npm run dev
```

Chemical identity data: CAS Common Chemistry (CC BY-NC 4.0), PubChem.
