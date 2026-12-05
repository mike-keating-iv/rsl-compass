---
applyTo: "frontend/**"
---

Frontend rules (full list in AGENTS.md and frontend/AGENTS.md):

- Talk to the backend only through types generated from `backend/openapi.json`. Flag hand-written API types or raw `fetch` calls with untyped responses.
- The UI never computes pass/fail. It shows the status the backend returns.
- Status colours: pass green, can't prove amber, fail red, not tested grey, needs review outlined. Every status also needs a text label, not colour alone.
- Credit CAS Common Chemistry (CC BY-NC 4.0) wherever CAS data is shown.
