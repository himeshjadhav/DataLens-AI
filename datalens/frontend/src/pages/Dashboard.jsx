// Dashboard.jsx

import { useState, useEffect, useRef } from "react";
import axios from "axios";

import Charts from "../components/Charts";
import UploadZone from "../components/UploadZone";
import ChartDownloader from "../components/ChartDownloader";
import ThemeToggle from "../components/ThemeToggle";

import Datasets from "./Datasets";
import History from "./History";
import Reports from "./Reports";
import Settings from "./Settings";

const saveAs = (blob, filename) => {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

// ───────────────── CONSTANTS & HELPERS ─────────────────

// Fallbacks only. Pass a `user` prop ({ name, role }) from your auth context.
const DEFAULT_USER_NAME = "Himesh";
const DEFAULT_USER_ROLE = "Analyst";
const MAX_HISTORY_ITEMS = 50;

// Dataset deletion calls DELETE /api/dataset/{dataset_id} on the backend.
// Set to false to hide/disable delete everywhere if the endpoint is unavailable.
const DATASET_DELETE_ENABLED = true;

// NOTE: datasets are no longer stored in localStorage. The backend is the
// single source of truth (GET /api/dataset/list).
const STORAGE_KEYS = {
  history: "datalens_history",
  reports: "savedReports",
};

// Safe localStorage read: a corrupted value must never crash the page.
const loadJSON = (key, fallback) => {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return parsed ?? fallback;
  } catch (err) {
    console.warn(`Could not read "${key}" from localStorage`, err);
    return fallback;
  }
};

// Safe localStorage write: handles quota errors. Returns true on success.
const saveJSON = (key, value) => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch (err) {
    console.warn(`Could not write "${key}" to localStorage`, err);
    return false;
  }
};

const formatCell = (cell) => {
  if (cell === null || cell === undefined) return "—";
  if (typeof cell === "object") return JSON.stringify(cell);
  return String(cell);
};

const getGreeting = () => {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
};

const toRowArray = (row) => (Array.isArray(row) ? row : Object.values(row || {}));

// All dataset IDs are handled as trimmed strings everywhere in this file, so a
// numeric backend ID (e.g. 12) can never mismatch a string ID (e.g. "12").
const toIdString = (value) =>
  value === null || value === undefined ? "" : String(value).trim();

// Normalizes whatever /api/dataset/list returns into [{ id, name, rows, columns }].
// Accepts either a bare array or an object like { datasets: [...] }.
const normalizeDatasetList = (data) => {
  const list = Array.isArray(data)
    ? data
    : Array.isArray(data?.datasets)
      ? data.datasets
      : [];

  const seen = new Set();
  const result = [];
  for (const d of list) {
    const id = toIdString(d?.dataset_id ?? d?.id);
    if (!id || seen.has(id)) continue; // skip invalid or duplicate IDs
    seen.add(id);
    result.push({
      id,
      name: d?.name ?? d?.filename ?? id,
      rows: d?.rows,
      columns: d?.columns,
    });
  }
  return result;
};

export default function Dashboard({ darkMode, setDarkMode, user }) {
  const userName = user?.name || DEFAULT_USER_NAME;
  const userRole = user?.role || DEFAULT_USER_ROLE;

  // Backend API base URL. Override with VITE_API_BASE_URL when needed.
  const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

  const fetchDatasetPreview = async (id) => {
    const res = await axios.get(
      `${API_BASE}/api/dataset/preview/${encodeURIComponent(id)}`,
      { params: { limit: 100 } }
    );
    return res.data;
  };

  const chartRef = useRef(null);

  // Guards against state updates after unmount, and against an older dataset
  // request overwriting the result of a newer one.
  const isMountedRef = useRef(false);
  const datasetRequestRef = useRef(0);

  // ───────────────── STATES ─────────────────

  const [question, setQuestion] = useState("");
  const [datasetId, setDatasetId] = useState("");
  const [datasets, setDatasets] = useState([]);
  const [historyItems, setHistoryItems] = useState([]);
  const [reports, setReports] = useState([]);
  const [response, setResponse] = useState(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [activePage, setActivePage] = useState("Dashboard");
  const [datasetSearch, setDatasetSearch] = useState("");
  const [askOpen, setAskOpen] = useState(false);
  const [globalSearch, setGlobalSearch] = useState("");
  const [activeSection, setActiveSection] = useState("Overview");
  const [selectedIntelligenceItem, setSelectedIntelligenceItem] = useState(null);
  // true once the first dataset request has finished (successfully or not)
  const [datasetsLoaded, setDatasetsLoaded] = useState(false);
  // true when the last dataset request failed
  const [datasetsError, setDatasetsError] = useState(false);
  // Which dataset the currently displayed `response` belongs to.
  const [responseDatasetId, setResponseDatasetId] = useState("");
  // ID of the dataset currently being deleted (prevents double clicks)
  const [deletingId, setDeletingId] = useState("");

  // Shared theme classes (keeps light mode readable everywhere)
  const cardCls = darkMode
    ? "bg-[#111827] border-white/[0.07]"
    : "bg-white border-gray-200 shadow-sm";
  const dividerCls = darkMode ? "border-white/10" : "border-gray-200";
  const rowDividerCls = darkMode ? "border-white/5" : "border-gray-100";
  const bodyTextCls = darkMode ? "text-gray-300" : "text-gray-700";
  const mutedTextCls = darkMode ? "text-gray-400" : "text-gray-600";
  const subtleBoxCls = darkMode ? "bg-white/[0.03]" : "bg-gray-50";

  // ───────────────── FETCH DATASETS FROM BACKEND ─────────────────
  // The backend is the single source of truth for datasets. Selection rules:
  //   1. Prefer `preferredId` (e.g. a dataset that was just uploaded) if it exists.
  //   2. Otherwise keep the currently selected dataset if it still exists.
  //   3. Otherwise fall back to the first available dataset (or "" if none).
  // On failure the list is emptied so the UI never shows stale/phantom datasets.
  //
  // Returns:
  //   - the normalized list on success (may be [] if the backend has no datasets)
  //   - false if the request failed
  //   - null if the request was cancelled, the component unmounted, or a newer
  //     request superseded this one (callers should then do nothing further)

  const refreshDatasets = async (preferredId = null, { signal } = {}) => {
    const requestId = ++datasetRequestRef.current;
    const isStale = () => !isMountedRef.current || requestId !== datasetRequestRef.current;

    try {
      const res = await axios.get(`${API_BASE}/api/dataset/list`, { signal });
      if (isStale()) return null;

      const list = normalizeDatasetList(res.data);
      const preferred = toIdString(preferredId);

      setDatasets(list);
      setDatasetsError(false);
      setDatasetsLoaded(true);
      setDatasetId((current) => {
        if (preferred && list.some((d) => d.id === preferred)) return preferred;
        const currentId = toIdString(current);
        if (currentId && list.some((d) => d.id === currentId)) return currentId;
        return list.length > 0 ? list[0].id : "";
      });

      return list;
    } catch (err) {
      if (axios.isCancel(err) || isStale()) return null;

      console.error("Could not fetch datasets from backend:", err);
      setDatasets([]);
      setDatasetId("");
      setDatasetsError(true);
      setDatasetsLoaded(true);
      return false;
    }
  };

  // ───────────────── LOAD DATA ON STARTUP ─────────────────

  useEffect(() => {
    isMountedRef.current = true;
    const controller = new AbortController();

    // Datasets come from the backend (aborted if the component unmounts).
    refreshDatasets(null, { signal: controller.signal });

    // History and reports are still kept in localStorage.
    const savedHistory = loadJSON(STORAGE_KEYS.history, []);
    if (Array.isArray(savedHistory)) setHistoryItems(savedHistory);

    const savedReports = loadJSON(STORAGE_KEYS.reports, []);
    if (Array.isArray(savedReports)) setReports(savedReports);

    return () => {
      isMountedRef.current = false;
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ───────────────── UPLOAD ─────────────────

  const uploadFile = async (file) => {
    if (!file) return;

    const formData = new FormData();
    formData.append("file", file);

    try {
      setUploading(true);

      const res = await axios.post(`${API_BASE}/api/dataset/upload`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      // Validate the returned ID before using it to refresh/select anything.
      const uploadedId = toIdString(res.data?.dataset_id);
      if (!uploadedId) {
        console.error("Upload response had no usable dataset_id:", res.data);
        alert(
          "The file was sent, but the server did not return a valid dataset ID. Refreshing the dataset list."
        );
        // Re-sync with the backend without selecting anything specific.
        await refreshDatasets();
        return;
      }

      // Re-sync with the backend and select the dataset that was just uploaded.
      const list = await refreshDatasets(uploadedId);
      if (list === null) return; // unmounted or superseded: nothing more to do
      if (list === false) {
        alert(
          "The file was uploaded, but the dataset list could not be refreshed from the server. Reload the page or try again shortly."
        );
        return;
      }

      const uploaded = list.find((d) => d.id === uploadedId);
      if (!uploaded) {
        alert("The upload finished, but the dataset was not found in the backend dataset list.");
        return;
      }

      alert(`Dataset uploaded: ${uploaded.name || res.data?.name || uploadedId}`);
    } catch (err) {
      console.error(err);
      alert("Upload failed");
    } finally {
      if (isMountedRef.current) setUploading(false);
    }
  };

  // ───────────────── DELETE DATASET ─────────────────
  // Deletes on the backend first, then re-syncs the list. The UI never removes a
  // dataset locally on its own, so it cannot drift from the backend.
  // Selection after deletion follows the usual rules (first remaining dataset, or none).

  const deleteDataset = async (id) => {
    if (!DATASET_DELETE_ENABLED) {
      alert("Deleting datasets is not supported yet.");
      return false;
    }

    const key = toIdString(id);
    if (!key || deletingId) return false;

    const target = datasets.find((d) => d.id === key);
    const label = target?.name || key;
    if (!window.confirm(`Delete dataset "${label}"? This cannot be undone.`)) return false;

    try {
      setDeletingId(key);
      await axios.delete(`${API_BASE}/api/dataset/${encodeURIComponent(key)}`);
    } catch (err) {
      console.error("Dataset delete failed:", err);
      const status = err?.response?.status;
      if (isMountedRef.current) {
        if (status === 404 || status === 405) {
          alert(
            "The server could not delete this dataset. Check that the backend exposes DELETE /api/dataset/{dataset_id} and that the dataset still exists."
          );
        } else {
          alert("Failed to delete the dataset.");
        }
        setDeletingId("");
      }
      // The dataset may or may not be gone; re-sync to show the truth.
      await refreshDatasets();
      return false;
    }

    if (isMountedRef.current) setDeletingId("");
    const list = await refreshDatasets();
    if (list === false && isMountedRef.current) {
      alert("The dataset was deleted, but the dataset list could not be refreshed from the server.");
    }
    return true;
  };

  // ───────────────── RENAME DATASET (DISABLED) ─────────────────
  // The backend has no rename endpoint yet. A frontend-only rename would be
  // misleading (it would revert on the next refresh), so this stays a no-op.

  const renameDataset = () => {
    alert("Renaming datasets is not supported yet.");
  };

  // ───────────────── RUN QUERY ─────────────────
  // Returns true on success so callers (e.g. the Ask AI modal) know whether to close.

  const runQuery = async () => {
    if (!datasetId) {
      alert("Upload or select a dataset first.");
      return false;
    }
    if (!datasets.some((d) => d.id === datasetId)) {
      alert("The selected dataset is no longer available. Please select another dataset.");
      return false;
    }
    if (!question.trim()) {
      alert("Enter a question to analyze.");
      return false;
    }

    try {
      setLoading(true);

      const res = await axios.post(`${API_BASE}/api/query/run`, {
        question,
        dataset_id: datasetId,
      });

      // The component may have unmounted while the request was running.
      if (!isMountedRef.current) return false;

      setResponse(res.data);
      setResponseDatasetId(datasetId);

      const historyItem = {
        ...res.data,
        dataset_id: toIdString(datasetId),
        created_at: new Date().toISOString(),
      };

      // Cap history so localStorage never grows unbounded.
      let updatedHistory = [historyItem, ...historyItems].slice(0, MAX_HISTORY_ITEMS);
      if (!saveJSON(STORAGE_KEYS.history, updatedHistory)) {
        // Quota hit: keep only the most recent entries and retry once.
        updatedHistory = updatedHistory.slice(0, 10);
        saveJSON(STORAGE_KEYS.history, updatedHistory);
      }
      setHistoryItems(updatedHistory);
      return true;
    } catch (err) {
      console.error(err);
      if (isMountedRef.current) alert("Query failed");
      return false;
    } finally {
      if (isMountedRef.current) setLoading(false);
    }
  };

  // ───────────────── OPEN A SAVED ANALYSIS (history / reports) ─────────────────
  // A saved item remembers which dataset it ran on. That dataset may no longer
  // exist on the backend. We only re-select the dataset when it is still
  // available; otherwise the saved result is shown read-only (see the banner) and
  // the current dataset selection is left untouched.

  const isDatasetAvailable = (id) => {
    const key = toIdString(id);
    return Boolean(key) && datasets.some((d) => d.id === key);
  };

  const openSavedAnalysis = (item) => {
    if (!item) return;

    if (!datasetsLoaded) {
      alert("Datasets are still loading. Please try again in a moment.");
      return;
    }

    const savedDatasetId = toIdString(item.dataset_id);

    setResponse(item);
    setResponseDatasetId(savedDatasetId);
    setQuestion(item.question || "");
    if (isDatasetAvailable(savedDatasetId)) {
      setDatasetId(savedDatasetId);
    }
    setActiveSection("Overview");
    setActivePage("Dashboard");
  };

  // ───────────────── HISTORY ─────────────────

  const reopenHistory = (item) => openSavedAnalysis(item);

  // ───────────────── SAVE REPORT ─────────────────

  const saveReport = () => {
    if (!response) return;

    const report = {
      ...response,
      id: Date.now(),
      // Use the dataset the displayed result actually belongs to, not whatever
      // dataset happens to be selected right now.
      dataset_id: toIdString(responseDatasetId),
      created_at: new Date().toISOString(),
    };

    const updatedReports = [report, ...reports];
    setReports(updatedReports);
    if (!saveJSON(STORAGE_KEYS.reports, updatedReports)) {
      alert("Report saved for this session, but browser storage is full.");
      return;
    }
    alert("Report saved");
  };

  // ───────────────── OPEN REPORT ─────────────────

  const openReport = (report) => openSavedAnalysis(report);

  // ───────────────── DELETE REPORT ─────────────────
  // Accept the saved report object so entries without IDs can still be removed.
  // Keep key-based deletion for any existing callers.

  const deleteReport = (reportOrKey) => {
    if (reportOrKey && typeof reportOrKey === "object") {
      const updated = reports.filter((report) => report !== reportOrKey);
      setReports(updated);
      saveJSON(STORAGE_KEYS.reports, updated);
      return;
    }

    const reportKey = reportOrKey;
    const hasIdMatch = reports.some((r) => r.id === reportKey);
    const updated = hasIdMatch
      ? reports.filter((r) => r.id !== reportKey)
      : reports.filter((r) => r.query_id !== reportKey);
    setReports(updated);
    saveJSON(STORAGE_KEYS.reports, updated);
  };

  // ───────────────── DOWNLOAD PDF REPORT ─────────────────

  const downloadReport = async () => {
    if (!response?.report_available || !response?.report_filename) {
      alert("PDF report is not available for this analysis.");
      return;
    }

    try {
      const reportUrl = `${API_BASE}/api/reports/${encodeURIComponent(response.report_filename)}`;
      const res = await axios.get(reportUrl, { responseType: "blob" });
      saveAs(res.data, response.report_filename);
    } catch (err) {
      console.error("PDF download failed:", err);
      alert("Unable to download the PDF report.");
    }
  };

  // ───────────────── EXPORT EXCEL ─────────────────

  const exportExcel = async () => {
    const headers = response?.table?.headers;
    const rawRows = response?.table?.rows;

    if (!Array.isArray(headers) || headers.length === 0 || !Array.isArray(rawRows) || rawRows.length === 0) {
      alert("There is no result table to export for this analysis.");
      return;
    }

    try {
      const res = await axios.post(`${API_BASE}/api/export/download`, {
        query_id: response.query_id,
        format: "excel",
      }, { responseType: "blob" });
      saveAs(res.data, "analysis.xlsx");
    } catch (err) {
      console.error("Excel export failed:", err);
      alert("Unable to export this result. Run the query again and retry.");
    }
  };

  // ───────────────── FILTER DATASETS ─────────────────
  // Uses both the page-level search and the top-bar global search.

  const filteredDatasets = datasets.filter((d) => {
    const name = (d.name || "").toLowerCase();
    const id = String(d.id || "").toLowerCase();
    const terms = [datasetSearch, globalSearch]
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean);
    return terms.every((term) => name.includes(term) || id.includes(term));
  });

  // ───────────────── STALE RESULT BANNER ─────────────────
  // Shown when the displayed result belongs to a dataset that is not loaded
  // (deleted on the backend, or the dataset list could not be fetched).

  const responseDatasetUnavailable =
    Boolean(response) && datasetsLoaded && !isDatasetAvailable(responseDatasetId);
  const bannerPages = ["Dashboard", "Insights", "Anomalies", "Forecasts"];
  const showStaleBanner = responseDatasetUnavailable && bannerPages.includes(activePage);

  // ───────────────── SAMPLE QUERIES ─────────────────

  const sampleQueries = [
    "Top 5 products by revenue",
    "Monthly sales trend",
    "Compare revenue by region",
    "Revenue share by category",
    "Highest profit products",
  ];

  // ───────────────── AI SUMMARY FORMATTER ─────────────────

  const renderAISummary = (answer) => {
    const headers = Array.isArray(response?.table?.headers) ? response.table.headers : [];
    const rawRows = Array.isArray(response?.table?.rows) ? response.table.rows : [];
    const rows = rawRows.map(toRowArray);
    const cleanAnswer = String(answer || "").replace(/📌/g, "").replace(/\s+/g, " ").trim();
    const questionText = String(response?.question || question || "").trim();
    const normalizedQuestion = questionText.toLowerCase();
    const normHeader = (header) => String(header).toLowerCase().replace(/[_-]+/g, " ");
    const headerIndex = (pattern) => headers.findIndex((header) => pattern.test(normHeader(header)));
    const countIndex = headers.findIndex((header) =>
      /count|total|number|employees? left/.test(String(header).toLowerCase())
    );
    const numericIndex = headers.findIndex((header, index) =>
      rows.some((row) => row[index] !== "" && row[index] != null && Number.isFinite(Number(row[index])))
    );
    const countValue = countIndex >= 0 ? Number(rows[0]?.[countIndex]) : NaN;
    const valueIndex = Number.isFinite(countValue) ? countIndex : numericIndex;
    const firstValue = valueIndex >= 0 ? Number(rows[0]?.[valueIndex]) : NaN;
    const singleValue = rows.length === 1 && Number.isFinite(firstValue);
    const isEmployeeLeavingQuestion = /employees? (have )?(left|leaved)|attrition|turnover/.test(normalizedQuestion);
    const rateHeaderIndex = headerIndex(/attrition rate|rate|percentage|percent/);
    const groupIndex = headers.findIndex(
      (header, index) =>
        index !== rateHeaderIndex &&
        /department|dept|division|category|region|job role|jobrole|team/.test(normHeader(header))
    );
    const rateRows =
      rateHeaderIndex >= 0
        ? rows
            .map((row) => ({
              label: groupIndex >= 0 ? String(row[groupIndex] ?? "Unknown") : "Group",
              rate: Number(row[rateHeaderIndex]),
            }))
            .filter((item) => Number.isFinite(item.rate))
        : [];
    const formatRate = (value) => `${(Math.abs(value) <= 1 ? value * 100 : value).toFixed(2)}%`;

    let keyFinding = "The query completed successfully, but the returned data does not contain a single numeric summary value.";
    let evidence = headers.length
      ? `The result contains ${rows.length.toLocaleString()} row(s) and ${headers.length} column(s). The summary is based on the returned query result.`
      : "No structured result table was returned for this query.";
    let impact = "Use this result in the context of the question and the dataset selected; a query result alone does not establish a business cause.";
    let recommendation = "Review the generated SQL and returned table to confirm the result matches the question before making a business decision.";

    if (rateRows.length > 0) {
      const highest = rateRows.reduce((a, b) => (b.rate > a.rate ? b : a));
      const lowest = rateRows.reduce((a, b) => (b.rate < a.rate ? b : a));
      const average = rateRows.reduce((sum, item) => sum + item.rate, 0) / rateRows.length;
      keyFinding = `${highest.label} has the highest returned rate at ${formatRate(highest.rate)}.`;
      evidence = `Across ${rateRows.length} returned group(s), the lowest rate is ${formatRate(lowest.rate)} for ${lowest.label}; the unweighted average of returned group rates is ${formatRate(average)}.`;
      impact = "The group with the highest rate may warrant closer review. This comparison does not, by itself, explain why the rate is higher.";
      recommendation = `Review ${highest.label} alongside relevant factors in the dataset, then validate potential drivers before taking action.`;
    } else if (singleValue) {
      const value = firstValue.toLocaleString(undefined, { maximumFractionDigits: 2 });
      const metric = String(headers[valueIndex] || "query result").replace(/[_-]+/g, " ");
      if (isEmployeeLeavingQuestion) {
        keyFinding = `${value} record(s) match this attrition-related query.`;
        evidence = `The returned value is ${value} from the “${metric}” column. Check the filter used in Generated SQL to confirm exactly which records were counted.`;
        impact = "This count indicates the number of matching records in the selected dataset, not the reason employees left.";
        recommendation = "Compare the count with the total employee records and calculate the attrition rate if you need to assess retention.";
      } else {
        keyFinding = `The query returned ${value} for ${metric}.`;
        evidence = `The result table contains one summary row. The value is taken directly from the “${metric}” column.`;
        impact = "Interpret this value according to the metric and filters used in the generated SQL.";
        recommendation = "Validate the generated SQL and compare this metric with a relevant baseline or breakdown.";
      }
    } else if (cleanAnswer) {
      keyFinding = cleanAnswer.split(/(?<=[.!?])\s+/)[0] || cleanAnswer;
      evidence = `The analysis returned ${rows.length.toLocaleString()} row(s)${headers.length ? ` across ${headers.length} column(s)` : ""}. Review the result table and generated SQL for the supporting values.`;
      impact = "The result can inform further investigation, but avoid inferring causes that are not directly supported by the returned data.";
      recommendation = "Use the returned table to identify the relevant groups or metrics, then validate any proposed explanation against the dataset.";
    }

    return (
      <div className="space-y-5">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-2xl border border-indigo-500/20 bg-indigo-500/[0.06] p-5">
            <div className="flex items-center gap-2 mb-3">
              <div className="w-1 h-5 bg-indigo-500 rounded-full" />
              <h3 className="text-xs font-semibold uppercase tracking-[0.16em] text-indigo-400">Key Finding</h3>
            </div>
            <p className={`text-lg font-semibold leading-7 ${darkMode ? "text-white" : "text-gray-900"}`}>{keyFinding}</p>
          </div>
          <div className={`rounded-2xl border p-5 ${darkMode ? "border-white/10 bg-white/[0.025]" : "border-gray-200 bg-gray-50"}`}>
            <div className="flex items-center gap-2 mb-3">
              <div className="w-1 h-5 bg-cyan-500 rounded-full" />
              <h3 className="text-xs font-semibold uppercase tracking-[0.16em] text-cyan-500">Evidence</h3>
            </div>
            <p className={`leading-6 ${bodyTextCls}`}>{evidence}</p>
          </div>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className={`rounded-2xl border border-amber-500/15 p-5 ${darkMode ? "bg-amber-500/[0.035]" : "bg-amber-50"}`}>
            <div className="flex items-center gap-2 mb-3">
              <div className="w-1 h-5 bg-amber-500 rounded-full" />
              <h3 className="text-xs font-semibold uppercase tracking-[0.16em] text-amber-500">Business Impact</h3>
            </div>
            <p className={`leading-6 ${bodyTextCls}`}>{impact}</p>
          </div>
          <div className={`rounded-2xl border border-emerald-500/15 p-5 ${darkMode ? "bg-emerald-500/[0.035]" : "bg-emerald-50"}`}>
            <div className="flex items-center gap-2 mb-3">
              <div className="w-1 h-5 bg-emerald-500 rounded-full" />
              <h3 className="text-xs font-semibold uppercase tracking-[0.16em] text-emerald-500">Recommended Action</h3>
            </div>
            <p className={`leading-6 ${bodyTextCls}`}>{recommendation}</p>
          </div>
        </div>
      </div>
    );
  };

  // ───────────────── KPI CARDS ─────────────────

  const renderKpiCards = () => {
    if (!Array.isArray(response?.table?.rows) || response.table.rows.length === 0) return null;

    const headers = Array.isArray(response.table.headers) ? response.table.headers : [];
    const rows = response.table.rows.map(toRowArray);
    const numericIndex = headers
      .map((_, index) => index)
      .find((index) =>
        rows.some(
          (row) =>
            row[index] !== null &&
            row[index] !== undefined &&
            String(row[index]).trim() !== "" &&
            Number.isFinite(Number(row[index]))
        )
      ) ?? -1;
    const numericValues =
      numericIndex >= 0 ? rows.map((row) => Number(row[numericIndex])).filter(Number.isFinite) : [];
    const metricName =
      numericIndex >= 0 ? String(headers[numericIndex] ?? "Query result").replace(/[_-]+/g, " ") : "Query result";
    const metricTitle = metricName.replace(/\b\w/g, (char) => char.toUpperCase());
    // Only the metric's own name decides whether it's a rate. Matching the question text
    // caused plain counts to render as percentages.
    const isRate = /rate|percent|percentage|pct/.test(metricName.toLowerCase());
    const isSingleAggregate = rows.length === 1 && numericIndex >= 0;

    const fmt = (value) => {
      const n = Number(value);
      if (!Number.isFinite(n)) return String(value ?? "—");
      if (isRate && Math.abs(n) <= 1) return `${(n * 100).toFixed(2)}%`;
      if (isRate) return `${n.toFixed(2)}%`;
      return n.toLocaleString(undefined, { maximumFractionDigits: 2 });
    };

    let cards;
    if (isSingleAggregate) {
      const resultValue = rows[0][numericIndex];
      const nonNumericIndex = rows[0].findIndex(
        (value, index) => index !== numericIndex && value !== null && value !== undefined
      );
      cards = [
        { label: "Rows Returned", value: rows.length, note: "Result table size" },
        { label: "Query Result", value: fmt(resultValue), note: headers[numericIndex] || "Query result" },
        { label: "Metric", value: metricTitle, note: "From generated SQL" },
        { label: "Analysis Type", value: "Aggregate", note: nonNumericIndex >= 0 ? String(rows[0][nonNumericIndex]) : "Single summary value" },
      ];
    } else if (numericValues.length) {
      const max = Math.max(...numericValues);
      const min = Math.min(...numericValues);
      const average = numericValues.reduce((sum, value) => sum + value, 0) / numericValues.length;
      const categoryIndex = headers.findIndex((_, index) => index !== numericIndex);
      const findRow = (target) => rows.find((row) => Number(row[numericIndex]) === target);
      cards = [
        { label: "Groups / Rows", value: rows.length, note: "Returned by query" },
        { label: `Highest ${metricTitle}`, value: fmt(max), note: categoryIndex >= 0 ? String(findRow(max)?.[categoryIndex] ?? "Top result") : "Highest returned value" },
        { label: `Lowest ${metricTitle}`, value: fmt(min), note: categoryIndex >= 0 ? String(findRow(min)?.[categoryIndex] ?? "Lowest result") : "Lowest returned value" },
        { label: `Average ${metricTitle}`, value: fmt(average), note: `Across ${numericValues.length} numeric results` },
      ];
    } else {
      cards = [
        { label: "Rows Returned", value: rows.length, note: "Result table size" },
        { label: "Columns Returned", value: headers.length, note: "Result table width" },
        { label: "Analysis Type", value: "Tabular", note: "Non-numeric result" },
        { label: "Status", value: "Complete", note: "Query executed" },
      ];
    }

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        {cards.map((card) => (
          <div key={card.label} className={`rounded-2xl border p-5 ${cardCls}`}>
            <p className={`text-sm ${mutedTextCls}`}>{card.label}</p>
            <p className={`text-2xl font-bold mt-2 break-words ${darkMode ? "text-white" : "text-gray-900"}`}>{card.value}</p>
            <p className="text-xs text-gray-500 mt-2 truncate" title={String(card.note)}>{card.note}</p>
          </div>
        ))}
      </div>
    );
  };

  // ───────────────── INTELLIGENCE HELPERS ─────────────────

  const getAutonomousInsights = () => {
    const raw =
      response?.autonomous_insights ??
      response?.autonomousInsights ??
      response?.dataset_insights ??
      response?.datasetInsights ??
      response?.insights ??
      [];

    if (Array.isArray(raw)) return raw;
    if (Array.isArray(raw?.alerts)) return raw.alerts;
    if (Array.isArray(raw?.insights)) return raw.insights;
    return [];
  };

  const getAnomalies = () => {
    if (Array.isArray(response?.anomalies)) return response.anomalies;
    if (Array.isArray(response?.anomaly_results)) return response.anomaly_results;
    if (Array.isArray(response?.anomalyResults)) return response.anomalyResults;
    return [];
  };

  const getRootCauses = () => {
    if (Array.isArray(response?.root_causes)) return response.root_causes;
    if (Array.isArray(response?.rootCauses)) return response.rootCauses;
    return [];
  };

  const getRecommendations = () => {
    if (Array.isArray(response?.recommendations)) return response.recommendations;
    if (Array.isArray(response?.recommended_actions)) return response.recommended_actions;
    if (Array.isArray(response?.recommendedActions)) return response.recommendedActions;
    return [];
  };

  const normalizeInsight = (item, index) => {
    if (typeof item === "string") {
      return {
        id: `insight-${index}`,
        title: "Dataset Insight",
        message: item,
        severity: "info",
        metric: "",
        source: "Autonomous Insight Agent",
      };
    }
    return {
      id: item?.id ?? `insight-${index}`,
      title: item?.title ?? item?.name ?? "Dataset Insight",
      message: item?.message ?? item?.insight ?? item?.description ?? item?.explanation ?? "Important pattern detected in the dataset.",
      severity: String(item?.severity ?? item?.level ?? "info").toLowerCase(),
      metric: item?.metric ?? item?.column ?? "",
      source: item?.source ?? "Autonomous Insight Agent",
      value: item?.value,
      change: item?.change ?? item?.deviation_pct,
    };
  };

  const normalizeAnomaly = (item, index) => ({
    id: item?.id ?? `anomaly-${index}`,
    entity: item?.entity ?? item?.label ?? item?.name ?? `Anomaly ${index + 1}`,
    metric: item?.metric ?? "",
    value: item?.value,
    direction: item?.direction ?? "Unusual",
    severity: String(item?.severity ?? "medium").toLowerCase(),
    zScore: item?.z_score ?? item?.zScore,
    deviation: item?.deviation_pct ?? item?.deviation,
    explanation: item?.explanation ?? item?.message ?? "Anomalous behavior detected in the returned data.",
  });

  const getParsedAnswerSection = (heading, nextHeading) => {
    const answer = String(response?.answer ?? "");
    const pattern = nextHeading
      ? new RegExp(`${heading}\\s*(.*?)(?=${nextHeading}|$)`, "is")
      : new RegExp(`${heading}\\s*(.*)$`, "is");
    const match = answer.match(pattern);
    if (!match) return "";
    return match[1].trim();
  };

  const getParsedAnomalies = () => {
    const section = getParsedAnswerSection("Anomalies Detected:", "Root Cause Analysis:");
    if (!section) return [];
    return section
      .split(/\n(?=•|[-*])/)
      .map((item) => item.replace(/^\s*[•*-]\s*/, "").trim())
      .filter(Boolean)
      .map((message, index) => ({
        id: `parsed-anomaly-${index}`,
        entity: message.split("(")[0].trim() || `Anomaly ${index + 1}`,
        metric: "",
        value: null,
        direction: "Unusual",
        severity: "medium",
        zScore: null,
        deviation: null,
        explanation: message,
      }));
  };

  const getParsedRootCauses = () => {
    const section = getParsedAnswerSection("Root Cause Analysis:", "Recommendations:");
    if (!section) return [];
    return section
      .split(/\n(?=•|[-*])/)
      .map((item) => item.replace(/^\s*[•*-]\s*/, "").trim())
      .filter(Boolean);
  };

  const getFallbackInsight = () => {
    const answer = String(response?.answer ?? "").trim();
    if (!answer) return [];
    const cleaned = answer
      .replace(/Anomalies Detected:[\s\S]*$/i, "")
      .replace(/Root Cause Analysis:[\s\S]*$/i, "")
      .replace(/Recommendations:[\s\S]*$/i, "")
      .replace(/\s+/g, " ")
      .trim();
    return cleaned ? [{ title: "AI Analysis", message: cleaned, severity: "info", metric: "" }] : [];
  };

  const rawInsights = getAutonomousInsights();
  const intelligenceInsights = (rawInsights.length ? rawInsights : getFallbackInsight()).map(normalizeInsight);
  const rawAnomalies = getAnomalies();
  const intelligenceAnomalies = (rawAnomalies.length ? rawAnomalies : getParsedAnomalies()).map(normalizeAnomaly);
  const rawRootCauses = getRootCauses();
  const intelligenceRootCauses = rawRootCauses.length ? rawRootCauses : getParsedRootCauses();
  const intelligenceRecommendations = getRecommendations();

  const severityClasses = (severity) => {
    const level = String(severity).toLowerCase();
    if (level.includes("critical") || level.includes("high")) {
      return darkMode
        ? "bg-red-500/10 border-red-500/20 text-red-300"
        : "bg-red-50 border-red-200 text-red-700";
    }
    if (level.includes("medium") || level.includes("warning")) {
      return darkMode
        ? "bg-amber-500/10 border-amber-500/20 text-amber-300"
        : "bg-amber-50 border-amber-200 text-amber-700";
    }
    return darkMode
      ? "bg-indigo-500/10 border-indigo-500/20 text-indigo-300"
      : "bg-indigo-50 border-indigo-200 text-indigo-700";
  };

  const renderEmptyIntelligence = (title, description, query) => (
    <div className={`rounded-3xl border p-10 text-center ${cardCls}`}>
      <div className="w-14 h-14 mx-auto rounded-2xl bg-indigo-500/10 text-indigo-400 flex items-center justify-center text-2xl mb-4">✦</div>
      <h2 className="text-xl font-bold">{title}</h2>
      <p className="text-sm text-gray-500 max-w-xl mx-auto mt-2">{description}</p>
      <button
        onClick={() => {
          setQuestion(query);
          setAskOpen(true);
        }}
        className="mt-6 px-5 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold"
      >
        Ask DataLens AI →
      </button>
    </div>
  );

  const renderInsightsPage = () => (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-indigo-400">INTELLIGENCE</p>
          <h1 className="text-3xl font-bold mt-2">Autonomous Insights</h1>
          <p className="text-sm text-gray-500 mt-1">Patterns and business signals detected automatically from your latest analysis.</p>
        </div>
        <div className={`px-4 py-2 rounded-xl border border-indigo-500/20 bg-indigo-500/10 text-xs ${darkMode ? "text-indigo-300" : "text-indigo-700"}`}>
          {intelligenceInsights.length} insight{intelligenceInsights.length === 1 ? "" : "s"} detected
        </div>
      </div>

      {!response
        ? renderEmptyIntelligence("No analysis yet", "Run a query first. DataLens will use the returned dataset context to surface autonomous insights here.", "Find important insights in this dataset.")
        : intelligenceInsights.length === 0
          ? renderEmptyIntelligence("No autonomous insights returned", "The current response did not contain autonomous insight records. Run an overview or analysis query to generate fresh intelligence.", "Give me an overview of this dataset.")
          : (
            <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-5">
              {intelligenceInsights.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setSelectedIntelligenceItem({ type: "Insight", item })}
                  className={`text-left rounded-3xl border p-6 transition hover:-translate-y-0.5 hover:border-indigo-500/30 ${cardCls}`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="w-10 h-10 rounded-xl bg-indigo-500/10 text-indigo-400 flex items-center justify-center">✦</div>
                    <span className={`px-2.5 py-1 rounded-full border text-[10px] font-semibold uppercase ${severityClasses(item.severity)}`}>{item.severity}</span>
                  </div>
                  <h3 className="font-semibold mt-5">{item.title}</h3>
                  <p className="text-sm text-gray-500 leading-6 mt-2 line-clamp-4">{item.message}</p>
                  {item.metric && (
                    <p className="text-xs text-gray-500 mt-4">
                      Metric · <span className={bodyTextCls}>{item.metric}</span>
                    </p>
                  )}
                </button>
              ))}
            </div>
          )}
    </div>
  );

  const renderAnomaliesPage = () => (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-red-400">INTELLIGENCE</p>
          <h1 className="text-3xl font-bold mt-2">Anomaly Monitor</h1>
          <p className="text-sm text-gray-500 mt-1">Review unusual entities, deviations, severity and supporting explanations.</p>
        </div>
        <div className={`px-4 py-2 rounded-xl border border-red-500/20 bg-red-500/10 text-xs ${darkMode ? "text-red-300" : "text-red-700"}`}>
          {intelligenceAnomalies.length} anomal{intelligenceAnomalies.length === 1 ? "y" : "ies"}
        </div>
      </div>

      {!response
        ? renderEmptyIntelligence("No anomaly scan yet", "Run an analysis and DataLens will surface unusual values and entities here.", "Show unusual patterns in this dataset.")
        : intelligenceAnomalies.length === 0
          ? renderEmptyIntelligence("No anomalies detected", "The latest analysis did not return any anomaly records. That is a healthy signal — you can run another analysis whenever the dataset changes.", "Analyze this dataset and identify unusual patterns.")
          : (
            <div className="space-y-4">
              {intelligenceAnomalies.map((item) => (
                <button
                  key={item.id}
                  onClick={() => setSelectedIntelligenceItem({ type: "Anomaly", item })}
                  className={`w-full text-left rounded-3xl border p-5 transition hover:border-red-500/30 ${cardCls}`}
                >
                  <div className="flex flex-col lg:flex-row lg:items-center gap-5">
                    <div className="w-11 h-11 shrink-0 rounded-xl bg-red-500/10 text-red-400 flex items-center justify-center">△</div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-semibold">{item.entity}</h3>
                        <span className={`px-2.5 py-1 rounded-full border text-[10px] font-semibold uppercase ${severityClasses(item.severity)}`}>{item.severity}</span>
                      </div>
                      <p className="text-sm text-gray-500 mt-1">{item.explanation}</p>
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-3 gap-5 text-left lg:min-w-[340px]">
                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-gray-500">Metric</p>
                        <p className={`text-sm mt-1 ${bodyTextCls}`}>{item.metric || "—"}</p>
                      </div>
                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-gray-500">Deviation</p>
                        <p className={`text-sm mt-1 ${darkMode ? "text-red-300" : "text-red-600"}`}>{item.deviation != null ? `${Number(item.deviation).toFixed(1)}%` : "—"}</p>
                      </div>
                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-gray-500">Z-score</p>
                        <p className={`text-sm mt-1 ${bodyTextCls}`}>{item.zScore != null ? Number(item.zScore).toFixed(2) : "—"}</p>
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}

      {intelligenceRootCauses.length > 0 && (
        <div className={`rounded-3xl border p-6 ${cardCls}`}>
          <p className="text-xs font-semibold uppercase tracking-wider text-amber-500">ROOT CAUSE ANALYSIS</p>
          <div className="space-y-3 mt-4">
            {intelligenceRootCauses.map((cause, index) => (
              <div key={index} className={`flex gap-3 text-sm leading-6 ${mutedTextCls}`}>
                <span className="text-amber-500">•</span>
                <span>{String(cause)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );

  const renderForecastsPage = () => {
    const table = response?.table;
    const tableHeaders = Array.isArray(table?.headers) ? table.headers : [];
    const tableRows = Array.isArray(table?.rows) ? table.rows : [];

    // Forecast detection: explicit backend flag first, then the question text, then headers.
    // (Previously any numeric cell counted, which flagged ordinary results as forecasts.)
    const isForecastResponse =
      response?.intent === "forecast" ||
      response?.is_forecast === true ||
      /forecast|predict|projection|next \d+ (days?|weeks?|months?|years?|quarters?)/i.test(String(response?.question ?? "")) ||
      tableHeaders.some((h) => /forecast|predicted|projected/i.test(String(h)));

    return (
      <div className="space-y-6">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-cyan-500">INTELLIGENCE</p>
            <h1 className="text-3xl font-bold mt-2">Forecasts</h1>
            <p className="text-sm text-gray-500 mt-1">Explore forward-looking estimates generated directly from your historical data.</p>
          </div>
          {response && isForecastResponse && (
            <span className={`px-4 py-2 rounded-xl border border-cyan-500/20 bg-cyan-500/10 text-xs ${darkMode ? "text-cyan-300" : "text-cyan-700"}`}>
              Forecast available
            </span>
          )}
        </div>

        {!response || !isForecastResponse
          ? renderEmptyIntelligence("No forecast available", "Ask DataLens for a future projection. Forecast requests use the dedicated Forecast Agent workflow.", "Forecast sales for the next 6 months.")
          : (
            <>
              <div className={`rounded-3xl border p-6 ${cardCls}`}>
                <div className="flex items-center justify-between mb-6">
                  <div>
                    <h2 className="text-xl font-bold">Forecast Trend</h2>
                    <p className="text-xs text-gray-500 mt-1">{response.question}</p>
                  </div>
                  <span className="text-xs text-gray-500">Forecast Agent</span>
                </div>
                {response?.chart_data?.labels?.length > 0 ? (
                  <Charts chartData={response.chart_data} />
                ) : (
                  <p className="text-sm text-gray-500">No forecast chart was returned.</p>
                )}
              </div>

              {response.answer && (
                <div className={`rounded-3xl border p-6 ${cardCls}`}>
                  <p className="text-xs font-semibold uppercase tracking-wider text-cyan-500">FORECAST SUMMARY</p>
                  <p className={`text-sm leading-7 mt-3 whitespace-pre-line ${mutedTextCls}`}>
                    {String(response.answer).replace(/\n\s*\n/g, "\n")}
                  </p>
                </div>
              )}

              {tableHeaders.length > 0 && tableRows.length > 0 && (
                <div className={`rounded-3xl border p-6 overflow-x-auto ${cardCls}`}>
                  <div className="flex items-center justify-between mb-5">
                    <h2 className="text-xl font-bold">Forecast Values</h2>
                    <span className="text-xs text-gray-500">{tableRows.length} periods</span>
                  </div>
                  <table className="w-full text-sm">
                    <thead>
                      <tr className={`border-b text-left text-gray-500 ${dividerCls}`}>
                        {tableHeaders.map((h) => (
                          <th key={h} className="py-3 pr-6">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {tableRows.map((row, index) => {
                        const values = toRowArray(row);
                        return (
                          <tr key={index} className={`border-b ${rowDividerCls}`}>
                            <td className={`py-3 pr-6 ${bodyTextCls}`}>{formatCell(values[0])}</td>
                            <td className={`py-3 pr-6 font-semibold ${darkMode ? "text-cyan-300" : "text-cyan-700"}`}>{formatCell(values[1])}</td>
                            {values.slice(2).map((v, i) => (
                              <td key={i} className={`py-3 pr-6 ${mutedTextCls}`}>{formatCell(v)}</td>
                            ))}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
      </div>
    );
  };

  // ───────────────── PAGE RENDER ─────────────────

  const renderPage = () => {
    switch (activePage) {
      case "Insights":
        return renderInsightsPage();

      case "Anomalies":
        return renderAnomaliesPage();

      case "Forecasts":
        return renderForecastsPage();

      case "Datasets":
        return (
          <Datasets
            datasets={filteredDatasets}
            activeDataset={datasetId}
            setActiveDataset={setDatasetId}
            deleteDataset={deleteDataset}
            renameDataset={renameDataset}
            // Delete is backed by DELETE /api/dataset/{id}. Rename has no backend
            // endpoint yet, so Datasets.jsx must hide/disable it when false.
            canDeleteDataset={DATASET_DELETE_ENABLED}
            canRenameDataset={false}
            darkMode={darkMode}
            fetchDatasetPreview={fetchDatasetPreview}
          />
        );

      case "History":
        return <History
            history={historyItems}
            reopenHistory={reopenHistory}
            isDatasetAvailable={isDatasetAvailable}
            darkMode={darkMode}
          />;

      case "Reports":
        return (
          <Reports
            reports={reports}
            openReport={openReport}
            deleteReport={deleteReport}
            isDatasetAvailable={isDatasetAvailable}
            darkMode={darkMode}
          />
        );

      case "Settings":
        return <Settings darkMode={darkMode} setDarkMode={setDarkMode} />;

      default:
        return (
          <>
            {/* HEADER */}
            <div className="mb-10">
              <h1 className="text-4xl font-bold mb-2">Business Intelligence Workspace</h1>
              <p className="text-gray-500">
                Monitor performance, ask DataLens AI questions, and turn data into decisions.
              </p>
            </div>

            {/* SEARCH */}
            <div className="mb-6">
              <input
                type="text"
                placeholder="Search datasets..."
                value={datasetSearch}
                onChange={(e) => setDatasetSearch(e.target.value)}
                className={`w-full lg:w-96 border rounded-2xl px-5 py-4 ${
                  darkMode ? "bg-[#111827] border-white/10 text-white" : "bg-white border-gray-300 text-black"
                }`}
              />
            </div>

            {/* UPLOAD */}
            <div className="mb-8">
              <UploadZone onFileUpload={uploadFile} />
              {uploading && <p className="text-sm text-indigo-400 mt-3">Uploading dataset…</p>}
            </div>

            {/* QUERY */}
            <div className={`border rounded-3xl p-6 mb-8 ${cardCls}`}>
              <div className="flex flex-col lg:flex-row gap-4">
                <input
                  type="text"
                  placeholder="Ask anything about your data..."
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && !loading && runQuery()}
                  className={`flex-1 border rounded-2xl px-5 py-4 ${
                    darkMode ? "bg-[#1F2937] border-white/10 text-white" : "bg-gray-100 border-gray-300 text-black"
                  }`}
                />
                <button
                  onClick={runQuery}
                  disabled={loading}
                  className="bg-indigo-500 hover:bg-indigo-600 text-white transition px-8 py-4 rounded-2xl disabled:opacity-50"
                >
                  {loading ? "Thinking..." : "Analyze"}
                </button>
              </div>

              {/* SAMPLE QUERIES */}
              <div className="flex flex-wrap gap-3 mt-5">
                {sampleQueries.map((query) => (
                  <button
                    key={query}
                    onClick={() => setQuestion(query)}
                    className={`px-4 py-2 rounded-xl text-sm ${
                      darkMode ? "bg-white/5 hover:bg-white/10" : "bg-gray-100 hover:bg-gray-200 text-gray-700"
                    }`}
                  >
                    {query}
                  </button>
                ))}
              </div>
            </div>

            {/* ACTIVE DATASETS */}
            {datasetId && (
              <div className="mb-8">
                <div className={`mb-4 ${darkMode ? "text-green-400" : "text-green-700"}`}>
                  Active Dataset: {datasets.find((d) => d.id === datasetId)?.name || datasetId}
                </div>

                <div className="flex gap-3 flex-wrap">
                  {filteredDatasets.map((ds) => (
                    <div
                      key={ds.id}
                      className={`flex items-center gap-2 px-4 py-2 rounded-xl border transition ${
                        datasetId === ds.id
                          ? "bg-indigo-600 border-indigo-500 text-white"
                          : darkMode
                            ? "bg-slate-800 border-slate-700"
                            : "bg-white border-gray-300 text-gray-800"
                      }`}
                    >
                      <button onClick={() => setDatasetId(ds.id)}>{ds.name}</button>
                      {DATASET_DELETE_ENABLED && (
                        <button
                          onClick={() => deleteDataset(ds.id)}
                          disabled={deletingId === ds.id}
                          className="text-red-400 hover:text-red-500 text-xs font-bold disabled:opacity-40"
                          title="Delete dataset"
                          aria-label={`Delete ${ds.name}`}
                        >
                          {deletingId === ds.id ? "…" : "✕"}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* RESPONSE */}
            {response && (
              <div className="space-y-8">
                {/* KPI CARDS */}
                {renderKpiCards()}

                {/* SUMMARY */}
                <div className={`border rounded-3xl p-6 ${cardCls}`}>
                  <div className="flex items-center justify-between mb-6">
                    <div>
                      <h2 className="text-2xl font-bold">AI Summary</h2>
                      <p className="text-sm text-gray-500 mt-1">AI-generated analysis of your query</p>
                    </div>
                    <div className="px-3 py-1.5 rounded-full bg-indigo-500/10 border border-indigo-500/20">
                      <span className="text-xs font-medium text-indigo-400">AI Analysis</span>
                    </div>
                  </div>

                  {renderAISummary(response.answer)}
                </div>

                {/* ROOT CAUSES, BUSINESS IMPACT & RECOMMENDATIONS */}
                {(intelligenceRootCauses.length > 0 ||
                  intelligenceRecommendations.length > 0 ||
                  intelligenceAnomalies.length > 0) && (
                  <div className="space-y-5">
                    {intelligenceRootCauses.length > 0 && (
                      <section className={`rounded-3xl border p-6 ${cardCls}`}>
                        <div className="flex items-center justify-between gap-3 mb-5">
                          <div>
                            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-amber-500">
                              BUSINESS IMPACT
                            </p>
                            <h2 className="text-xl font-bold mt-1">Root Cause Analysis</h2>
                            <p className="text-xs text-gray-500 mt-1">
                              Findings grounded in the uploaded dataset
                            </p>
                          </div>
                          <span className="text-xs rounded-full px-3 py-1 bg-amber-500/10 text-amber-500">
                            {intelligenceRootCauses.length} findings
                          </span>
                        </div>
                        <div className="space-y-3">
                          {intelligenceRootCauses.map((cause, index) => (
                            <div
                              key={`root-cause-${index}`}
                              className={`flex gap-3 rounded-xl p-4 ${subtleBoxCls}`}
                            >
                              <span className="text-amber-500 font-bold">{index + 1}.</span>
                              <p className={`text-sm leading-6 ${bodyTextCls}`}>{String(cause)}</p>
                            </div>
                          ))}
                        </div>
                      </section>
                    )}

                    {intelligenceRecommendations.length > 0 && (
                      <section className={`rounded-3xl border p-6 ${cardCls}`}>
                        <div className="flex items-center justify-between gap-3 mb-5">
                          <div>
                            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-emerald-500">
                              ACTION PLAN
                            </p>
                            <h2 className="text-xl font-bold mt-1">Recommended Actions</h2>
                            <p className="text-xs text-gray-500 mt-1">
                              Suggested next steps based on the analysis
                            </p>
                          </div>
                          <span className="text-xs rounded-full px-3 py-1 bg-emerald-500/10 text-emerald-500">
                            {intelligenceRecommendations.length} actions
                          </span>
                        </div>
                        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
                          {intelligenceRecommendations.map((item, index) => (
                            <div
                              key={`recommendation-${index}`}
                              className={`flex gap-3 rounded-xl border p-4 ${
                                darkMode
                                  ? "border-emerald-500/15 bg-emerald-500/[0.035]"
                                  : "border-emerald-200 bg-emerald-50/70"
                              }`}
                            >
                              <span className="w-7 h-7 shrink-0 rounded-lg bg-emerald-500/10 text-emerald-500 flex items-center justify-center text-xs font-bold">
                                {index + 1}
                              </span>
                              <p className={`text-sm leading-6 ${bodyTextCls}`}>{String(item)}</p>
                            </div>
                          ))}
                        </div>
                      </section>
                    )}

                    {intelligenceAnomalies.length > 0 && (
                      <section className={`rounded-3xl border p-6 ${cardCls}`}>
                        <div className="flex items-center justify-between gap-3 mb-5">
                          <div>
                            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-red-400">
                              RISK SIGNALS
                            </p>
                            <h2 className="text-xl font-bold mt-1">Anomaly Findings</h2>
                          </div>
                          <span className="text-xs rounded-full px-3 py-1 bg-red-500/10 text-red-400">
                            {intelligenceAnomalies.length} detected
                          </span>
                        </div>
                        <div className="space-y-3">
                          {intelligenceAnomalies.slice(0, 5).map((item) => (
                            <div key={item.id} className={`rounded-xl p-4 ${subtleBoxCls}`}>
                              <div className="flex flex-wrap items-center gap-2">
                                <p className={`font-semibold text-sm ${bodyTextCls}`}>{item.entity}</p>
                                <span className={`px-2 py-0.5 rounded-full border text-[10px] uppercase ${severityClasses(item.severity)}`}>
                                  {item.severity}
                                </span>
                              </div>
                              <p className="text-sm text-gray-500 leading-6 mt-1">{item.explanation}</p>
                            </div>
                          ))}
                        </div>
                      </section>
                    )}
                  </div>
                )}

                {/* CHARTS */}
                {(() => {
                  const returnedCharts = Array.isArray(response?.charts)
                    ? response.charts.filter(
                        (chart) =>
                          Array.isArray(chart?.labels) &&
                          chart.labels.length > 0
                      )
                    : [];

                  // Backward compatibility with responses that only contain chart_data.
                  const chartItems =
                    returnedCharts.length > 0
                      ? returnedCharts
                      : response?.chart_data?.labels?.length > 0
                        ? [response.chart_data]
                        : [];

                  if (chartItems.length === 0) return null;

                  return (
                    <div
                      ref={chartRef}
                      className={`border rounded-3xl p-5 md:p-6 ${cardCls}`}
                    >
                      <div className="flex items-center justify-between gap-3 mb-5">
                        <div>
                          <h2 className="text-xl md:text-2xl font-bold">
                            Analytics Visualizations
                          </h2>
                          <p className="text-xs text-gray-500 mt-1">
                            {chartItems.length} relevant visualization
                            {chartItems.length === 1 ? "" : "s"} generated
                            from this query
                          </p>
                        </div>
                        <ChartDownloader chartRef={chartRef} />
                      </div>

                      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                        {chartItems.map((chart, index) => {
                          const chartTitle =
                            chart.title ||
                            chart.chart_title ||
                            chart.name ||
                            chart.metric ||
                            chart.dataset_label ||
                            (index === 0
                              ? "Primary Analysis"
                              : `Supporting Analysis ${index}`);

                          return (
                            <section
                              key={`${chartTitle}-${index}`}
                              className={`min-w-0 rounded-2xl border p-3 md:p-4 ${
                                darkMode
                                  ? "border-white/[0.07] bg-white/[0.02]"
                                  : "border-gray-200 bg-gray-50/70"
                              }`}
                            >
                              <div className="mb-2">
                                <h3
                                  className={`text-sm font-semibold ${
                                    darkMode ? "text-gray-100" : "text-gray-800"
                                  }`}
                                >
                                  {chartTitle}
                                </h3>
                                {chart.subtitle && (
                                  <p className="text-xs text-gray-500 mt-1">
                                    {chart.subtitle}
                                  </p>
                                )}
                              </div>
                              <Charts chartData={chart} />
                            </section>
                          );
                        })}
                      </div>
                    </div>
                  );
                })()}

                {/* SQL */}
                <div className={`border rounded-3xl p-6 ${cardCls}`}>
                  <h2 className="text-xl font-bold mb-4">Generated SQL</h2>
                  <pre
                    className={`p-4 rounded-2xl overflow-x-auto text-sm font-mono ${
                      darkMode ? "bg-black/30 text-green-400" : "bg-gray-100 text-black border border-gray-300"
                    }`}
                  >
                    {response.sql}
                  </pre>
                </div>

                {/* ACTIONS */}
                <div className="flex gap-4 justify-end flex-wrap">
                  {response.report_available && response.report_filename && (
                    <button
                      onClick={downloadReport}
                      className="bg-red-500 hover:bg-red-600 text-white transition px-5 py-3 rounded-2xl font-medium"
                    >
                      Download PDF Report
                    </button>
                  )}

                  <button
                    onClick={saveReport}
                    className="bg-indigo-500 hover:bg-indigo-600 text-white px-5 py-3 rounded-2xl"
                  >
                    Save Report
                  </button>

                  <button
                    onClick={exportExcel}
                    className="bg-green-500 hover:bg-green-600 text-white px-5 py-3 rounded-2xl"
                  >
                    Export Excel
                  </button>
                </div>

                {/* TABLE */}
                {response.table?.headers && response.table?.rows && (
                  <div className={`border rounded-3xl p-6 overflow-x-auto ${cardCls}`}>
                    <h2 className="text-xl font-bold mb-4">Query Results</h2>

                    <table className="w-full">
                      <thead>
                        <tr className={`border-b text-left text-sm ${dividerCls} ${mutedTextCls}`}>
                          {response.table.headers.map((col) => (
                            <th key={col} className="py-4 pr-6">{col}</th>
                          ))}
                        </tr>
                      </thead>

                      <tbody>
                        {response.table.rows.map((row, idx) => (
                          <tr key={idx} className={`border-b ${rowDividerCls}`}>
                            {toRowArray(row).map((cell, index) => (
                              <td key={index} className="py-4 pr-6">{formatCell(cell)}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </>
        );
    }
  };

  // ───────────────── NAV ─────────────────

  const navItem = (label, target, icon) => (
    <button
      key={label}
      onClick={() => {
        setActiveSection(label);
        setActivePage(target);
      }}
      className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm transition-all ${
        activeSection === label
          ? "bg-indigo-500/15 text-indigo-400 border border-indigo-500/20"
          : darkMode
            ? "text-gray-400 hover:text-white hover:bg-white/[0.04]"
            : "text-gray-600 hover:text-gray-900 hover:bg-gray-100"
      }`}
    >
      <span className="w-5 text-center text-base">{icon}</span>
      <span>{label}</span>
    </button>
  );

  // ───────────────── MAIN RETURN ─────────────────

  return (
    <div
      className={`min-h-screen flex transition-all duration-300 ${
        darkMode ? "bg-[#080B12] text-white" : "bg-[#F4F6FA] text-gray-900"
      }`}
    >
      {/* BUSINESS SIDEBAR */}
      <aside
        className={`hidden lg:flex fixed inset-y-0 left-0 z-40 w-[250px] flex-col border-r ${
          darkMode ? "bg-[#0D111A] border-white/[0.07]" : "bg-white border-gray-200"
        }`}
      >
        <div className={`px-6 py-6 border-b ${darkMode ? "border-white/[0.06]" : "border-gray-200"}`}>
          <button
            type="button"
            aria-label="Scroll to top"
            title="Back to top"
            onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
            className="w-full flex items-center gap-3 text-left rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          >
            <span className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center shadow-lg shadow-indigo-500/20">
              <span className="font-black text-white">D</span>
            </span>
            <span>
              <span role="heading" aria-level="1" className="block font-bold tracking-tight">DataLens AI</span>
              <span className="block text-[10px] uppercase tracking-[0.18em] text-gray-500">Business Intelligence</span>
            </span>
          </button>
        </div>

        <div className="flex-1 px-4 py-5 space-y-6 overflow-y-auto">
          <div>
            <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-gray-500">Overview</p>
            {navItem("Overview", "Dashboard", "⌂")}
            <button
              onClick={() => setAskOpen(true)}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm transition-all ${
                darkMode
                  ? "text-gray-400 hover:text-white hover:bg-white/[0.04]"
                  : "text-gray-600 hover:text-gray-900 hover:bg-gray-100"
              }`}
            >
              <span className="w-5 text-center">✦</span>
              <span>Ask AI</span>
              <span className="ml-auto text-[9px] px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-400">AI</span>
            </button>
          </div>

          <div>
            <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-gray-500">Analyze</p>
            {navItem("Explore Data", "Dashboard", "⌕")}
            {navItem("Datasets", "Datasets", "▦")}
            {navItem("History", "History", "◷")}
          </div>

          <div>
            <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-gray-500">Intelligence</p>
            {navItem("Insights", "Insights", "✧")}
            {navItem("Anomalies", "Anomalies", "△")}
            {navItem("Forecasts", "Forecasts", "⌁")}
          </div>

          <div>
            <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-gray-500">Output</p>
            {navItem("Reports", "Reports", "▤")}
            {/* Exports lives with saved reports until it gets its own page */}
            {navItem("Exports", "Reports", "⇩")}
          </div>

          <div>
            <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-gray-500">System</p>
            {navItem("Settings", "Settings", "⚙")}
          </div>
        </div>

        <div className={`m-4 p-4 rounded-2xl border ${darkMode ? "bg-white/[0.025] border-white/[0.07]" : "bg-gray-50 border-gray-200"}`}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-medium">Dataset</span>
            <span className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,.7)]" />
          </div>
          <p className="text-xs text-gray-500 truncate">
            {datasets.find((d) => d.id === datasetId)?.name || "No dataset selected"}
          </p>
          <p className="text-[10px] text-gray-500 mt-1">
            {datasets.length} connected dataset{datasets.length === 1 ? "" : "s"}
          </p>
        </div>
      </aside>

      {/* MAIN WORKSPACE */}
      <div className="flex-1 lg:ml-[250px] min-w-0">
        <header
          className={`sticky top-0 z-30 h-[72px] px-5 lg:px-8 flex items-center justify-between border-b backdrop-blur-xl ${
            darkMode ? "bg-[#080B12]/85 border-white/[0.07]" : "bg-white/90 border-gray-200"
          }`}
        >
          <div className="flex items-center gap-3 min-w-0">
            <div className="lg:hidden w-9 h-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center font-bold">D</div>
            <div className="relative w-full max-w-[520px] hidden sm:block">
              <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500">⌕</span>
              <input
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search datasets..."
                className={`w-full h-10 pl-10 pr-4 rounded-xl border text-sm outline-none transition ${
                  darkMode
                    ? "bg-white/[0.035] border-white/[0.08] text-white placeholder:text-gray-600 focus:border-indigo-500/40"
                    : "bg-gray-50 border-gray-200 focus:bg-white focus:border-indigo-400"
                }`}
              />
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-4">
            <ThemeToggle darkMode={darkMode} setDarkMode={setDarkMode} />
            <button
              className={`relative w-10 h-10 rounded-xl flex items-center justify-center ${
                darkMode ? "hover:bg-white/[0.05]" : "hover:bg-gray-100"
              }`}
              aria-label="Notifications"
            >
              <span>♧</span>
              {response && <span className="absolute top-2 right-2 w-1.5 h-1.5 rounded-full bg-indigo-400" />}
            </button>
            <div className={`hidden sm:flex items-center gap-3 pl-3 border-l ${darkMode ? "border-white/[0.08]" : "border-gray-200"}`}>
              <div className="w-9 h-9 rounded-full bg-gradient-to-br from-indigo-500 to-purple-500 text-white flex items-center justify-center text-sm font-bold">
                {userName.charAt(0).toUpperCase()}
              </div>
              <div className="hidden xl:block">
                <p className="text-sm font-medium">{userName}</p>
                <p className="text-[10px] text-gray-500">{userRole}</p>
              </div>
            </div>
          </div>
        </header>

        <main className="p-5 lg:p-8 xl:p-10 max-w-[1600px] mx-auto">
          {/* BUSINESS CONTEXT STRIP */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-5 mb-7">
            <div>
              <p className="text-xs font-medium text-indigo-400 mb-1">BUSINESS INTELLIGENCE</p>
              <h2 className="text-2xl lg:text-3xl font-bold tracking-tight">
                {getGreeting()}, {userName}
              </h2>
              <p className="text-sm text-gray-500 mt-1">Understand performance, uncover risks, and ask your data anything.</p>
            </div>
            <button
              onClick={() => setAskOpen(true)}
              className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold shadow-lg shadow-indigo-600/20 transition"
            >
              <span>✦</span> Ask DataLens AI
            </button>
          </div>

          {/* SAVED RESULT WITHOUT ITS DATASET */}
          {showStaleBanner && (
            <div
              role="status"
              className={`mb-6 rounded-2xl border p-4 text-sm leading-6 ${
                darkMode
                  ? "bg-amber-500/10 border-amber-500/20 text-amber-300"
                  : "bg-amber-50 border-amber-200 text-amber-800"
              }`}
            >
              {datasetsError
                ? "The dataset list could not be loaded from the backend, so the dataset behind this result cannot be confirmed. You are viewing a saved result."
                : `The dataset used for this result${
                    responseDatasetId ? ` (${responseDatasetId})` : ""
                  } is no longer available. You are viewing a saved result; select another dataset to run new queries.`}
            </div>
          )}

          {/* WORKING CONTENT */}
          {renderPage()}
        </main>
      </div>

      {/* INTELLIGENCE DETAIL MODAL */}
      {selectedIntelligenceItem && (
        <div
          className="fixed inset-0 z-[110] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
          onMouseDown={() => setSelectedIntelligenceItem(null)}
        >
          <div
            onMouseDown={(e) => e.stopPropagation()}
            className={`w-full max-w-xl rounded-3xl border shadow-2xl overflow-hidden ${
              darkMode ? "bg-[#10151F] border-white/10" : "bg-white border-gray-200"
            }`}
          >
            <div className={`p-6 border-b flex items-start justify-between ${darkMode ? "border-white/[0.07]" : "border-gray-200"}`}>
              <div>
                <p className="text-[10px] uppercase tracking-[0.18em] text-indigo-400">{selectedIntelligenceItem.type}</p>
                <h3 className="text-xl font-bold mt-2">
                  {selectedIntelligenceItem.type === "Anomaly"
                    ? selectedIntelligenceItem.item.entity
                    : selectedIntelligenceItem.item.title}
                </h3>
              </div>
              <button
                onClick={() => setSelectedIntelligenceItem(null)}
                className={`text-xl ${darkMode ? "text-gray-500 hover:text-white" : "text-gray-400 hover:text-gray-900"}`}
                aria-label="Close"
              >
                ×
              </button>
            </div>
            <div className="p-6 space-y-5">
              <div className={`rounded-2xl border p-4 ${severityClasses(selectedIntelligenceItem.item.severity)}`}>
                <p className="text-xs font-semibold uppercase tracking-wider">Severity</p>
                <p className="font-semibold mt-1 capitalize">{selectedIntelligenceItem.item.severity}</p>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wider text-gray-500">Explanation</p>
                <p className={`text-sm leading-7 mt-2 ${mutedTextCls}`}>
                  {selectedIntelligenceItem.type === "Anomaly"
                    ? selectedIntelligenceItem.item.explanation
                    : selectedIntelligenceItem.item.message}
                </p>
              </div>
              {selectedIntelligenceItem.type === "Anomaly" && (
                <div className="grid grid-cols-3 gap-3">
                  <div className={`rounded-2xl p-4 ${subtleBoxCls}`}>
                    <p className="text-[10px] text-gray-500 uppercase">Metric</p>
                    <p className={`text-sm mt-1 ${bodyTextCls}`}>{selectedIntelligenceItem.item.metric || "—"}</p>
                  </div>
                  <div className={`rounded-2xl p-4 ${subtleBoxCls}`}>
                    <p className="text-[10px] text-gray-500 uppercase">Deviation</p>
                    <p className={`text-sm mt-1 ${darkMode ? "text-red-300" : "text-red-600"}`}>
                      {selectedIntelligenceItem.item.deviation != null ? `${Number(selectedIntelligenceItem.item.deviation).toFixed(1)}%` : "—"}
                    </p>
                  </div>
                  <div className={`rounded-2xl p-4 ${subtleBoxCls}`}>
                    <p className="text-[10px] text-gray-500 uppercase">Z-score</p>
                    <p className={`text-sm mt-1 ${bodyTextCls}`}>
                      {selectedIntelligenceItem.item.zScore != null ? Number(selectedIntelligenceItem.item.zScore).toFixed(2) : "—"}
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* AI COPILOT MODAL */}
      {askOpen && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
          onMouseDown={() => setAskOpen(false)}
        >
          <div
            onMouseDown={(e) => e.stopPropagation()}
            className={`w-full max-w-2xl rounded-3xl border shadow-2xl overflow-hidden ${
              darkMode ? "bg-[#10151F] border-white/10" : "bg-white border-gray-200"
            }`}
          >
            <div className={`p-6 border-b flex items-start justify-between ${darkMode ? "border-white/[0.07]" : "border-gray-200"}`}>
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <span className="w-8 h-8 rounded-lg bg-indigo-500/15 text-indigo-400 flex items-center justify-center">✦</span>
                  <span className="text-xs font-semibold uppercase tracking-wider text-indigo-400">AI Copilot</span>
                </div>
                <h3 className="text-xl font-bold">Ask DataLens AI</h3>
                <p className="text-sm text-gray-500 mt-1">Ask a business question in plain English.</p>
              </div>
              <button
                onClick={() => setAskOpen(false)}
                className={`text-xl ${darkMode ? "text-gray-500 hover:text-white" : "text-gray-400 hover:text-gray-900"}`}
                aria-label="Close"
              >
                ×
              </button>
            </div>

            <div className="p-6 space-y-5">
              <div>
                <label className="text-xs font-medium text-gray-500 mb-2 block">DATASET</label>
                <select
                  value={datasetId}
                  onChange={(e) => setDatasetId(e.target.value)}
                  className={`w-full h-11 rounded-xl border px-3 text-sm outline-none ${
                    darkMode ? "bg-[#1F2937] border-white/10 text-white" : "bg-gray-50 border-gray-200"
                  }`}
                >
                  <option value="">Select dataset</option>
                  {datasets.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-medium text-gray-500 mb-2 block">YOUR QUESTION</label>
                <textarea
                  autoFocus
                  rows={4}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="e.g. Which department has the highest employee attrition rate?"
                  className={`w-full rounded-2xl border p-4 text-sm resize-none outline-none ${
                    darkMode
                      ? "bg-white/[0.035] border-white/10 text-white placeholder:text-gray-600 focus:border-indigo-500/40"
                      : "bg-gray-50 border-gray-200 focus:bg-white"
                  }`}
                />
              </div>

              <div>
                <p className="text-xs font-medium text-gray-500 mb-2">SUGGESTED QUESTIONS</p>
                <div className="grid sm:grid-cols-2 gap-2">
                  {[
                    "What is the total sales?",
                    "Show the top 10 customers by profit.",
                    "Which department has the highest employee attrition rate?",
                    "Forecast sales for the next 6 months.",
                  ].map((q) => (
                    <button
                      key={q}
                      onClick={() => setQuestion(q)}
                      className={`text-left text-xs p-3 rounded-xl border transition ${
                        darkMode
                          ? "border-white/[0.07] hover:bg-white/[0.04] text-gray-400 hover:text-white"
                          : "border-gray-200 hover:bg-gray-50 text-gray-600"
                      }`}
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>

              <button
                disabled={loading || !question.trim() || !datasetId}
                onClick={async () => {
                  const ok = await runQuery();
                  // Only close and navigate when the query actually succeeded.
                  if (ok) {
                    setAskOpen(false);
                    setActiveSection("Overview");
                    setActivePage("Dashboard");
                  }
                }}
                className="w-full h-12 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 disabled:cursor-not-allowed text-white text-sm font-semibold transition"
              >
                {loading ? "Analyzing your data..." : "Analyze with DataLens AI →"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* QUERY PROCESSING MODAL (blocks clicks while a query is running) */}
      {loading && (
        <div className="fixed inset-0 z-[120] flex items-center justify-center bg-black/50 backdrop-blur-sm">
          <div className={`px-7 py-6 rounded-2xl border shadow-2xl ${darkMode ? "bg-[#10151F] border-white/10" : "bg-white border-gray-200"}`}>
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-full border-2 border-indigo-400/30 border-t-indigo-400 animate-spin" />
              <div>
                <p className="font-semibold">DataLens is analyzing...</p>
                <p className="text-xs text-gray-500 mt-1">Understanding schema, query intent and business insights</p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
