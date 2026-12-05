# Learning log

One entry per concept, the first time it appears in this repo. Agents add entries; edit them freely in your own words. That's the point.

Format: **Concept** (date, where it's used): what it is in two or three sentences, why this project uses it, official docs link.

## Project setup

**Git worktree** (2026-12-04, Antigravity's frontend folder): a second working folder linked to the same repository, with its own branch checked out. Lets two agents work at once without switching branches under each other. [Docs](https://git-scm.com/docs/git-worktree)

**CODEOWNERS** (2026-12-04, `.github/CODEOWNERS`): maps paths to the people GitHub asks to review changes to them. It only *blocks* merges when a ruleset requires code-owner review, and you can't approve your own PRs. [Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)

**OpenAPI contract** (2026-12-04, `backend/openapi.json`): a machine-readable description of every API endpoint and its request and response shapes. FastAPI generates it from the Python code; the frontend generates TypeScript types from it, so a backend change that breaks the frontend fails at compile time instead of in the browser. [Docs](https://fastapi.tiangolo.com/tutorial/first-steps/#openapi)

**Next.js type generation** (2026-12-05, CI): `LayoutProps` and `PageProps` are global types Next.js writes into `.next/types/` from your routes. A clean CI checkout has no `.next/`, so CI runs `next typegen` before `tsc`. [Docs](https://nextjs.org/docs/app/api-reference/cli/next)

## Database (be/schema)

**SQLAlchemy 2 typed models** (2026-12-05, `backend/rsl_compass/db/models.py`): each table is a Python class; `Mapped[int]` declares a NOT NULL column and `Mapped[int | None]` a nullable one, so mypy and the database agree on what can be empty. `mapped_column(...)` adds details like the SQL type or a foreign key. [Docs](https://docs.sqlalchemy.org/en/20/orm/declarative_tables.html)

**Alembic migrations** (2026-12-05, `backend/migrations/`): numbered scripts that change the schema step by step, each with an `upgrade()` and a `downgrade()`. `alembic revision --autogenerate` compares the models with the database and drafts the next script; you always read and fix the draft, because it can't see things like extensions or renamed columns. `alembic upgrade head` applies everything not yet applied. [Docs](https://alembic.sqlalchemy.org/en/latest/tutorial.html)

**CHECK constraints** (2026-12-05, `models.py`): a rule the database tests on every insert and update, e.g. `num_nonnulls(substance_id, group_id) = 1`. Unlike Python validation, no code path can skip it. Here they enforce AGENTS.md rules 2-4 and the fixed value lists. [Docs](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-CHECK-CONSTRAINTS)

**Constraint naming convention** (2026-12-05, `backend/rsl_compass/db/base.py`): gives every constraint a predictable name like `ck_rsl_limit_one_target`. Without it Postgres picks names, and a later migration that needs to drop or change a constraint can't reliably find it. [Docs](https://alembic.sqlalchemy.org/en/latest/naming.html)

**Test database per session** (2026-12-05, `backend/tests/db/conftest.py`): the tests create a randomly named database, migrate it, run each test inside a transaction that is rolled back, and drop the database at the end, so they never touch your development data. [Docs](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html#joining-a-session-into-an-external-transaction-such-as-for-test-suites)
