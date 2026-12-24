# Release 0.1.2 checklist

## Local verification

- [ ] Run `python -m pytest -m "not integration"` from `backend/`.
- [ ] Run `ruff check .` from `backend/`.
- [ ] Run `npm test` from `frontend/`.
- [ ] Run `npm run build` from `frontend/`.
- [ ] Start `agentstatebench-api` and verify `http://127.0.0.1:8000/docs`.
- [ ] Start the React dashboard and run a benchmark through the UI.
- [ ] Verify report validation, CSV download, history, and quality gates.

## Deployment verification

- [ ] Set `AGENTSTATEBENCH_CONFIG`, `AGENTSTATEBENCH_HISTORY_DIR`, and
  `AGENTSTATEBENCH_CORS_ORIGINS` for the backend environment.
- [ ] Set `VITE_API_BASE_URL` when the frontend is deployed without the Nginx API proxy.
- [ ] Run `docker compose up --build` in an environment with Docker installed.
- [ ] Confirm the production workflow artifacts from `.github/workflows/production.yml`.
- [ ] Review dependency audit output before publishing.
- [ ] Create a Git tag `v0.1.2` and publish the release after all checks pass.
