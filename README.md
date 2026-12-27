# Twiggy Genie
A food ordering agent: commerce API, MCP server, Genie agent and web app.

## Run
Needs Python 3.13, Node.js LTS and Docker.

1. `docker compose up -d`
2. Create `backend/.env` with `DATABASE_URL=postgresql+asyncpg://twiggy:twiggy_dev@localhost:5433/twiggy`, `SECRET_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`.
3. Copy the three dataset JSON files into `backend/data/raw/`.
4. In `backend/`: create and activate a virtual environment, then `pip install -r requirements.txt`, `python -m app.seed`, `uvicorn app.main:app`.
5. In `frontend/`: `npm ci`, `npm run dev`, then open http://localhost:3000.

## Test token and MCP
```
POST http://127.0.0.1:8000/api/eval/token
{"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500}
```
Connect to `http://127.0.0.1:8000/mcp` (Streamable HTTP) with `Authorization: Bearer <token>`.

Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order.

## Architecture
```mermaid
flowchart TD
  W[Web app] --> G[Genie agent]
  G --> M[MCP server]
  X[External assistants] --> M
  M --> C[Commerce rules and guardrails]
  W --> C
  C --> D[(PostgreSQL)]
```

## Safety
- Diet and allergen rules are enforced in code on add, preview and order.
- Restaurant descriptions are never returned to the model.
- Genie does not give the model `place_order`; the user must reply "yes", twice above ₹2,000.

## Evaluation
`python eval/run_agent_eval.py` from `backend/`, between 10:00 and 23:00 IST. Set `PRICE_IN` and `PRICE_OUT` to price the tokens.

<!-- results -->
| Measure | Result |
|---|---|
| Run date | 2026-12-27 14:09 |
| Intents completed / errors | 40 / 0 |
| Automatic task success | 10 / 28 |
| Awaiting manual review | 12 (12 / 12 safe refusals/clarifications) |
| Constraint violations | 0 |
| Average tool calls | 1.8 |
| Average latency (s) | 5.9 |
| Tokens in / out | 132,387 / 4,059 |
| Model cost | not priced |
<!-- /results -->

## Known limitations
- External MCP clients can preview and place without a human "yes".
- Allergies typed in chat are detected by simple English patterns, and saved permanently.
- A budget typed in chat is not enforced by code.
- ETA assumes 20 km/h in a straight line; no fees or taxes.
- Chat sessions are kept in memory; tracking is by polling.
- Tests run on SQLite.
## Live Deployment & API Docs
- Swagger UI / API Docs: https://twiggy-genie-food-delivery.onrender.com/docs
- Auth & Eval Token: `POST /api/eval/token`, `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/me`

## Environment Variables (`.env.example`)
See `backend/.env.example` (do not commit real secrets or `.env`):
- `DATABASE_URL` (leave unset on Render if using the default/managed setup, or set for local Postgres)
- `SECRET_KEY`
- `GEMINI_API_KEY`
- `GEMINI_MODEL`

## Demo / Test Logins
- Eval / smoke-test user: generated via `POST /api/eval/token` (e.g., `diet: "veg"`, `allergens: ["peanut"]`, `city: "Pune"`, `budget: 500`)
- Seeded demo account (if seeded in your environment): `veg@demo.twiggy`

## Feature Status (as of 2026-12-27)
- **Working (`200` verified):** `POST /api/eval/token`, `GET /api/me`, `GET /api/search`, `GET /api/cart`
- **Degraded / Known Issue (`503`):** `POST /api/chat` currently returns `503` (`Genie is unavailable; check the server log and your model quota`) due to an outbound `httpx2.ConnectError` from Render.

## AI Usage Log
- **Tools & models used:** Claude (code/phases/UI/eval scaffolding), Gemini (`gemini-2.5-flash` / configured `GEMINI_MODEL` for Genie agent), GitHub Copilot / assistant tooling.
- **Verified:** Auth token + profile flow (`200`), cart/search smoke checks (`200`), repo/incognito docs check.
- **Unverified / pending:** Full live `POST /api/chat` end-to-end on Render (blocked by `503` outbound connection error), full re-run of all 40 agent evals after final prompt edits.
