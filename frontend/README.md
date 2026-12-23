# AgentStateBench frontend

This React/Vite dashboard displays an AgentStateBench JSON report. It starts with a
demo preview, can load any generated report through the **Load report JSON** button, and
can run the active backend benchmark through **Run benchmark**.

```powershell
npm install
npm run dev
```

Start the FastAPI backend in a second terminal before using **Run benchmark**:

```powershell
cd ..\backend
python -m pip install -e ".[api]"
agentstatebench-api
```

Vite proxies `/api` requests to `http://127.0.0.1:8000`. For a deployed frontend, set
`VITE_API_BASE_URL` to the backend origin before building.
