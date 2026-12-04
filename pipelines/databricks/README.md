# Databricks ingestion (optional)

Loads RSL versions into Delta tables (bronze: raw parsed rows → silver: normalised with `rsl_compass.engine`), then writes the cleaned limits to Postgres. The app never depends on this: `make seed` does the same thing locally. See docs/PLAN.md step 19b.
