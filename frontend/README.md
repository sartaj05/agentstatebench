# AgentStateBench frontend

This React/Vite dashboard displays an AgentStateBench JSON report. It starts with a
demo preview and can load any generated report through the **Load report JSON** button.

```powershell
npm install
npm run dev
```

Generate a backend report first, then select `backend/reports/demo.json` in the UI:

```powershell
cd ..\backend
python -m agentstatebench demo
```
