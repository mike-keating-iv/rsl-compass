# Learning log

One entry per concept, the first time it appears in this repo. Agents add entries; edit them freely in your own words. That's the point.

Format: **Concept** (date, where it's used): what it is in two or three sentences, why this project uses it, official docs link.

## Project setup

**Git worktree** (2026-12-04, Antigravity's frontend folder): a second working folder linked to the same repository, with its own branch checked out. Lets two agents work at once without switching branches under each other. [Docs](https://git-scm.com/docs/git-worktree)

**CODEOWNERS** (2026-12-04, `.github/CODEOWNERS`): maps paths to the people GitHub asks to review changes to them. It only *blocks* merges when a ruleset requires code-owner review, and you can't approve your own PRs. [Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)

**OpenAPI contract** (2026-12-04, `backend/openapi.json`): a machine-readable description of every API endpoint and its request and response shapes. FastAPI generates it from the Python code; the frontend generates TypeScript types from it, so a backend change that breaks the frontend fails at compile time instead of in the browser. [Docs](https://fastapi.tiangolo.com/tutorial/first-steps/#openapi)

**Next.js type generation** (2026-12-05, CI): `LayoutProps` and `PageProps` are global types Next.js writes into `.next/types/` from your routes. A clean CI checkout has no `.next/`, so CI runs `next typegen` before `tsc`. [Docs](https://nextjs.org/docs/app/api-reference/cli/next)
