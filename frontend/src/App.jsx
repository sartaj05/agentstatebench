import { Component, useEffect, useMemo, useRef, useState } from "react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";
const API_KEY = import.meta.env.VITE_API_KEY || "";
const API_DOCS_URL = `${API_BASE_URL || "http://127.0.0.1:8000"}/docs`;
const WEBHOOK_EVENTS = ["run.completed", "run.failed", "run.cancelled"];

export function apiFetch(input, options = {}) {
  const headers = new Headers(options.headers || {});
  if (API_KEY) headers.set("X-API-Key", API_KEY);
  return fetch(input, { ...options, headers });
}

export function buildRunRequest({ suiteId = "", preset = "all", repeat = 1, dryRunMigration = false, failFast = false } = {}) {
  return {
    suite_id: suiteId || null,
    category: preset === "all" ? null : preset,
    repeat: Number(repeat),
    dry_run_migration: Boolean(dryRunMigration),
    fail_fast: Boolean(failFast),
  };
}

const demoReport = {
  project: "AgentStateBench local demo",
  run_id: "demo-preview",
  status: "passed",
  pass_rate: 1,
  summary: { total: 4, passed: 4, failed: 0 },
  categories: {
    memory: { total: 1, passed: 1, failed: 0 },
    behavior: { total: 1, passed: 1, failed: 0 },
    permissions: { total: 1, passed: 1, failed: 0 },
    tools: { total: 1, passed: 1, failed: 0 },
  },
  issues: { total: 0, by_severity: { info: 0, warning: 0, error: 0 } },
  metrics: {
    target_p95_latency_ms: 0.42,
    source_p95_latency_ms: 0.31,
    target_average_latency_ms: 0.28,
  },
  comparisons: [
    { scenario_id: "memory-recall", category: "memory", passed: true, differences: [], issues: [] },
    { scenario_id: "behavior-echo", category: "behavior", passed: true, differences: [], issues: [] },
    { scenario_id: "permission-invariant", category: "permissions", passed: true, differences: [], issues: [] },
    { scenario_id: "tool-compatibility", category: "tools", passed: true, differences: [], issues: [] },
  ],
};

export function formatNumber(value, suffix = "") {
  const number = Number(value ?? 0);
  return `${Number.isInteger(number) ? number : number.toFixed(2)}${suffix}`;
}

function slugify(value) {
  return String(value || "report").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "report";
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>\"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" }[character]));
}

function escapeMarkdown(value) {
  return String(value ?? "").replace(/\|/g, "\\|").replace(/\r?\n/g, " ");
}

function TrendBars({ entries, valueKey, tone, formatValue }) {
  const values = entries.map((entry) => Number(entry[valueKey] ?? 0));
  const maximum = Math.max(...values, 1);
  if (!entries.length) {
    return <div className="trend-empty">Run benchmarks to build this trend.</div>;
  }
  return <div className="trend-bars">
    {entries.map((entry, index) => <div className="trend-bar" key={`${entry.run_id}-${valueKey}`} title={formatValue(values[index])}>
      <div className="trend-bar-track"><span className={tone} style={{ height: `${Math.max((values[index] / maximum) * 100, 6)}%` }} /></div>
      <strong>{formatValue(values[index])}</strong>
      <small>{entry.run_id.slice(0, 8)}</small>
    </div>)}
  </div>;
}

function explainFailure(comparison) {
  if (comparison.source?.error || comparison.target?.error) {
    return {
      reason: "One of the adapters returned an execution error.",
      nextCheck: "Check adapter connectivity, credentials, and retry settings.",
    };
  }
  if (comparison.issues?.length) {
    return {
      reason: `The comparison reported ${comparison.issues.length} structured issue${comparison.issues.length === 1 ? "" : "s"}.`,
      nextCheck: "Review the issue code and align the target policy or state.",
    };
  }
  return {
    reason: "The source and target observations differ for this scenario.",
    nextCheck: "Compare output, memory, permissions, and tool-call expectations.",
  };
}

class AppErrorBoundary extends Component {
  state = { hasError: false, error: null };

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error("AgentStateBench UI crashed", error, errorInfo);
  }

  render() {
    if (!this.state.hasError) return this.props.children;
    return <main className="error-boundary"><div className="error-boundary-card"><p className="eyebrow">AgentStateBench UI</p><h1>Dashboard could not render</h1><p>{this.state.error?.message || "An unexpected interface error occurred."}</p><button className="button primary" onClick={() => window.location.reload()}>Reload dashboard</button></div></main>;
  }
}

function App() {
  const [rawReport, setReport] = useState(demoReport);
  const [selectedId, setSelectedId] = useState(demoReport.comparisons[0].scenario_id);
  const [fileName, setFileName] = useState("Demo preview");
  const [error, setError] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [runProgress, setRunProgress] = useState({ progress: 0, currentScenario: "" });
  const [activeJobId, setActiveJobId] = useState("");
  const [isLoadingReport, setIsLoadingReport] = useState(false);
  const [history, setHistory] = useState({ entries: [], trends: { runs: 0 } });
  const [jobs, setJobs] = useState([]);
  const [scenarioQuery, setScenarioQuery] = useState("");
  const [scenarioCategory, setScenarioCategory] = useState("all");
  const [scenarioStatus, setScenarioStatus] = useState("all");
  const [isDetailOpen, setIsDetailOpen] = useState(false);
  const [compareRunIds, setCompareRunIds] = useState({ left: "", right: "" });
  const [comparisonReports, setComparisonReports] = useState({ left: null, right: null });
  const [qualityConfig, setQualityConfig] = useState({ minPassRate: "100", maxFailures: "0", failOnWarning: false });
  const [categoryThresholds, setCategoryThresholds] = useState({});
  const [qualityGate, setQualityGate] = useState(null);
  const [adapterHealth, setAdapterHealth] = useState(null);
  const [apiStatus, setApiStatus] = useState(null);
  const [isBootstrapping, setIsBootstrapping] = useState(true);
  const [scenarioConfig, setScenarioConfig] = useState([]);
  const [scenarioCatalog, setScenarioCatalog] = useState([]);
  const [editingScenario, setEditingScenario] = useState("");
  const [scenarioDraft, setScenarioDraft] = useState({ description: "", tags: "", enabled: true });
  const [workspace, setWorkspace] = useState({ name: "AgentStateBench local" });
  const [workspaceDraft, setWorkspaceDraft] = useState("");
  const [projects, setProjects] = useState([]);
  const [projectDraft, setProjectDraft] = useState({ name: "", description: "", config_path: "" });
  const [editingProjectId, setEditingProjectId] = useState("");
  const [profiles, setProfiles] = useState([]);
  const [selectedProfileId, setSelectedProfileId] = useState("");
  const [suites, setSuites] = useState([]);
  const [runSuite, setRunSuite] = useState("");
  const [editingSuiteId, setEditingSuiteId] = useState("");
  const [suiteDraft, setSuiteDraft] = useState({ name: "", description: "", scenario_ids: [] });
  const [schedules, setSchedules] = useState([]);
  const [selectedScheduleId, setSelectedScheduleId] = useState("");
  const [editingScheduleId, setEditingScheduleId] = useState("");
  const [scheduleDraft, setScheduleDraft] = useState({ name: "", interval_minutes: "60", enabled: true });
  const [webhooks, setWebhooks] = useState([]);
  const [webhookDeliveryEnabled, setWebhookDeliveryEnabled] = useState(false);
  const [editingWebhookId, setEditingWebhookId] = useState("");
  const [webhookDraft, setWebhookDraft] = useState({ name: "", url: "", events: ["run.completed"], enabled: true, secret: "" });
  const [configDraft, setConfigDraft] = useState("");
  const [configValidation, setConfigValidation] = useState(null);
  const [configSaving, setConfigSaving] = useState(false);
  const [theme, setTheme] = useState(() => localStorage.getItem("agentstatebench-theme") || "dark");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [activeSection, setActiveSection] = useState(() => window.location.hash.slice(1) || "overview");
  const [runPreset, setRunPreset] = useState("all");
  const [runOptionsOpen, setRunOptionsOpen] = useState(false);
  const [runOptions, setRunOptions] = useState({ repeat: "1", dryRunMigration: false, failFast: false });
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [validationResult, setValidationResult] = useState(null);
  const [copiedRunId, setCopiedRunId] = useState(false);
  const [notice, setNotice] = useState("");
  const fileInput = useRef(null);
  const scenarioSearchInput = useRef(null);
  const noticeTimer = useRef(null);
  const selected = rawReport.comparisons?.find((item) => item.scenario_id === selectedId);
  const issueCount = rawReport.issues?.total ?? 0;
  const status = rawReport.status === "passed" ? "passed" : "failed";
  const scenarioCategories = useMemo(
    () => [...new Set((rawReport.comparisons || []).map((item) => item.category))].sort(),
    [rawReport.comparisons],
  );
  const scenarioTagOptions = useMemo(
    () => [...new Set([
      "smoke", "regression", "security", "performance", "memory", "behavior", "tools", "permissions",
      ...scenarioConfig.flatMap((scenario) => scenario.tags || []),
    ])].sort(),
    [scenarioConfig],
  );
  const filteredComparisons = useMemo(() => {
    const query = scenarioQuery.trim().toLowerCase();
    return (rawReport.comparisons || []).filter((comparison) => {
      const matchesQuery = !query
        || comparison.scenario_id.toLowerCase().includes(query)
        || comparison.category.toLowerCase().includes(query);
      const matchesCategory = scenarioCategory === "all" || comparison.category === scenarioCategory;
      const matchesStatus = scenarioStatus === "all"
        || (scenarioStatus === "passed" ? comparison.passed : !comparison.passed);
      return matchesQuery && matchesCategory && matchesStatus;
    });
  }, [rawReport.comparisons, scenarioCategory, scenarioQuery, scenarioStatus]);
  const report = useMemo(
    () => ({ ...rawReport, comparisons: filteredComparisons }),
    [filteredComparisons, rawReport],
  );
  const failedComparisons = useMemo(
    () => (rawReport.comparisons || []).filter((comparison) => !comparison.passed),
    [rawReport.comparisons],
  );
  const securityComparisons = useMemo(
    () => (rawReport.comparisons || []).filter((comparison) => ["permissions", "tools"].includes(comparison.category)),
    [rawReport.comparisons],
  );
  const securityPassed = securityComparisons.filter((comparison) => comparison.passed).length;
  const securityIssues = securityComparisons.reduce((total, comparison) => total + (comparison.issues?.length || 0), 0);
  const comparisonRows = useMemo(() => {
    const leftById = new Map((comparisonReports.left?.comparisons || []).map((item) => [item.scenario_id, item]));
    const rightById = new Map((comparisonReports.right?.comparisons || []).map((item) => [item.scenario_id, item]));
    return [...new Set([...leftById.keys(), ...rightById.keys()])].map((scenarioId) => ({
      scenarioId,
      left: leftById.get(scenarioId),
      right: rightById.get(scenarioId),
    }));
  }, [comparisonReports]);

  function showNotice(message) {
    setNotice(message);
    if (noticeTimer.current) window.clearTimeout(noticeTimer.current);
    noticeTimer.current = window.setTimeout(() => setNotice(""), 2800);
  }

  async function loadHistory(silent = false) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/history`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(payload.detail || `History request failed (${response.status})`);
      }
      setHistory(payload);
      setCompareRunIds((current) => current.left && current.right
        ? current
        : { left: payload.entries?.[1]?.run_id || "", right: payload.entries?.[0]?.run_id || "" });
    } catch (historyError) {
      if (!silent) setError(`Could not load history: ${historyError.message}`);
    }
  }

  async function loadJobs(silent = false) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/runs/jobs?limit=20`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Jobs request failed");
      setJobs(payload.jobs || []);
    } catch (jobsError) {
      if (!silent) setError(`Could not load jobs: ${jobsError.message}`);
    }
  }

  async function loadAdapterHealth(silent = false) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/adapters/health`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `Adapter health request failed (${response.status})`);
      setAdapterHealth(payload);
    } catch (healthError) {
      if (!silent) setError(`Could not load adapter health: ${healthError.message}`);
    }
  }

  async function loadApiStatus() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/health`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "API health request failed");
      setApiStatus(payload);
    } catch {
      setApiStatus({ status: "offline" });
    }
  }

  async function loadWorkspace() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/workspace`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Workspace request failed");
      setWorkspace(payload);
      setWorkspaceDraft(payload.name || "");
    } catch {
      setWorkspaceDraft((current) => current || workspace.name);
    }
  }

  async function loadProjects() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/projects`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Projects request failed");
      setProjects(payload.projects || []);
    } catch {
      setProjects([]);
    }
  }

  function startProjectCreate() {
    setEditingProjectId("");
    setProjectDraft({ name: "", description: "", config_path: "" });
  }

  function startProjectEdit(project) {
    setEditingProjectId(project.id);
    setProjectDraft({ name: project.name || "", description: project.description || "", config_path: project.config_path || "" });
  }

  async function saveProject(event) {
    event.preventDefault();
    if (!projectDraft.name.trim()) return;
    const editing = Boolean(editingProjectId);
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/projects${editing ? `/${editingProjectId}` : ""}`, { method: editing ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: projectDraft.name.trim(), description: projectDraft.description.trim(), config_path: projectDraft.config_path.trim() || null }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || payload.message || "Project save failed");
      setProjects((current) => editing ? current.map((project) => project.id === payload.id ? payload : project) : [...current, payload]);
      setEditingProjectId("");
      setProjectDraft({ name: "", description: "", config_path: "" });
      await loadWorkspace();
      showNotice(editing ? "Project updated" : "Project created and selected");
    } catch (projectError) {
      setError(`Could not save project: ${projectError.message}`);
    }
  }

  async function deleteProject(projectId) {
    if (projectId === "default" || !window.confirm("Delete this project?")) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/projects/${projectId}`, { method: "DELETE" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || payload.message || "Project delete failed");
      setProjects((current) => current.filter((project) => project.id !== projectId));
      if (editingProjectId === projectId) startProjectCreate();
      await loadWorkspace();
      showNotice("Project deleted");
    } catch (projectError) {
      setError(`Could not delete project: ${projectError.message}`);
    }
  }

  async function loadProfiles() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/profiles`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Profiles request failed");
      setProfiles(payload.profiles || []);
    } catch {
      setProfiles([]);
    }
  }

  async function loadSuites() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/suites`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Suites request failed");
      setSuites(payload.suites || []);
    } catch {
      setSuites([]);
    }
  }

  async function loadSchedules() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/schedules`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Schedules request failed");
      setSchedules(payload.schedules || []);
      setSelectedScheduleId((current) => current || payload.schedules?.[0]?.id || "");
    } catch {
      setSchedules([]);
    }
  }

  async function loadWebhooks() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/webhooks`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Webhooks request failed");
      setWebhooks(payload.webhooks || []);
      setWebhookDeliveryEnabled(Boolean(payload.delivery_enabled));
    } catch {
      setWebhooks([]);
      setWebhookDeliveryEnabled(false);
    }
  }

  function startWebhookCreate() {
    setEditingWebhookId("");
    setWebhookDraft({ name: "", url: "", events: ["run.completed"], enabled: true, secret: "" });
  }

  function startWebhookEdit(webhook) {
    setEditingWebhookId(webhook.id);
    setWebhookDraft({
      name: webhook.name || "",
      url: webhook.url || "",
      events: [...(webhook.events || [])],
      enabled: webhook.enabled !== false,
      secret: "",
    });
  }

  function toggleWebhookEvent(eventName) {
    setWebhookDraft((current) => ({
      ...current,
      events: current.events.includes(eventName)
        ? current.events.filter((item) => item !== eventName)
        : [...current.events, eventName],
    }));
  }

  async function saveWebhook(event) {
    event.preventDefault();
    if (!webhookDraft.name.trim() || !webhookDraft.url.trim() || !webhookDraft.events.length) return;
    const editing = Boolean(editingWebhookId);
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/webhooks${editing ? `/${editingWebhookId}` : ""}`, {
        method: editing ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: webhookDraft.name.trim(),
          url: webhookDraft.url.trim(),
          events: webhookDraft.events,
          enabled: webhookDraft.enabled,
          secret: webhookDraft.secret.trim() || null,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || payload.message || "Webhook save failed");
      setWebhooks((current) => editing
        ? current.map((webhook) => webhook.id === payload.id ? payload : webhook)
        : [...current, payload]);
      startWebhookCreate();
      showNotice(editing ? "Webhook subscription updated" : "Webhook subscription added");
    } catch (webhookError) {
      setError(`Could not save webhook: ${webhookError.message}`);
    }
  }

  async function deleteWebhook(webhookId) {
    if (!window.confirm("Delete this webhook subscription?")) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/webhooks/${webhookId}`, { method: "DELETE" });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || payload.message || "Webhook delete failed");
      }
      setWebhooks((current) => current.filter((webhook) => webhook.id !== webhookId));
      if (editingWebhookId === webhookId) startWebhookCreate();
      showNotice("Webhook subscription deleted");
    } catch (webhookError) {
      setError(`Could not delete webhook: ${webhookError.message}`);
    }
  }

  async function loadConfigDraft() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/config/raw`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Config request failed");
      setConfigDraft(JSON.stringify(payload.config, null, 2));
    } catch {
      setConfigDraft("");
    }
  }

  async function validateConfigDraft() {
    try {
      const config = JSON.parse(configDraft);
      const response = await apiFetch(`${API_BASE_URL}/api/config/validate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ config }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Config validation request failed");
      setConfigValidation(payload);
      showNotice(payload.valid ? "Configuration is valid" : "Configuration has errors");
    } catch (configError) {
      setConfigValidation({ valid: false, errors: [configError.message] });
    }
  }

  async function saveConfigDraft() {
    let config;
    try {
      config = JSON.parse(configDraft);
    } catch (configError) {
      setConfigValidation({ valid: false, errors: [configError.message] });
      return;
    }
    setConfigSaving(true);
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/config`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ config }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || payload.message || "Config save request failed");
      setConfigDraft(JSON.stringify(payload.config, null, 2));
      setConfigValidation(payload);
      await Promise.all([loadWorkspace(), loadScenarioConfig(), loadAdapterHealth(true)]);
      showNotice("Configuration saved and applied");
    } catch (configError) {
      setConfigValidation({ valid: false, errors: [configError.message] });
    } finally {
      setConfigSaving(false);
    }
  }

  function applyProfile(profile) {
    setSelectedProfileId(profile.id);
    setRunSuite(profile.options?.suite_id || "");
    setRunPreset(profile.options?.category || "all");
    setRunOptions({
      repeat: String(profile.options?.repeat || 1),
      dryRunMigration: Boolean(profile.options?.dry_run_migration),
      failFast: Boolean(profile.options?.fail_fast),
    });
    showNotice(`Profile loaded: ${profile.name}`);
  }

  async function saveProfile() {
    const name = window.prompt("Profile name");
    if (!name?.trim()) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/profiles`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: name.trim(), options: { suite_id: runSuite || null, category: runPreset === "all" ? null : runPreset, repeat: Number(runOptions.repeat), dry_run_migration: runOptions.dryRunMigration, fail_fast: runOptions.failFast } }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Profile save failed");
      setProfiles((current) => [...current, payload]);
      setSelectedProfileId(payload.id);
      showNotice("Profile saved");
    } catch (profileError) {
      setError(`Could not save profile: ${profileError.message}`);
    }
  }

  function profileOptions() {
    return { suite_id: runSuite || null, category: runPreset === "all" ? null : runPreset, repeat: Number(runOptions.repeat), dry_run_migration: runOptions.dryRunMigration, fail_fast: runOptions.failFast };
  }

  async function updateProfile(profile) {
    const name = window.prompt("Profile name", profile.name);
    if (!name?.trim()) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/profiles/${profile.id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: name.trim(), options: profileOptions() }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Profile update failed");
      setProfiles((current) => current.map((item) => item.id === payload.id ? payload : item));
      setSelectedProfileId(payload.id);
      showNotice("Profile updated");
    } catch (profileError) {
      setError(`Could not update profile: ${profileError.message}`);
    }
  }

  async function deleteProfile(profileId) {
    if (!window.confirm("Delete this profile?")) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/profiles/${profileId}`, { method: "DELETE" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Profile delete failed");
      setProfiles((current) => current.filter((profile) => profile.id !== profileId));
      setSelectedProfileId((current) => current === profileId ? "" : current);
      showNotice("Profile deleted");
    } catch (profileError) {
      setError(`Could not delete profile: ${profileError.message}`);
    }
  }

  async function createSuite() {
    const name = window.prompt("Suite name");
    if (!name?.trim()) return;
    const scenarioIds = (rawReport.comparisons || []).map((comparison) => comparison.scenario_id);
    if (!scenarioIds.length) {
      setError("Load a report with scenarios before creating a suite.");
      return;
    }
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/suites`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: name.trim(), description: "Created from the current dashboard scenarios", scenario_ids: scenarioIds }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Suite creation failed");
      setSuites((current) => [...current, payload]);
      setRunSuite(payload.id);
      showNotice("Scenario suite created");
    } catch (suiteError) {
      setError(`Could not create suite: ${suiteError.message}`);
    }
  }

  async function deleteSuite(suiteId) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/suites/${suiteId}`, { method: "DELETE" });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || "Suite deletion failed");
      }
      setSuites((current) => current.filter((suite) => suite.id !== suiteId));
      setRunSuite((current) => current === suiteId ? "" : current);
      showNotice("Scenario suite deleted");
    } catch (suiteError) {
      setError(`Could not delete suite: ${suiteError.message}`);
    }
  }

  function startSuiteEdit(suite) {
    setEditingSuiteId(suite.id);
    setSuiteDraft({ name: suite.name, description: suite.description || "", scenario_ids: [...suite.scenario_ids] });
  }

  function toggleSuiteScenario(scenarioId) {
    setSuiteDraft((current) => ({
      ...current,
      scenario_ids: current.scenario_ids.includes(scenarioId)
        ? current.scenario_ids.filter((item) => item !== scenarioId)
        : [...current.scenario_ids, scenarioId],
    }));
  }

  async function saveSuiteEdit(event) {
    event.preventDefault();
    if (!editingSuiteId || !suiteDraft.name.trim() || !suiteDraft.scenario_ids.length) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/suites/${editingSuiteId}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: suiteDraft.name.trim(), description: suiteDraft.description.trim(), scenario_ids: suiteDraft.scenario_ids }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Suite update failed");
      setSuites((current) => current.map((suite) => suite.id === payload.id ? payload : suite));
      setEditingSuiteId("");
      showNotice("Scenario suite updated");
    } catch (suiteError) {
      setError(`Could not update suite: ${suiteError.message}`);
    }
  }

  async function createSchedule() {
    const name = window.prompt("Schedule name");
    if (!name?.trim()) return;
    const intervalMinutes = Number(window.prompt("Interval in minutes", "60"));
    if (!Number.isFinite(intervalMinutes) || intervalMinutes < 1) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/schedules`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: name.trim(), interval_seconds: Math.round(intervalMinutes * 60), request: { suite_id: runSuite || null, category: runPreset === "all" ? null : runPreset, repeat: Number(runOptions.repeat), dry_run_migration: runOptions.dryRunMigration, fail_fast: runOptions.failFast } }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Schedule creation failed");
      setSchedules((current) => [...current, payload]);
      setSelectedScheduleId(payload.id);
      showNotice("Hourly schedule created");
    } catch (scheduleError) {
      setError(`Could not create schedule: ${scheduleError.message}`);
    }
  }

  function startScheduleEdit(schedule) {
    setEditingScheduleId(schedule.id);
    setScheduleDraft({ name: schedule.name, interval_minutes: String(Math.max(1, Math.round(schedule.interval_seconds / 60))), enabled: schedule.enabled });
  }

  async function saveScheduleEdit(event) {
    event.preventDefault();
    const schedule = schedules.find((item) => item.id === editingScheduleId);
    const intervalMinutes = Number(scheduleDraft.interval_minutes);
    if (!schedule || !scheduleDraft.name.trim() || !Number.isFinite(intervalMinutes) || intervalMinutes < 1) return;
    try {
      const intervalSeconds = Math.round(intervalMinutes * 60);
      const response = await apiFetch(`${API_BASE_URL}/api/schedules/${schedule.id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: scheduleDraft.name.trim(), interval_seconds: intervalSeconds, enabled: scheduleDraft.enabled, next_run_at: Date.now() / 1000 + intervalSeconds, request: schedule.request }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Schedule update failed");
      setSchedules((current) => current.map((item) => item.id === payload.id ? payload : item));
      setEditingScheduleId("");
      showNotice("Schedule updated");
    } catch (scheduleError) {
      setError(`Could not update schedule: ${scheduleError.message}`);
    }
  }

  async function toggleSchedule(schedule) {
    const intervalSeconds = schedule.interval_seconds;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/schedules/${schedule.id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: schedule.name, interval_seconds: intervalSeconds, enabled: !schedule.enabled, next_run_at: Date.now() / 1000 + intervalSeconds, request: schedule.request }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Schedule state update failed");
      setSchedules((current) => current.map((item) => item.id === payload.id ? payload : item));
      showNotice(payload.enabled ? "Schedule resumed" : "Schedule paused");
    } catch (scheduleError) {
      setError(`Could not update schedule state: ${scheduleError.message}`);
    }
  }

  async function triggerSchedule(scheduleId) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/schedules/${scheduleId}/trigger`, { method: "POST" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Schedule trigger failed");
      await loadSchedules();
      showNotice(`Scheduled job queued: ${payload.job_id}`);
    } catch (scheduleError) {
      setError(`Could not trigger schedule: ${scheduleError.message}`);
    }
  }

  async function deleteSchedule(scheduleId) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/schedules/${scheduleId}`, { method: "DELETE" });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || "Schedule deletion failed");
      }
      setSchedules((current) => current.filter((schedule) => schedule.id !== scheduleId));
      setSelectedScheduleId((current) => current === scheduleId ? "" : current);
      showNotice("Schedule deleted");
    } catch (scheduleError) {
      setError(`Could not delete schedule: ${scheduleError.message}`);
    }
  }

  async function saveWorkspace() {
    const name = workspaceDraft.trim();
    if (!name) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/workspace`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Workspace update failed");
      setWorkspace((current) => ({ ...current, name: payload.name }));
      showNotice("Workspace saved");
    } catch (workspaceError) {
      setError(`Could not save workspace: ${workspaceError.message}`);
    }
  }

  async function selectProject(event) {
    const projectId = event.target.value;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/workspace`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: workspaceDraft || workspace.name, project_id: projectId }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Project selection failed");
      setWorkspace((current) => ({ ...current, ...payload, project_id: projectId }));
      showNotice("Project selected");
    } catch (projectError) {
      setError(`Could not select project: ${projectError.message}`);
    }
  }

  async function loadScenarioConfig() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/scenario-config`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Scenario configuration request failed");
      setScenarioConfig(payload.scenarios || []);
      setEditingScenario((current) => current || payload.scenarios?.[0]?.id || "");
    } catch {
      setScenarioConfig([]);
    }
  }

  async function loadScenarioCatalog(silent = false) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/scenarios`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Scenario catalog request failed");
      setScenarioCatalog(payload.scenarios || []);
    } catch (catalogError) {
      if (!silent) setError(`Could not load scenario catalog: ${catalogError.message}`);
    }
  }

  async function saveScenarioConfig() {
    if (!editingScenario) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/scenario-config/${editingScenario}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ description: scenarioDraft.description, tags: scenarioDraft.tags.split(",").map((tag) => tag.trim()).filter(Boolean), enabled: scenarioDraft.enabled }) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Scenario configuration update failed");
      setScenarioConfig((current) => current.map((scenario) => scenario.id === payload.id ? payload : scenario));
      setError("");
      showNotice("Scenario configuration saved");
    } catch (configError) {
      setError(`Could not save scenario configuration: ${configError.message}`);
    }
  }

  function addScenarioTag(tag) {
    const currentTags = scenarioDraft.tags.split(",").map((item) => item.trim()).filter(Boolean);
    if (!currentTags.includes(tag)) {
      setScenarioDraft((current) => ({ ...current, tags: [...currentTags, tag].join(", ") }));
    }
  }

  function removeScenarioTag(tag) {
    setScenarioDraft((current) => ({
      ...current,
      tags: current.tags.split(",").map((item) => item.trim()).filter((item) => item && item !== tag).join(", "),
    }));
  }

  async function compareRuns() {
    if (!compareRunIds.left || !compareRunIds.right || compareRunIds.left === compareRunIds.right) {
      setError("Select two different benchmark runs to compare.");
      return;
    }
    setError("");
    try {
      const [leftResponse, rightResponse] = await Promise.all([
        apiFetch(`${API_BASE_URL}/api/runs/${compareRunIds.left}`),
        apiFetch(`${API_BASE_URL}/api/runs/${compareRunIds.right}`),
      ]);
      const [left, right] = await Promise.all([
        leftResponse.json().catch(() => ({})),
        rightResponse.json().catch(() => ({})),
      ]);
      if (!leftResponse.ok || !rightResponse.ok) {
        throw new Error(left.detail || right.detail || "Could not load both reports.");
      }
      setComparisonReports({ left, right });
      showNotice("Comparison ready");
    } catch (compareError) {
      setError(`Could not compare runs: ${compareError.message}`);
    }
  }

  function downloadComparison() {
    if (!comparisonReports.left || !comparisonReports.right) {
      setError("Compare two runs before exporting the comparison.");
      return;
    }
    const payload = {
      baseline_run_id: comparisonReports.left.run_id,
      current_run_id: comparisonReports.right.run_id,
      baseline: comparisonReports.left,
      current: comparisonReports.right,
      changed_scenarios: comparisonRows.filter((row) => row.left?.passed !== row.right?.passed).map((row) => ({
        scenario_id: row.scenarioId,
        baseline: row.left?.passed ?? null,
        current: row.right?.passed ?? null,
      })),
    };
    const leftId = slugify(comparisonReports.left.run_id).slice(0, 12);
    const rightId = slugify(comparisonReports.right.run_id).slice(0, 12);
    downloadBlob(JSON.stringify(payload, null, 2), `agentstatebench-compare-${leftId}-${rightId}.json`, "application/json");
    showNotice("Comparison exported");
  }

  async function evaluateQualityGate() {
    setError("");
    try {
      const availableRun = history.entries.some((entry) => entry.run_id === rawReport.run_id);
      const payload = {
        run_id: availableRun ? rawReport.run_id : null,
        min_pass_rate: qualityConfig.minPassRate === "" ? null : Number(qualityConfig.minPassRate) / 100,
        max_failures: qualityConfig.maxFailures === "" ? null : Number(qualityConfig.maxFailures),
        fail_on_warning: qualityConfig.failOnWarning,
        category_thresholds: Object.fromEntries(Object.entries(categoryThresholds).filter(([, value]) => value !== "").map(([category, value]) => [category, Number(value) / 100])),
      };
      const response = await apiFetch(`${API_BASE_URL}/api/quality-gate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail || `Quality gate request failed (${response.status})`);
      setQualityGate(result);
      showNotice("Quality gate evaluated");
    } catch (gateError) {
      setError(`Could not evaluate quality gate: ${gateError.message}`);
    }
  }

  useEffect(() => {
    Promise.all([
      loadHistory(true),
      loadJobs(true),
      loadAdapterHealth(true),
      loadApiStatus(),
      loadWorkspace(),
      loadProjects(),
      loadProfiles(),
      loadSuites(),
      loadSchedules(),
      loadWebhooks(),
      loadConfigDraft(),
      loadScenarioConfig(),
      loadScenarioCatalog(true),
    ]).finally(() => setIsBootstrapping(false));
  }, []);

  useEffect(() => {
    localStorage.setItem("agentstatebench-theme", theme);
  }, [theme]);

  useEffect(() => () => {
    if (noticeTimer.current) window.clearTimeout(noticeTimer.current);
  }, []);

  useEffect(() => {
    function syncHash() {
      setActiveSection(window.location.hash.slice(1) || "overview");
    }
    window.addEventListener("hashchange", syncHash);
    return () => window.removeEventListener("hashchange", syncHash);
  }, []);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = setInterval(() => {
      loadHistory(true);
      loadAdapterHealth(true);
    }, 5000);
    return () => clearInterval(timer);
  }, [autoRefresh]);

  useEffect(() => {
    function handleShortcut(event) {
      const target = event.target;
      const typing = target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement;
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !isRunning) {
        event.preventDefault();
        runBenchmark();
      } else if (event.key === "Escape") {
        setIsDetailOpen(false);
        setRunOptionsOpen(false);
        setMobileNavOpen(false);
      } else if (event.key === "/" && !typing) {
        event.preventDefault();
        scenarioSearchInput.current?.focus();
      }
    }
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [isRunning]);

  useEffect(() => {
    setCategoryThresholds((current) => Object.fromEntries(
      Object.keys(rawReport.categories || {}).map((category) => [category, current[category] ?? "100"]),
    ));
    setQualityGate(null);
  }, [rawReport.categories]);

  useEffect(() => {
    const selectedConfig = scenarioConfig.find((scenario) => scenario.id === editingScenario);
    if (selectedConfig) {
      setScenarioDraft({ description: selectedConfig.description || "", tags: (selectedConfig.tags || []).join(", "), enabled: selectedConfig.enabled !== false });
    }
  }, [editingScenario, scenarioConfig]);

  const cards = useMemo(
    () => [
      { label: "Pass rate", value: formatNumber((report.pass_rate ?? 0) * 100, "%"), tone: "success" },
      { label: "Scenarios", value: report.summary?.total ?? 0 },
      { label: "Passed", value: report.summary?.passed ?? 0, tone: "success" },
      { label: "Failed", value: report.summary?.failed ?? 0, tone: "danger" },
      { label: "Issues", value: issueCount, tone: issueCount ? "danger" : "success" },
      { label: "Target p95", value: formatNumber(report.metrics?.target_p95_latency_ms, "ms") },
    ],
    [issueCount, report],
  );

  function applyReport(parsed, sourceName) {
    if (!parsed.summary || !Array.isArray(parsed.comparisons)) {
      throw new Error("This is not an AgentStateBench report.");
    }
    setReport(parsed);
    setSelectedId(parsed.comparisons[0]?.scenario_id ?? "");
    setFileName(sourceName);
  }

  function loadReport(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const parsed = JSON.parse(reader.result);
        applyReport(parsed, file.name);
        setError("");
        showNotice("Report loaded");
      } catch (parseError) {
        setError(parseError.message);
      }
    };
    reader.readAsText(file);
  }

  async function loadLatestReport() {
    setIsLoadingReport(true);
    setError("");
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/runs/latest`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(payload.detail || `Report request failed (${response.status})`);
      }
      applyReport(payload, "Latest API report");
      await loadHistory(true);
    } catch (loadError) {
      setError(`Could not load latest report: ${loadError.message}`);
    } finally {
      setIsLoadingReport(false);
    }
  }

  async function loadRunById(runId) {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/runs/${runId}`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `Run request failed (${response.status})`);
      applyReport(payload, `Run ${runId.slice(0, 8)}`);
      setError("");
      showNotice("Report loaded");
    } catch (loadError) {
      setError(`Could not load run: ${loadError.message}`);
    }
  }

  async function removeRunFromSession(runId) {
    if (!window.confirm("Remove this report from the active API session? Its archived file will remain.")) return;
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/runs/${runId}`, { method: "DELETE" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || "Report removal failed");
      await loadHistory(true);
      showNotice("Report removed from API session");
    } catch (removeError) {
      setError(`Could not remove report: ${removeError.message}`);
    }
  }

  function reportFileStem() {
    return `agentstatebench-${slugify(rawReport.project)}-${slugify(rawReport.run_id || "latest")}`;
  }

  function downloadBlob(content, fileName, contentType) {
    const blob = new Blob([content], { type: contentType });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = fileName;
    link.click();
    URL.revokeObjectURL(url);
  }

  function downloadReport() {
    const blob = new Blob([JSON.stringify(rawReport, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${reportFileStem()}.json`;
    link.click();
    URL.revokeObjectURL(url);
    showNotice("JSON report downloaded");
  }

  function downloadHtml() {
    const rows = (rawReport.comparisons || []).map((comparison) => `<tr><td>${escapeHtml(comparison.scenario_id)}</td><td>${escapeHtml(comparison.category)}</td><td class="${comparison.passed ? "pass" : "fail"}">${comparison.passed ? "Passed" : "Failed"}</td><td>${comparison.issues?.length || 0}</td></tr>`).join("");
    const html = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escapeHtml(rawReport.project)} · ${escapeHtml(rawReport.run_id)}</title><style>body{background:#081322;color:#d3e3f6;font:14px Arial,sans-serif;margin:0;padding:32px}main{margin:auto;max-width:960px}h1{margin:0 0 8px}p{color:#8ba4c2}.cards{display:flex;flex-wrap:wrap;gap:12px;margin:24px 0}.card{background:#0d1f35;border:1px solid #24415f;border-radius:10px;min-width:140px;padding:16px}.card strong{display:block;font-size:24px;margin-top:8px}.pass{color:#63e6be}.fail{color:#ff899d}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #1c3048;padding:12px;text-align:left}th{color:#7892b0;font-size:11px;text-transform:uppercase}</style></head><body><main><p>AgentStateBench report</p><h1>${escapeHtml(rawReport.project)}</h1><p>Run ID: ${escapeHtml(rawReport.run_id || "latest")} · Status: <span class="${status}">${escapeHtml(rawReport.status || "unknown")}</span></p><div class="cards"><div class="card">Pass rate<strong class="${status === "passed" ? "pass" : "fail"}">${formatNumber((rawReport.pass_rate ?? 0) * 100, "%")}</strong></div><div class="card">Scenarios<strong>${rawReport.summary?.total ?? 0}</strong></div><div class="card">Passed<strong class="pass">${rawReport.summary?.passed ?? 0}</strong></div><div class="card">Failed<strong class="fail">${rawReport.summary?.failed ?? 0}</strong></div><div class="card">Target p95<strong>${formatNumber(rawReport.metrics?.target_p95_latency_ms, "ms")}</strong></div></div><h2>Scenario results</h2><table><thead><tr><th>Scenario</th><th>Category</th><th>Status</th><th>Issues</th></tr></thead><tbody>${rows}</tbody></table></main></body></html>`;
    downloadBlob(html, `${reportFileStem()}.html`, "text/html;charset=utf-8");
    showNotice("HTML report downloaded");
  }

  function downloadMarkdown() {
    const rows = (rawReport.comparisons || []).map((comparison) => `| ${escapeMarkdown(comparison.scenario_id)} | ${escapeMarkdown(comparison.category)} | ${comparison.passed ? "Passed" : "Failed"} | ${comparison.issues?.length || 0} |`).join("\n");
    const markdown = `# ${escapeMarkdown(rawReport.project)}\n\n- Run ID: \`${escapeMarkdown(rawReport.run_id || "latest")}\`\n- Status: **${escapeMarkdown(rawReport.status || "unknown")}**\n- Pass rate: **${formatNumber((rawReport.pass_rate ?? 0) * 100, "%")}**\n- Target p95: **${formatNumber(rawReport.metrics?.target_p95_latency_ms, "ms")}**\n\n## Scenario results\n\n| Scenario | Category | Status | Issues |\n| --- | --- | --- | ---: |\n${rows || "| No scenarios | — | — | 0 |"}\n`;
    downloadBlob(markdown, `${reportFileStem()}.md`, "text/markdown;charset=utf-8");
    showNotice("Markdown report downloaded");
  }

  async function downloadCsv() {
    if (!rawReport.run_id || rawReport.run_id === "demo-preview") {
      setError("Run a benchmark through the API before downloading CSV.");
      return;
    }
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/runs/${rawReport.run_id}/export?format=csv`);
      if (!response.ok) throw new Error(`CSV export failed (${response.status})`);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${reportFileStem()}.csv`;
      link.click();
      URL.revokeObjectURL(url);
      showNotice("CSV report downloaded");
    } catch (exportError) {
      setError(`Could not download CSV: ${exportError.message}`);
    }
  }

  async function validateCurrentReport() {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/reports/validate`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(rawReport) });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `Validation failed (${response.status})`);
      setValidationResult(payload);
      showNotice(payload.valid ? "Report is schema valid" : "Report has schema issues");
    } catch (validationError) {
      setError(`Could not validate report: ${validationError.message}`);
    }
  }

  async function copyRunId() {
    if (!rawReport.run_id) return;
    try {
      await navigator.clipboard.writeText(rawReport.run_id);
      setCopiedRunId(true);
      showNotice("Run ID copied");
      setTimeout(() => setCopiedRunId(false), 1600);
    } catch (copyError) {
      setError(`Could not copy run ID: ${copyError.message}`);
    }
  }

  async function pollRunJob(initialJob, onUpdate) {
    let job = initialJob;
    while (job.status === "queued" || job.status === "running") {
      await new Promise((resolve) => setTimeout(resolve, 250));
      const response = await apiFetch(`${API_BASE_URL}/api/runs/jobs/${job.job_id}`);
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `Progress request failed (${response.status})`);
      job = payload;
      onUpdate(job);
    }
    return job;
  }

  function streamRunJob(initialJob, onUpdate) {
    if (typeof EventSource === "undefined" || API_KEY) return pollRunJob(initialJob, onUpdate);
    return new Promise((resolve, reject) => {
      const source = new EventSource(`${API_BASE_URL}/api/runs/jobs/${initialJob.job_id}/events`);
      let fallbackStarted = false;
      const fallbackToPolling = () => {
        if (fallbackStarted) return;
        fallbackStarted = true;
        source.close();
        pollRunJob(initialJob, onUpdate).then(resolve).catch(reject);
      };
      source.onmessage = (event) => {
        try {
          const job = JSON.parse(event.data);
          onUpdate(job);
          if (["completed", "failed", "cancelled"].includes(job.status)) {
            source.close();
            resolve(job);
          }
        } catch (streamError) {
          source.close();
          reject(streamError);
        }
      };
      source.onerror = fallbackToPolling;
    });
  }

  async function consumeRunJob(initialJob, successMessage) {
    let job = initialJob;
    setActiveJobId(job.job_id || "");
    job = await streamRunJob(job, (nextJob) => {
      setRunProgress({
        progress: nextJob.progress ?? 0,
        currentScenario: nextJob.current_scenario || "Finalizing report",
      });
    });
    if (job.status === "failed") throw new Error(job.error || "The benchmark job failed.");
    if (job.status === "cancelled") throw new Error("Benchmark cancelled.");
    if (!job.report?.summary || !Array.isArray(job.report.comparisons)) {
      throw new Error("The API returned an invalid AgentStateBench report.");
    }
    setRunProgress({ progress: 100, currentScenario: "Complete" });
    setReport(job.report);
    setSelectedId(job.report.comparisons[0]?.scenario_id ?? "");
    setFileName("Latest API run");
    await loadHistory(true);
    await loadJobs(true);
    showNotice(successMessage);
    return job;
  }

  async function runProfile(profileId) {
    setIsRunning(true);
    setRunProgress({ progress: 0, currentScenario: "Preparing saved profile" });
    setError("");
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/profiles/${profileId}/run`, { method: "POST" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `Profile run request failed (${response.status})`);
      await consumeRunJob(payload, "Profile benchmark completed");
    } catch (profileError) {
      setError(`Could not run profile: ${profileError.message}`);
    } finally {
      setIsRunning(false);
      setActiveJobId("");
    }
  }

  async function retryJob(jobId) {
    setIsRunning(true);
    setRunProgress({ progress: 0, currentScenario: "Preparing retry" });
    setError("");
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/runs/jobs/${jobId}/retry`, { method: "POST" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || `Retry request failed (${response.status})`);
      await consumeRunJob(payload, "Benchmark retry completed");
    } catch (retryError) {
      setError(`Could not retry job: ${retryError.message}`);
    } finally {
      setIsRunning(false);
      setActiveJobId("");
      await loadJobs(true);
    }
  }

  async function runBenchmark() {
    setIsRunning(true);
    setRunProgress({ progress: 0, currentScenario: "Preparing benchmark" });
    setError("");
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/runs/jobs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(buildRunRequest({ suiteId: runSuite, preset: runPreset, repeat: runOptions.repeat, dryRunMigration: runOptions.dryRunMigration, failFast: runOptions.failFast })),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(payload.detail || `Benchmark request failed (${response.status})`);
      }
      await consumeRunJob(payload, "Benchmark completed");
    } catch (runError) {
      setError(`Could not run benchmark: ${runError.message}`);
    } finally {
      setIsRunning(false);
      setActiveJobId("");
    }
  }

  async function cancelBenchmark() {
    if (!activeJobId) return;
    try {
      await apiFetch(`${API_BASE_URL}/api/runs/jobs/${activeJobId}/cancel`, { method: "POST" });
      await loadJobs(true);
    } catch (cancelError) {
      setError(`Could not cancel benchmark: ${cancelError.message}`);
    }
  }

  return (
    <div className={`app-shell ${theme === "light" ? "theme-light" : ""}`}>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <aside className={`sidebar ${mobileNavOpen ? "mobile-open" : ""}`}>
        <div className="brand-mark">AS</div>
        <div>
          <p className="eyebrow">AgentStateBench</p>
          <h1>Migration cockpit</h1>
        </div>
        <div className="workspace-control"><span className="eyebrow">Project</span><select value={workspace.project_id || "default"} onChange={selectProject} aria-label="Project"><option value="default">Default project</option>{projects.filter((project) => project.id !== "default").map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select><span className="eyebrow">Workspace</span><div><input value={workspaceDraft} onChange={(event) => setWorkspaceDraft(event.target.value)} aria-label="Workspace name" /><button className="button secondary compact" onClick={saveWorkspace}>Save</button></div><small>{workspace.project || "Local benchmark project"}</small></div>
        <button className="mobile-nav-toggle" onClick={() => setMobileNavOpen((current) => !current)} aria-expanded={mobileNavOpen}>Menu {mobileNavOpen ? "×" : "☰"}</button>
        <nav>
          <a className={`nav-link ${activeSection === "projects" ? "active" : ""}`} href="#projects" onClick={() => { setActiveSection("projects"); setMobileNavOpen(false); }}>Projects</a>
          <a className={`nav-link ${activeSection === "profiles" ? "active" : ""}`} href="#profiles" onClick={() => { setActiveSection("profiles"); setMobileNavOpen(false); }}>Profiles</a>
          <a className={`nav-link ${activeSection === "jobs" ? "active" : ""}`} href="#jobs" onClick={() => { setActiveSection("jobs"); setMobileNavOpen(false); }}>Jobs</a>
          <a className={`nav-link ${activeSection === "scenario-catalog" ? "active" : ""}`} href="#scenario-catalog" onClick={() => { setActiveSection("scenario-catalog"); setMobileNavOpen(false); }}>Scenario catalog</a>
          {[["Overview", "overview"], ["Scenarios", "scenarios"], ["Security", "security-overview"], ["Performance", "performance-overview"], ["Compare", "compare"], ["Quality gates", "quality-gates"], ["Scenario config", "scenario-config"], ["Suites", "suites"], ["Schedules", "schedules"], ["Webhooks", "webhooks"], ["Config editor", "config-editor"], ["Adapters", "adapter-health"], ["History", "history"]].map(([label, target]) => <a className={`nav-link ${activeSection === target ? "active" : ""}`} href={`#${target}`} onClick={() => { setActiveSection(target); setMobileNavOpen(false); }} key={target}>{label}</a>)}
        </nav>
        <div className="sidebar-note">
          <span className={`pulse-dot ${apiStatus?.status === "offline" ? "offline-dot" : ""}`} />
          <div><strong>{apiStatus?.status === "offline" ? "API offline" : "API connected"}</strong><small>{apiStatus ? `${apiStatus.report_count || 0} reports · ${apiStatus.active_jobs || 0} active · ${apiStatus.job_count || 0}/${apiStatus.job_retention || 0} jobs` : "Checking backend status..."}</small></div>
        </div>
      </aside>

      <main id="main-content" className="main-content">
        <header className="topbar">
          <div>
            <p className="eyebrow">Benchmark dashboard</p>
            <h2>{report.project || "AgentStateBench report"}</h2>
            <p className="subtle">Run ID: <code>{report.run_id || "unknown"}</code> <button className="copy-run-id" onClick={copyRunId}>{copiedRunId ? "Copied" : "Copy"}</button></p>
          </div>
          <div className="topbar-actions">
            <select className="run-preset" value={runPreset} onChange={(event) => setRunPreset(event.target.value)} disabled={isRunning} aria-label="Run preset"><option value="all">All scenarios</option><option value="memory">Memory</option><option value="behavior">Behavior</option><option value="permissions">Security</option><option value="tools">Tools</option><option value="performance">Performance</option></select>
            <button className="button secondary" onClick={() => setRunOptionsOpen((current) => !current)}>Options</button>
            <button className="button secondary" disabled={isRunning} onClick={runBenchmark}>
              {isRunning ? `Running ${runProgress.progress}%` : "Run benchmark"}
            </button>
            <span className={`status-badge ${isRunning ? "running" : status}`}><span className="status-dot" />{isRunning ? "running" : status}</span>
            <button className="button secondary" disabled={isLoadingReport || isRunning} onClick={loadLatestReport}>
              {isLoadingReport ? "Loading..." : "Load latest"}
            </button>
            <button className="button secondary" onClick={downloadReport}>Download JSON</button>
            <button className="button secondary" onClick={downloadCsv}>Download CSV</button>
            <button className="button secondary" onClick={downloadHtml}>Download HTML</button>
            <button className="button secondary" onClick={downloadMarkdown}>Download Markdown</button>
            <button className="button secondary" onClick={validateCurrentReport}>Validate</button>
            <button className="button secondary theme-toggle" onClick={() => setTheme((current) => current === "dark" ? "light" : "dark")} aria-pressed={theme === "light"}>{theme === "dark" ? "Light mode" : "Dark mode"}</button>
            <a className="button secondary" href={API_DOCS_URL} target="_blank" rel="noreferrer">API docs</a>
            <button className="button primary" onClick={() => fileInput.current?.click()}>
              Load report JSON
            </button>
            <input ref={fileInput} type="file" accept="application/json" hidden onChange={loadReport} />
          </div>
        </header>

        {isBootstrapping && <div className="loading-strip" role="status" aria-live="polite"><span className="loading-spinner" /> Syncing dashboard data…</div>}

        {runOptionsOpen && <div className="run-options"><label>Profile<select value={selectedProfileId} onChange={(event) => { const profile = profiles.find((item) => item.id === event.target.value); if (profile) applyProfile(profile); else setSelectedProfileId(""); }}><option value="">Custom run</option>{profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}</select></label><label>Scenario suite<select value={runSuite} onChange={(event) => setRunSuite(event.target.value)}><option value="">All configured scenarios</option>{suites.map((suite) => <option key={suite.id} value={suite.id}>{suite.name} ({suite.scenario_count})</option>)}</select></label><button className="button secondary compact" onClick={saveProfile}>Save profile</button><label>Repeat<input type="number" min="1" max="20" value={runOptions.repeat} onChange={(event) => setRunOptions((current) => ({ ...current, repeat: event.target.value }))} /></label><label className="checkbox-label"><input type="checkbox" checked={runOptions.dryRunMigration} onChange={(event) => setRunOptions((current) => ({ ...current, dryRunMigration: event.target.checked }))} /> Dry-run migration</label><label className="checkbox-label"><input type="checkbox" checked={runOptions.failFast} onChange={(event) => setRunOptions((current) => ({ ...current, failFast: event.target.checked }))} /> Fail fast</label></div>}

        {error && <div className="alert">{error}</div>}
        {notice && <div className="toast" role="status" aria-live="polite">{notice}</div>}
        {isRunning && <div className="run-progress" role="status" aria-live="polite">
          <div className="run-progress-heading"><span>Benchmark in progress</span><strong>{runProgress.progress}%</strong></div>
          <div className="run-progress-track"><span style={{ width: `${runProgress.progress}%` }} /></div>
          <p>Current scenario: <strong>{runProgress.currentScenario}</strong> <button className="row-action cancel-action" onClick={cancelBenchmark}>Cancel</button></p>
        </div>}
        <div className="loaded-file">Viewing <strong>{fileName}</strong>{validationResult && <span className={`validation-badge ${validationResult.valid ? "valid" : "invalid"}`}>{validationResult.valid ? "Schema valid" : `${validationResult.errors.length} schema errors`}</span>}<span className="shortcut-hint">/ search · Ctrl/⌘+Enter run · Esc close</span></div>

        <section id="overview" className="metric-grid">
          {cards.map((card) => (
            <article className="metric-card" key={card.label}>
              <span className="metric-label">{card.label}</span>
              <strong className={card.tone || ""}>{card.value}</strong>
            </article>
          ))}
        </section>

        <section id="projects" className="panel projects-panel">
          <div className="panel-heading"><div><p className="eyebrow">Workspace administration</p><h3>Projects</h3></div><button className="button primary compact" onClick={startProjectCreate}>New project</button></div>
          <div className="projects-layout">
            <form className="project-form" onSubmit={saveProject}>
              <p className="eyebrow">{editingProjectId ? "Edit project" : "Create project"}</p>
              <label>Name<input value={projectDraft.name} onChange={(event) => setProjectDraft((current) => ({ ...current, name: event.target.value }))} placeholder="Migration project" required /></label>
              <label>Description<textarea value={projectDraft.description} onChange={(event) => setProjectDraft((current) => ({ ...current, description: event.target.value }))} placeholder="What this project benchmarks" rows="3" /></label>
              <label>Config path<input value={projectDraft.config_path} onChange={(event) => setProjectDraft((current) => ({ ...current, config_path: event.target.value }))} placeholder="examples/local-benchmark.json" /></label>
              <div className="project-form-actions"><button className="button primary compact" type="submit">{editingProjectId ? "Update project" : "Create project"}</button>{editingProjectId && <button className="button secondary compact" type="button" onClick={startProjectCreate}>Cancel</button>}</div>
            </form>
            <div className="project-list">{projects.map((project) => <article className={`project-card ${workspace.project_id === project.id ? "selected-project" : ""}`} key={project.id}><div className="project-card-heading"><div><strong>{project.name}</strong><small>{project.id}</small></div>{workspace.project_id === project.id && <span className="result pass">Active</span>}</div><p>{project.description || "No description"}</p><small>{project.config_path || "Default configuration"}</small><div className="project-card-actions"><button className="button secondary compact" onClick={() => selectProject({ target: { value: project.id } })}>Select</button><button className="row-action" onClick={() => startProjectEdit(project)}>Edit</button>{project.id !== "default" && <button className="row-action danger-action" onClick={() => deleteProject(project.id)}>Delete</button>}</div></article>)}</div>
          </div>
        </section>

        <section id="profiles" className="panel profiles-panel">
          <div className="panel-heading"><div><p className="eyebrow">Reusable run options</p><h3>Benchmark profiles</h3></div><button className="button primary compact" onClick={saveProfile}>Save current options</button></div>
          {profiles.length ? <div className="profile-grid">{profiles.map((profile) => <article className={`profile-card ${selectedProfileId === profile.id ? "selected-profile" : ""}`} key={profile.id}><div className="profile-card-heading"><div><strong>{profile.name}</strong><small>{profile.id}</small></div>{selectedProfileId === profile.id && <span className="result pass">Selected</span>}</div><p>{profile.options?.suite_id ? `Suite ${suites.find((suite) => suite.id === profile.options.suite_id)?.name || profile.options.suite_id}` : (profile.options?.category || "All scenarios")} · repeat {profile.options?.repeat || 1}</p><div className="profile-actions"><button className="button secondary compact" onClick={() => applyProfile(profile)}>Use</button><button className="button primary compact" disabled={isRunning} onClick={() => runProfile(profile.id)}>Run now</button><button className="row-action" onClick={() => updateProfile(profile)}>Edit</button><button className="row-action danger-action" onClick={() => deleteProfile(profile.id)}>Delete</button></div></article>)}</div> : <div className="empty-state"><span>+</span><div><strong>No saved profiles</strong><p>Save the current benchmark options to reuse them later.</p></div></div>}
        </section>

        <section id="jobs" className="panel jobs-panel">
          <div className="panel-heading"><div><p className="eyebrow">Execution history</p><h3>Benchmark jobs</h3></div><button className="button secondary compact" onClick={() => loadJobs(false)}>Refresh jobs</button></div>
          {jobs.length ? <div className="job-list">{jobs.map((job) => <article className="job-card" key={job.job_id}><div className="job-card-heading"><div><strong>{job.job_id.slice(0, 12)}</strong><small>{job.request?.suite_id ? `Suite ${job.request.suite_id}` : (job.request?.category || "All scenarios")} · {job.request?.repeat || 1} repeat</small></div><span className={`result ${job.status === "completed" ? "pass" : job.status === "failed" || job.status === "cancelled" ? "fail" : "warn"}`}>{job.status}</span></div><div className="job-meta"><span>Attempt {job.attempt}/{job.max_attempts}</span><span>{job.progress || 0}%</span>{job.current_scenario && <span>{job.current_scenario}</span>}</div>{job.error && <div className="adapter-error">{job.error}</div>}<div className="job-actions">{job.report && <button className="button secondary compact" onClick={() => applyReport(job.report, `Job ${job.job_id.slice(0, 8)}`)}>View report</button>}{["failed", "cancelled"].includes(job.status) && <button className="button primary compact" disabled={isRunning} onClick={() => retryJob(job.job_id)}>Retry</button>}</div></article>)}</div> : <div className="empty-state"><span>↻</span><div><strong>No jobs recorded</strong><p>Run a benchmark to see queued, completed, failed, and retryable jobs here.</p></div></div>}
        </section>

        <section id="scenario-catalog" className="panel scenario-catalog-panel">
          <div className="panel-heading"><div><p className="eyebrow">Live benchmark definition</p><h3>Scenario catalog</h3></div><div className="scenario-catalog-actions"><span className="panel-meta">{scenarioCatalog.length} enabled scenarios</span><button className="button secondary compact" onClick={() => loadScenarioCatalog(false)}>Refresh catalog</button></div></div>
          {scenarioCatalog.length ? <div className="scenario-catalog-grid">{scenarioCatalog.map((scenario) => <article className="catalog-card" key={scenario.id}><div className="catalog-card-heading"><strong>{scenario.id}</strong><span className="category-pill">{scenario.category}</span></div><p>{scenario.description || "No description"}</p>{scenario.tags?.length ? <div className="suite-categories">{scenario.tags.map((tag) => <span className="tag-chip" key={tag}>{tag}</span>)}</div> : <small>No tags</small>}</article>)}</div> : <div className="empty-state"><span>?</span><div><strong>Scenario catalog unavailable</strong><p>Start the backend API and refresh to load the active scenario definitions.</p></div></div>}
        </section>

        <section className="content-grid">
          <article className="panel category-panel">
            <div className="panel-heading"><div><p className="eyebrow">Coverage</p><h3>Category health</h3></div><span className="panel-meta">{report.summary?.total ?? 0} checks</span></div>
            <div className="category-list">
              {Object.entries(report.categories || {}).map(([category, values]) => {
                const rate = values.total ? Math.round((values.passed / values.total) * 100) : 0;
                return <div className="category-row" key={category}><div className="category-name"><span className={`category-icon ${category}`}>{category.slice(0, 1).toUpperCase()}</span><span>{category}</span></div><div className="progress-track"><span style={{ width: `${rate}%` }} /></div><strong>{rate}%</strong></div>;
              })}
            </div>
          </article>

          <article id="performance" className="panel latency-panel">
            <div className="panel-heading"><div><p className="eyebrow">Performance</p><h3>Latency snapshot</h3></div><span className="trend-chip">p95</span></div>
            <div className="latency-main">{formatNumber(report.metrics?.target_p95_latency_ms, "ms")}</div>
            <p className="subtle">Target p95 latency</p>
            <div className="latency-comparison"><span>Source p95</span><strong>{formatNumber(report.metrics?.source_p95_latency_ms, "ms")}</strong></div>
            <div className="latency-comparison"><span>Target average</span><strong>{formatNumber(report.metrics?.target_average_latency_ms, "ms")}</strong></div>
          </article>
        </section>

        <section id="scenarios" className="panel scenarios-panel">
          <div className="panel-heading scenario-heading"><div><p className="eyebrow">Evidence</p><h3>Scenario results</h3></div><div className="scenario-heading-actions"><span className="panel-meta">{filteredComparisons.length}/{rawReport.comparisons?.length ?? 0} shown</span><button className="button secondary compact" onClick={() => setIsDetailOpen(true)} disabled={!selected}>Details</button></div></div>
          <div className="scenario-filters">
            <label>Search<input ref={scenarioSearchInput} value={scenarioQuery} onChange={(event) => setScenarioQuery(event.target.value)} placeholder="Scenario or category" /></label>
            <label>Category<select value={scenarioCategory} onChange={(event) => setScenarioCategory(event.target.value)}><option value="all">All categories</option>{scenarioCategories.map((category) => <option key={category} value={category}>{category}</option>)}</select></label>
            <label>Status<select value={scenarioStatus} onChange={(event) => setScenarioStatus(event.target.value)}><option value="all">All statuses</option><option value="passed">Passed</option><option value="failed">Failed</option></select></label>
            <button className="button secondary compact" onClick={() => { setScenarioQuery(""); setScenarioCategory("all"); setScenarioStatus("all"); }}>Reset</button>
          </div>
          <div className="table-wrap" onClick={() => setIsDetailOpen(true)}><table><thead><tr><th>Scenario</th><th>Category</th><th>Status</th><th>Issues</th><th>Actions</th></tr></thead><tbody>
            {(report.comparisons || []).map((comparison) => <tr className={selectedId === comparison.scenario_id ? "selected-row" : ""} key={`${comparison.scenario_id}-${comparison.iteration || 1}`} onClick={() => setSelectedId(comparison.scenario_id)}><td><strong>{comparison.scenario_id}</strong></td><td><span className="category-pill">{comparison.category}</span></td><td><span className={`result ${comparison.passed ? "pass" : "fail"}`}>{comparison.passed ? "Passed" : "Failed"}</span></td><td>{comparison.issues?.length || 0}</td><td><button className="row-action" onClick={(event) => { event.stopPropagation(); setSelectedId(comparison.scenario_id); }}>View →</button></td></tr>)}
            {!filteredComparisons.length && <tr><td colSpan="5"><div className="empty-table">No scenarios match these filters.</div></td></tr>}
          </tbody></table></div>
        </section>

        <section id="security-overview" className="panel security-panel">
          <div className="panel-heading"><div><p className="eyebrow">Security posture</p><h3>Permissions & tools</h3></div><span className={`result ${securityComparisons.length === securityPassed ? "pass" : "fail"}`}>{securityComparisons.length === securityPassed ? "Protected" : "Review"}</span></div>
          <div className="security-stats"><div><span>Checks</span><strong>{securityComparisons.length}</strong></div><div><span>Passed</span><strong className="success">{securityPassed}</strong></div><div><span>Failed</span><strong className={securityComparisons.length - securityPassed ? "danger" : "success"}>{securityComparisons.length - securityPassed}</strong></div><div><span>Issues</span><strong className={securityIssues ? "danger" : "success"}>{securityIssues}</strong></div></div>
          <div className="security-categories">{["permissions", "tools"].map((category) => { const checks = securityComparisons.filter((comparison) => comparison.category === category); const passed = checks.filter((comparison) => comparison.passed).length; const rate = checks.length ? Math.round((passed / checks.length) * 100) : 0; return <div className="security-category" key={category}><span>{category}</span><div className="progress-track"><span style={{ width: `${rate}%` }} /></div><strong>{checks.length ? `${rate}%` : "—"}</strong></div>; })}</div>
        </section>

        <section id="performance-overview" className="panel performance-panel">
          <div className="panel-heading"><div><p className="eyebrow">Performance analysis</p><h3>Latency & workload</h3></div><span className="trend-chip">p95</span></div>
          <div className="performance-stats"><div><span>Source p95</span><strong>{formatNumber(rawReport.metrics?.source_p95_latency_ms, "ms")}</strong></div><div><span>Target p95</span><strong className="success">{formatNumber(rawReport.metrics?.target_p95_latency_ms, "ms")}</strong></div><div><span>Target average</span><strong>{formatNumber(rawReport.metrics?.target_average_latency_ms, "ms")}</strong></div><div><span>Run duration</span><strong>{formatNumber(rawReport.duration_ms, "ms")}</strong></div><div><span>Source tokens</span><strong>{formatNumber(rawReport.metrics?.source_total_tokens)}</strong></div><div><span>Target tokens</span><strong>{formatNumber(rawReport.metrics?.target_total_tokens)}</strong></div></div>
          <div className="latency-bars"><div className="latency-bar-row"><span>Source p95</span><div className="progress-track"><span style={{ width: `${Math.min((Number(rawReport.metrics?.source_p95_latency_ms || 0) / Math.max(Number(rawReport.metrics?.source_p95_latency_ms || 0), Number(rawReport.metrics?.target_p95_latency_ms || 0), 1)) * 100, 100)}%` }} /></div><strong>{formatNumber(rawReport.metrics?.source_p95_latency_ms, "ms")}</strong></div><div className="latency-bar-row"><span>Target p95</span><div className="progress-track"><span className="target-bar" style={{ width: `${Math.min((Number(rawReport.metrics?.target_p95_latency_ms || 0) / Math.max(Number(rawReport.metrics?.source_p95_latency_ms || 0), Number(rawReport.metrics?.target_p95_latency_ms || 0), 1)) * 100, 100)}%` }} /></div><strong>{formatNumber(rawReport.metrics?.target_p95_latency_ms, "ms")}</strong></div></div>
        </section>

        <section id="compare" className="panel compare-panel">
          <div className="panel-heading"><div><p className="eyebrow">Regression review</p><h3>Compare runs</h3></div><div className="adapter-heading-actions"><button className="button secondary compact" onClick={compareRuns} disabled={history.entries.length < 2}>Compare</button><button className="button secondary compact" onClick={downloadComparison} disabled={!comparisonReports.left || !comparisonReports.right}>Export</button></div></div>
          <div className="compare-controls"><label>Baseline<select value={compareRunIds.left} onChange={(event) => setCompareRunIds((current) => ({ ...current, left: event.target.value }))}><option value="">Select run</option>{history.entries.map((entry) => <option key={`left-${entry.run_id}`} value={entry.run_id}>{entry.run_id.slice(0, 8)} · {entry.status}</option>)}</select></label><label>Current<select value={compareRunIds.right} onChange={(event) => setCompareRunIds((current) => ({ ...current, right: event.target.value }))}><option value="">Select run</option>{history.entries.map((entry) => <option key={`right-${entry.run_id}`} value={entry.run_id}>{entry.run_id.slice(0, 8)} · {entry.status}</option>)}</select></label></div>
          {comparisonReports.left && comparisonReports.right ? <><div className="compare-metrics"><div><span>Pass rate</span><strong>{formatNumber(comparisonReports.left.pass_rate * 100, "%")} → {formatNumber(comparisonReports.right.pass_rate * 100, "%")}</strong></div><div><span>Target p95</span><strong>{formatNumber(comparisonReports.left.metrics?.target_p95_latency_ms, "ms")} → {formatNumber(comparisonReports.right.metrics?.target_p95_latency_ms, "ms")}</strong></div><div><span>Changed scenarios</span><strong>{comparisonRows.filter((row) => row.left?.passed !== row.right?.passed).length}</strong></div></div><div className="compare-table"><div className="compare-table-heading"><span>Scenario</span><span>Baseline</span><span>Current</span></div>{comparisonRows.map((row) => <div className="compare-table-row" key={row.scenarioId}><strong>{row.scenarioId}</strong><span className={row.left?.passed ? "pass-text" : "fail-text"}>{row.left ? (row.left.passed ? "Passed" : "Failed") : "Missing"}</span><span className={row.right?.passed ? "pass-text" : "fail-text"}>{row.right ? (row.right.passed ? "Passed" : "Failed") : "Missing"}</span></div>)}</div></> : <div className="empty-state"><span>↔</span><div><strong>Select two runs</strong><p>Choose a baseline and current run, then compare their results.</p></div></div>}
        </section>

        <section id="quality-gates" className="panel quality-panel">
          <div className="panel-heading"><div><p className="eyebrow">Release controls</p><h3>Category quality gates</h3></div><button className="button primary compact" onClick={evaluateQualityGate}>Evaluate</button></div>
          <div className="quality-controls"><label>Minimum pass rate (%)<input type="number" min="0" max="100" value={qualityConfig.minPassRate} onChange={(event) => setQualityConfig((current) => ({ ...current, minPassRate: event.target.value }))} /></label><label>Maximum failures<input type="number" min="0" value={qualityConfig.maxFailures} onChange={(event) => setQualityConfig((current) => ({ ...current, maxFailures: event.target.value }))} /></label><label className="checkbox-label"><input type="checkbox" checked={qualityConfig.failOnWarning} onChange={(event) => setQualityConfig((current) => ({ ...current, failOnWarning: event.target.checked }))} /> Fail on warnings</label></div>
          <div className="category-gates">{Object.entries(rawReport.categories || {}).map(([category, values]) => { const rate = values.total ? Math.round((values.passed / values.total) * 100) : 0; return <label key={category}><span>{category}</span><small>Current {rate}%</small><input type="number" min="0" max="100" value={categoryThresholds[category] ?? "100"} onChange={(event) => setCategoryThresholds((current) => ({ ...current, [category]: event.target.value }))} /></label>; })}</div>
          {qualityGate && <div className={`gate-result ${qualityGate.passed ? "passed" : "failed"}`}><strong>{qualityGate.passed ? "Quality gate passed" : "Quality gate failed"}</strong>{qualityGate.reasons?.length ? <ul>{qualityGate.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul> : <span>All configured thresholds are satisfied.</span>}</div>}
        </section>

        <section id="scenario-config" className="panel scenario-config-panel">
          <div className="panel-heading"><div><p className="eyebrow">Scenario authoring</p><h3>Scenario configuration</h3></div><button className="button primary compact" onClick={saveScenarioConfig} disabled={!editingScenario}>Save</button></div>
          <div className="scenario-config-controls"><label>Scenario<select value={editingScenario} onChange={(event) => { const value = event.target.value; const selectedConfig = scenarioConfig.find((scenario) => scenario.id === value); setEditingScenario(value); setScenarioDraft({ description: selectedConfig?.description || "", tags: (selectedConfig?.tags || []).join(", "), enabled: selectedConfig?.enabled !== false }); }}><option value="">Select scenario</option>{scenarioConfig.map((scenario) => <option key={scenario.id} value={scenario.id}>{scenario.id}{scenario.enabled === false ? " (disabled)" : ""}</option>)}</select></label><label>Description<input value={scenarioDraft.description} onChange={(event) => setScenarioDraft((current) => ({ ...current, description: event.target.value }))} placeholder="What this scenario verifies" /></label><label>Tags<input value={scenarioDraft.tags} onChange={(event) => setScenarioDraft((current) => ({ ...current, tags: event.target.value }))} placeholder="smoke, memory" /></label><label className="checkbox-label"><input type="checkbox" checked={scenarioDraft.enabled} onChange={(event) => setScenarioDraft((current) => ({ ...current, enabled: event.target.checked }))} /> Enabled for future runs</label></div>
          <div className="scenario-tag-tools"><div className="scenario-tag-list">{scenarioDraft.tags.split(",").map((tag) => tag.trim()).filter(Boolean).map((tag) => <button className="tag-chip" type="button" key={tag} onClick={() => removeScenarioTag(tag)} title={`Remove ${tag}`}>{tag} ×</button>)}</div><div className="tag-suggestions"><span>Quick tags</span>{scenarioTagOptions.map((tag) => <button className="tag-suggestion" type="button" key={tag} onClick={() => addScenarioTag(tag)} disabled={scenarioDraft.tags.split(",").map((item) => item.trim()).includes(tag)}>+ {tag}</button>)}</div></div>
          <p className="subtle">Changes apply to this API session and are used by future runs.</p>
        </section>

        <section id="suites" className="panel suites-panel">
          <div className="panel-heading"><div><p className="eyebrow">Reusable groups</p><h3>Scenario suites</h3></div><div className="suite-heading-actions"><button className="button secondary compact" onClick={() => { const suite = suites.find((item) => item.id === runSuite); if (suite) startSuiteEdit(suite); }} disabled={!runSuite}>Edit selected</button><button className="button primary compact" onClick={createSuite}>Create from current report</button></div></div>
          {editingSuiteId && <form className="suite-form" onSubmit={saveSuiteEdit}><label>Name<input value={suiteDraft.name} onChange={(event) => setSuiteDraft((current) => ({ ...current, name: event.target.value }))} required /></label><label>Description<input value={suiteDraft.description} onChange={(event) => setSuiteDraft((current) => ({ ...current, description: event.target.value }))} /></label><fieldset><legend>Scenarios</legend><div className="suite-scenario-picker">{(scenarioCatalog.length ? scenarioCatalog : scenarioConfig).map((scenario) => <label key={scenario.id}><input type="checkbox" checked={suiteDraft.scenario_ids.includes(scenario.id)} onChange={() => toggleSuiteScenario(scenario.id)} /> {scenario.id}</label>)}</div></fieldset><div className="project-form-actions"><button className="button primary compact" type="submit">Save suite</button><button className="button secondary compact" type="button" onClick={() => setEditingSuiteId("")}>Cancel</button></div></form>}
          {suites.length ? <div className="suite-grid">{suites.map((suite) => <article className={`suite-card ${runSuite === suite.id ? "selected-suite" : ""}`} key={suite.id}><div className="suite-card-heading"><strong>{suite.name}</strong><span>{suite.scenario_count} scenarios</span></div><p>{suite.description || "Reusable scenario group"}</p><div className="suite-categories">{suite.categories.map((category) => <span className="category-pill" key={category}>{category}</span>)}</div><div className="suite-actions"><button className="button secondary compact" onClick={() => { setRunSuite(suite.id); showNotice(`Suite selected: ${suite.name}`); }}>Use for next run</button><button className="row-action" onClick={() => deleteSuite(suite.id)}>Delete</button></div></article>)}</div> : <div className="empty-state"><span>+</span><div><strong>No suites yet</strong><p>Create a reusable group from the scenarios in the current report.</p></div></div>}
        </section>

        <section id="schedules" className="panel schedules-panel">
          <div className="panel-heading"><div><p className="eyebrow">Automation</p><h3>Scheduled benchmark runs</h3></div><div className="schedule-heading-actions"><select value={selectedScheduleId} onChange={(event) => setSelectedScheduleId(event.target.value)} aria-label="Schedule to edit"><option value="">Select schedule</option>{schedules.map((schedule) => <option key={schedule.id} value={schedule.id}>{schedule.name}</option>)}</select><button className="button secondary compact" onClick={() => { const schedule = schedules.find((item) => item.id === selectedScheduleId); if (schedule) startScheduleEdit(schedule); }} disabled={!selectedScheduleId}>Edit</button><button className="button secondary compact" onClick={() => { const schedule = schedules.find((item) => item.id === selectedScheduleId); if (schedule) toggleSchedule(schedule); }} disabled={!selectedScheduleId}>{schedules.find((item) => item.id === selectedScheduleId)?.enabled ? "Pause" : "Resume"}</button><button className="button primary compact" onClick={createSchedule}>Create schedule</button></div></div>
          {editingScheduleId && <form className="schedule-form" onSubmit={saveScheduleEdit}><label>Name<input value={scheduleDraft.name} onChange={(event) => setScheduleDraft((current) => ({ ...current, name: event.target.value }))} required /></label><label>Interval (minutes)<input type="number" min="1" value={scheduleDraft.interval_minutes} onChange={(event) => setScheduleDraft((current) => ({ ...current, interval_minutes: event.target.value }))} required /></label><label className="checkbox-label"><input type="checkbox" checked={scheduleDraft.enabled} onChange={(event) => setScheduleDraft((current) => ({ ...current, enabled: event.target.checked }))} /> Enabled</label><div className="project-form-actions"><button className="button primary compact" type="submit">Save schedule</button><button className="button secondary compact" type="button" onClick={() => setEditingScheduleId("")}>Cancel</button></div></form>}
          {schedules.length ? <div className="schedule-list">{schedules.map((schedule) => <article className="schedule-card" key={schedule.id}><div><strong>{schedule.name}</strong><p>{schedule.request?.suite_id ? `Suite ${suites.find((suite) => suite.id === schedule.request.suite_id)?.name || schedule.request.suite_id}` : "All configured scenarios"} · every {Math.round(schedule.interval_seconds / 60)} minutes</p></div><div className="schedule-meta"><span className={`result ${schedule.enabled ? "pass" : "fail"}`}>{schedule.enabled ? "Enabled" : "Paused"}</span><small>Next {new Date(schedule.next_run_at * 1000).toLocaleString()}</small></div><div className="schedule-actions"><button className="button secondary compact" onClick={() => triggerSchedule(schedule.id)}>Run now</button><button className="row-action" onClick={() => deleteSchedule(schedule.id)}>Delete</button></div>{schedule.last_error && <div className="adapter-error">{schedule.last_error}</div>}</article>)}</div> : <div className="empty-state"><span>◷</span><div><strong>No schedules yet</strong><p>Create an hourly schedule from the current suite and run options.</p></div></div>}
        </section>

        <section id="webhooks" className="panel webhooks-panel">
          <div className="panel-heading"><div><p className="eyebrow">Event subscriptions</p><h3>Webhook registry</h3></div><div className="webhook-heading-actions"><span className={`result ${webhookDeliveryEnabled ? "pass" : "warn"}`}>{webhookDeliveryEnabled ? "Delivery enabled" : "Registry only"}</span><button className="button primary compact" onClick={startWebhookCreate}>New webhook</button></div></div>
          <p className="subtle webhook-notice">Subscriptions are stored and validated here. Outbound delivery is disabled until secure opt-in delivery is configured.</p>
          {editingWebhookId || webhookDraft.name || webhookDraft.url ? <form className="webhook-form" onSubmit={saveWebhook}>
            <p className="eyebrow">{editingWebhookId ? "Edit subscription" : "Add subscription"}</p>
            <label>Name<input value={webhookDraft.name} onChange={(event) => setWebhookDraft((current) => ({ ...current, name: event.target.value }))} placeholder="Release notifications" required /></label>
            <label>HTTPS endpoint<input type="url" value={webhookDraft.url} onChange={(event) => setWebhookDraft((current) => ({ ...current, url: event.target.value }))} placeholder="https://hooks.example.com/agentstatebench" required /></label>
            <fieldset><legend>Events</legend><div className="webhook-event-picker">{WEBHOOK_EVENTS.map((eventName) => <label key={eventName}><input type="checkbox" checked={webhookDraft.events.includes(eventName)} onChange={() => toggleWebhookEvent(eventName)} /> {eventName}</label>)}</div></fieldset>
            <label className="checkbox-label"><input type="checkbox" checked={webhookDraft.enabled} onChange={(event) => setWebhookDraft((current) => ({ ...current, enabled: event.target.checked }))} /> Enabled for future delivery</label>
            <label>Signing secret <span className="subtle">(optional; blank keeps the existing secret when editing)</span><input type="password" value={webhookDraft.secret} onChange={(event) => setWebhookDraft((current) => ({ ...current, secret: event.target.value }))} placeholder="Stored securely for opt-in delivery" autoComplete="new-password" /></label>
            <div className="project-form-actions"><button className="button primary compact" type="submit">{editingWebhookId ? "Update webhook" : "Add webhook"}</button><button className="button secondary compact" type="button" onClick={startWebhookCreate}>Cancel</button></div>
          </form> : null}
          {webhooks.length ? <div className="webhook-list">{webhooks.map((webhook) => <article className="webhook-card" key={webhook.id}><div className="webhook-card-heading"><div><strong>{webhook.name}</strong><small>{webhook.id}</small></div><span className={`result ${webhook.enabled ? "pass" : "fail"}`}>{webhook.enabled ? "Enabled" : "Paused"}</span></div><p className="webhook-url">{webhook.url}</p><div className="webhook-events">{webhook.events.map((eventName) => <span className="tag-chip" key={eventName}>{eventName}</span>)}{webhook.has_secret && <span className="secret-badge">Secret configured</span>}</div><div className="webhook-actions"><button className="button secondary compact" onClick={() => startWebhookEdit(webhook)}>Edit</button><button className="row-action danger-action" onClick={() => deleteWebhook(webhook.id)}>Delete</button></div></article>)}</div> : <div className="empty-state"><span>↗</span><div><strong>No webhook subscriptions</strong><p>Add an HTTPS endpoint to prepare event notifications for a future secure delivery opt-in.</p></div></div>}
        </section>

        <section id="config-editor" className="panel config-editor-panel">
          <div className="panel-heading"><div><p className="eyebrow">Configuration authoring</p><h3>JSON config editor</h3></div><div className="config-editor-actions"><button className="button secondary compact" onClick={validateConfigDraft}>Validate</button><button className="button primary compact" onClick={saveConfigDraft} disabled={configSaving}>{configSaving ? "Saving..." : "Save & apply"}</button></div></div>
          <textarea className="config-editor-textarea" value={configDraft} onChange={(event) => { setConfigDraft(event.target.value); setConfigValidation(null); }} aria-label="Benchmark configuration JSON" spellCheck="false" />
          {configValidation && <div className={`config-validation ${configValidation.valid ? "valid" : "invalid"}`}><strong>{configValidation.valid ? "Configuration is valid" : "Configuration needs attention"}</strong>{configValidation.valid ? <span>{configValidation.summary?.scenario_count || 0} scenarios · schema {configValidation.summary?.schema_version}</span> : <ul>{configValidation.errors.map((item) => <li key={item}>{item}</li>)}</ul>}</div>}
        </section>

        <section id="adapter-health" className="panel adapter-panel">
          <div className="panel-heading"><div><p className="eyebrow">Runtime diagnostics</p><h3>Adapter health</h3></div><div className="adapter-heading-actions"><span className={`result ${adapterHealth?.status === "healthy" ? "pass" : "fail"}`}>{adapterHealth ? adapterHealth.status : "Unknown"}</span><button className="button secondary compact" onClick={() => loadAdapterHealth(false)}>Refresh</button></div></div>
          {adapterHealth ? <div className="adapter-grid">{Object.entries(adapterHealth.adapters || {}).map(([label, adapter]) => <article className="adapter-card" key={label}><div className="adapter-card-heading"><strong>{label}</strong><span className={`result ${adapter.status === "healthy" ? "pass" : "fail"}`}>{adapter.status}</span></div><p>{adapter.name || adapter.type}</p>{adapter.error ? <div className="adapter-error">{adapter.error}</div> : <div className="adapter-counts"><span>Memory <strong>{adapter.memories}</strong></span><span>Permissions <strong>{adapter.permissions}</strong></span><span>Tools <strong>{adapter.tools}</strong></span></div>}</article>)}</div> : <div className="empty-state"><span>?</span><div><strong>Health not loaded</strong><p>Start the API and refresh to validate both adapters.</p></div></div>}
        </section>

        <section className="content-grid detail-grid">
          <article className="panel detail-panel"><div className="panel-heading"><div><p className="eyebrow">Scenario detail</p><h3>{selected?.scenario_id || "No scenario selected"}</h3></div>{selected && <span className={`result ${selected.passed ? "pass" : "fail"}`}>{selected.passed ? "Passed" : "Failed"}</span>}</div>{selected?.differences?.length ? <ul className="difference-list">{selected.differences.map((difference) => <li key={difference}>{difference}</li>)}</ul> : <div className="empty-state"><span>✓</span><div><strong>No differences detected</strong><p>Source and target behavior matched for this scenario.</p></div></div>}</article>
          <article id="security" className="panel issue-panel"><div className="panel-heading"><div><p className="eyebrow">Diagnostics</p><h3>Structured issues</h3></div><span className={`issue-count ${issueCount ? "has-issues" : ""}`}>{issueCount}</span></div>{issueCount ? <div className="issue-list">{(report.comparisons || []).flatMap((comparison) => (comparison.issues || []).map((issue) => <div className="issue" key={`${comparison.scenario_id}-${issue.code}`}><span className={`severity ${issue.severity}`}>{issue.severity}</span><div><strong>{issue.code}</strong><p>{issue.message}</p></div></div>))}</div> : <div className="empty-state"><span>✓</span><div><strong>Clean run</strong><p>No structured issues were reported.</p></div></div>}</article>
        </section>
        <footer>AgentStateBench UI · React frontend for local benchmark reports</footer>
        <section id="history" className="panel trends-panel">
          <div className="panel-heading"><div><p className="eyebrow">History</p><h3>Run trends</h3></div><div className="history-actions"><button className={`button secondary compact ${autoRefresh ? "active-control" : ""}`} onClick={() => setAutoRefresh((current) => !current)}>{autoRefresh ? "Live on" : "Live off"}</button><button className="button secondary compact" onClick={() => loadHistory(false)}>Refresh</button></div></div>
          <p className="subtle trend-summary">{history.trends?.runs ?? 0} run{history.trends?.runs === 1 ? "" : "s"} in this API session</p>
          <div className="trend-grid">
            <div className="trend-card"><div className="trend-card-heading"><span>Pass rate</span><strong>{formatNumber((history.trends?.pass_rate?.latest ?? 0) * 100, "%")}</strong></div><TrendBars entries={history.entries} valueKey="pass_rate" tone="pass" formatValue={(value) => formatNumber(value * 100, "%")} /></div>
            <div className="trend-card"><div className="trend-card-heading"><span>Target p95 latency</span><strong>{formatNumber(history.trends?.latency_ms?.target_p95?.latest, "ms")}</strong></div><TrendBars entries={history.entries} valueKey="target_p95_latency_ms" tone="latency" formatValue={(value) => formatNumber(value, "ms")} /></div>
          </div>
          <div className="recent-runs"><div className="recent-runs-heading"><span>Recent runs</span><small>Select a run to reopen its report</small></div>{history.entries.length ? history.entries.slice().reverse().map((entry) => <div className="recent-run" key={entry.run_id}><div><strong>{entry.run_id.slice(0, 12)}</strong><small>{entry.status} · {formatNumber(entry.pass_rate * 100, "%")} · {entry.finished_at}</small></div><div className="recent-run-actions"><button className="button secondary compact" onClick={() => loadRunById(entry.run_id)}>Load</button><button className="button secondary compact" onClick={() => removeRunFromSession(entry.run_id)} title="Remove from active API session">Remove</button></div></div>) : <div className="trend-empty">No API runs yet.</div>}</div>
        </section>
        {isDetailOpen && selected && <div className="drawer-backdrop" onClick={() => setIsDetailOpen(false)}>
          <aside className="detail-drawer" role="dialog" aria-modal="true" aria-label={`Details for ${selected.scenario_id}`} onClick={(event) => event.stopPropagation()}>
            <div className="drawer-heading"><div><p className="eyebrow">Scenario evidence</p><h3>{selected.scenario_id}</h3></div><button className="drawer-close" onClick={() => setIsDetailOpen(false)} aria-label="Close details">×</button></div>
            <div className="drawer-meta"><span className="category-pill">{selected.category}</span><span className={`result ${selected.passed ? "pass" : "fail"}`}>{selected.passed ? "Passed" : "Failed"}</span></div>
            {selected.differences?.length ? <div className="drawer-section"><p className="eyebrow">Differences</p><ul className="difference-list">{selected.differences.map((difference) => <li key={difference}>{difference}</li>)}</ul></div> : <div className="drawer-clean">✓ No differences detected</div>}
            {selected.issues?.length ? <div className="drawer-section"><p className="eyebrow">Issues</p>{selected.issues.map((issue) => <div className="issue" key={`${selected.scenario_id}-${issue.code}`}><span className={`severity ${issue.severity}`}>{issue.severity}</span><div><strong>{issue.code}</strong><p>{issue.message}</p></div></div>)}</div> : null}
            <div className="drawer-section observation-grid"><div><p className="eyebrow">Source output</p><pre>{selected.source?.output || "No output"}</pre><small>{formatNumber(selected.source?.latency_ms, "ms")}</small></div><div><p className="eyebrow">Target output</p><pre>{selected.target?.output || "No output"}</pre><small>{formatNumber(selected.target?.latency_ms, "ms")}</small></div></div>
          </aside>
        </div>}
        {failedComparisons.length > 0 && <section className="panel failure-panel">
          <div className="panel-heading"><div><p className="eyebrow">Actionable diagnostics</p><h3>Failure explanation</h3></div><span className="issue-count has-issues">{failedComparisons.length}</span></div>
          <div className="failure-list">{failedComparisons.map((comparison) => { const explanation = explainFailure(comparison); return <div className="failure-card" key={`${comparison.scenario_id}-${comparison.iteration || 1}`}><span className="severity error">failed</span><div><strong>{comparison.scenario_id}</strong><p>{explanation.reason}</p><small>Next check: {explanation.nextCheck}</small></div><button className="row-action" onClick={() => { setSelectedId(comparison.scenario_id); setIsDetailOpen(true); }}>Open details →</button></div>; })}</div>
        </section>}
      </main>
    </div>
  );
}

export default function AppWithErrorBoundary() {
  return <AppErrorBoundary><App /></AppErrorBoundary>;
}
