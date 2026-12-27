# Aura+ | Intelligent IT ticket analysis
An engineering continuation of the HCLTech hackathon team project, based on the original Desktop implementation. This separate release does not change the team's existing repository. The project is a human-in-the-loop IT service desk, not an autonomous remediation agent.

## Features
- Gemini structured ticket classification and priority, with model fallback.
- Gemini 768-dimensional query embeddings and Supabase pgvector cosine Top-5 retrieval; candidates below 0.85 are not treated as grounded evidence.
- Evidence-backed or explicitly tentative guidance, citations and requested clarification. All recommendations need analyst review.
- Persistent ticket history, reanalysis on the original ticket ID, saved feedback, and explicit analyst-confirmed restoration.
- React/Vite frontend, FastAPI and server-side Supabase access. Single private workspace (not multi-tenant); no model keys in browser code.

## Run locally (Windows PowerShell)
Python 3.12 and Node 24 were used. From repository root:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    Copy-Item .env.example codepart\.env
    # Edit codepart/.env locally; never commit it.
    npm.cmd ci --prefix frontend
    npm.cmd run build --prefix frontend
    .\.venv\Scripts\python.exe -m uvicorn main:app --app-dir codepart --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log

Open http://127.0.0.1:8000. The frontend and API use the same origin. For an already provisioned workspace, optionally run Start_AuraPlus.ps1 -EnvFile <existing-local-env-path> without copying secrets. Use the dedicated existing Supabase workspace or provision a separate project with schema.sql after inspecting it and verifying the target. The prepared synthetic KB is in codepart/historical_knowledge_base.json (671 entries). To create new embeddings and upload to an approved new project, run python generate_embeddings.py and python upload_to_supabase.py in codepart with the dedicated local config. This consumes provider quota. Never upload to a shared database by accident. Source dataset: Alexander Meau's synthetic IT support tickets, https://huggingface.co/datasets/ameau01/synthetic-it-support-tickets (MIT source dataset). The prepared KB is processed data, not customer tickets.

## Security
The launcher binds to 127.0.0.1. For remote hosting use HTTPS, APP_ENV=production, a random AURA_ACCESS_TOKEN of at least 32 characters, an exact allowed hostname, and a dedicated Supabase project with RLS and revoked public Data API privileges. The UI requests the token and keeps it for the current browser session. A token holder is a trusted operator with access to the shared workspace. Do not use this simplified access model for untrusted multi-tenant users. Do not accept sensitive identifiers or credentials inside tickets.
Secret keys are privileged server-only credentials. Configure all secrets in an ignored .env or hosting secret settings; do not bundle them. Disable proxy-derived client address headers for the local server. No direct external actions or automated remediation.

## Verification

    python -m unittest discover -s tests -v
    npm.cmd run build --prefix frontend

The deterministic tests use fake provider and database adapters, not live model accuracy. Existing real-provider smoke: VPN classification succeeded (Network); five live historical matches returned; tentative resolution succeeded on fallback, no fabricated citations, analyst approval required. Current measured knowledge-base rows 671. The live smoke did not write customer data. See TEST_REPORT.md for the final verification and limits.

## Online deployment
Dockerfile and render.yaml define a single Render free web service. Use a dedicated Supabase project, configure secrets only in Render settings, and keep the generated workspace token private. The Render external hostname is added to the trusted-host list. Free hosting can cold-start and has usage limits. Persistent ticket data must be stored in Supabase, not the container filesystem. Source publication alone is not a live deployment. Live deployment: https://aura-plus-i4pk.onrender.com/ (free Render). Homepage and readiness verified; ticket access is protected by the generated workspace token.

