# Testing modes

The default test suite is offline and does not require credentials or network access:

```powershell
cd backend
python -m pytest -m "not integration"
```

Optional live adapter tests are marked `integration` and are skipped unless their
required environment variables are present. Run them explicitly when an
OpenAI-compatible endpoint is available:

```powershell
cd backend
$env:AGENTSTATEBENCH_INTEGRATION_BASE_URL = "https://api.example.test/v1"
$env:AGENTSTATEBENCH_INTEGRATION_API_KEY = "replace-me"
$env:AGENTSTATEBENCH_INTEGRATION_MODEL = "model-name"
python -m pytest -m integration
```

The live test uses `AGENTSTATEBENCH_INTEGRATION_BASE_URL`,
`AGENTSTATEBENCH_INTEGRATION_API_KEY`, and the optional model variable. Never commit
credentials or put them in benchmark configuration files.
