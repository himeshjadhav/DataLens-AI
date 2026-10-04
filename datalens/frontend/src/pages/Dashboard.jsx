// Dashboard.jsx

import { useState, useEffect, useRef } from "react";
import axios from "axios";

import Charts from "../components/Charts";
import Sidebar from "../components/Sidebar";
import UploadZone from "../components/UploadZone";
import ChartDownloader from "../components/ChartDownloader";
import ThemeToggle from "../components/ThemeToggle";

import Datasets from "./Datasets";
import History from "./History";
import Reports from "./Reports";
import Settings from "./Settings";

import * as XLSX from "xlsx";
import { saveAs } from "file-saver";

export default function Dashboard({ darkMode, setDarkMode }) {
  const API_BASE = "http://127.0.0.1:8000";

  const chartRef = useRef(null);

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

  // ───────────────── LOAD STORAGE ─────────────────

  useEffect(() => {
    const savedDatasets = localStorage.getItem("datalens_datasets");
    if (savedDatasets) {
      const parsed = JSON.parse(savedDatasets);
      setDatasets(parsed);
      if (parsed.length > 0) {
        setDatasetId(parsed[0].id);
      }
    }

    const savedHistory = localStorage.getItem("datalens_history");
    if (savedHistory) {
      setHistoryItems(JSON.parse(savedHistory));
    }

    const savedReports = localStorage.getItem("savedReports");
    if (savedReports) {
      setReports(JSON.parse(savedReports));
    }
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

      const newDataset = {
        id: res.data.dataset_id,
        name: res.data.name,
        rows: res.data.rows,
        columns: res.data.columns,
      };

      const updated = [...datasets, newDataset];
      setDatasets(updated);
      setDatasetId(newDataset.id);
      localStorage.setItem("datalens_datasets", JSON.stringify(updated));
      alert(`Dataset uploaded: ${newDataset.id}`);
    } catch (err) {
      console.error(err);
      alert("Upload failed");
    } finally {
      setUploading(false);
    }
  };

  // ───────────────── DELETE DATASET ─────────────────

  const deleteDataset = (id) => {
    const updated = datasets.filter((d) => d.id !== id);
    setDatasets(updated);
    localStorage.setItem("datalens_datasets", JSON.stringify(updated));

    if (datasetId === id) {
      if (updated.length > 0) {
        setDatasetId(updated[0].id);
      } else {
        setDatasetId("");
        setResponse(null);
      }
    }
  };

  // ───────────────── RENAME DATASET ─────────────────

  const renameDataset = (id, newName) => {
    const updated = datasets.map((d) =>
      d.id === id ? { ...d, name: newName } : d
    );
    setDatasets(updated);
    localStorage.setItem("datalens_datasets", JSON.stringify(updated));
  };

  // ───────────────── RUN QUERY ─────────────────

  const runQuery = async () => {
    if (!question || !datasetId) {
      alert("Upload dataset first");
      return;
    }

    try {
      setLoading(true);

      const res = await axios.post(`${API_BASE}/api/query/run`, {
        question,
        dataset_id: datasetId,
      });

      console.log(res.data);
      setResponse(res.data);

      const historyItem = {
        ...res.data,
        dataset_id: datasetId,
        created_at: new Date().toISOString(),
      };

      const updatedHistory = [historyItem, ...historyItems];
      setHistoryItems(updatedHistory);
      localStorage.setItem("datalens_history", JSON.stringify(updatedHistory));
    } catch (err) {
      console.error(err);
      alert("Query failed");
    } finally {
      setLoading(false);
    }
  };

  // ───────────────── HISTORY ─────────────────

  const reopenHistory = (item) => {
    setQuestion(item.question);
    setDatasetId(item.dataset_id);
    setResponse(item);
    setActivePage("Dashboard");
  };

  // ───────────────── SAVE REPORT ─────────────────

  const saveReport = () => {
    if (!response) return;

    const report = {
      ...response,
      id: Date.now(),
      dataset_id: datasetId,
      created_at: new Date().toISOString(),
    };

    const updatedReports = [report, ...reports];
    setReports(updatedReports);
    localStorage.setItem("savedReports", JSON.stringify(updatedReports));
    alert("Report saved");
  };

  // ───────────────── OPEN REPORT ─────────────────

  const openReport = (report) => {
    setResponse(report);
    setQuestion(report.question);
    setDatasetId(report.dataset_id);
    setActivePage("Dashboard");
  };

  // ───────────────── DELETE REPORT ─────────────────

  const deleteReport = (queryId) => {
    const updated = reports.filter((r) => r.query_id !== queryId);
    setReports(updated);
    localStorage.setItem("savedReports", JSON.stringify(updated));
  };

  // ───────────────── DOWNLOAD PDF REPORT ─────────────────

  const downloadReport = async () => {
    if (!response?.report_available || !response?.report_filename) {
      alert("PDF report is not available for this analysis.");
      return;
    }

    try {
      const reportUrl = `${API_BASE}/api/reports/${encodeURIComponent(
        response.report_filename
      )}`;

      const res = await axios.get(reportUrl, {
        responseType: "blob",
      });

      saveAs(res.data, response.report_filename);
    } catch (err) {
      console.error("PDF download failed:", err);
      alert("Unable to download the PDF report.");
    }
  };

  // ───────────────── EXPORT EXCEL ─────────────────

  const exportExcel = () => {
    if (!response?.table) return;

    const worksheet = XLSX.utils.aoa_to_sheet([
      response.table.headers,
      ...response.table.rows,
    ]);

    const workbook = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(workbook, worksheet, "Results");

    const excelBuffer = XLSX.write(workbook, {
      bookType: "xlsx",
      type: "array",
    });

    const fileData = new Blob([excelBuffer], {
      type: "application/octet-stream",
    });

    saveAs(fileData, "analysis.xlsx");
  };

  // ───────────────── FILTER DATASETS ─────────────────

  const filteredDatasets = datasets.filter((d) => {
    const name = (d.name || "").toLowerCase();
    const id = (d.id || "").toLowerCase();
    const search = datasetSearch.toLowerCase();
    return name.includes(search) || id.includes(search);
  });

  // ───────────────── SAMPLE QUERIES ─────────────────

  const sampleQueries = [
    "Top 5 products by revenue",
    "Monthly sales trend",
    "Compare revenue by region",
    "Revenue share by category",
    "Highest profit products",
  ];

  // ───────────────── PAGE RENDER ─────────────────

  const renderPage = () => {
    switch (activePage) {
      case "Datasets":
        return (
          <Datasets
            datasets={filteredDatasets}
            activeDataset={datasetId}
            setActiveDataset={setDatasetId}
            deleteDataset={deleteDataset}
            renameDataset={renameDataset}
            darkMode={darkMode}
          />
        );

      case "History":
        return (
          <History
            history={historyItems}
            reopenHistory={reopenHistory}
            darkMode={darkMode}
          />
        );

      case "Reports":
        return (
          <Reports
            reports={reports}
            openReport={openReport}
            deleteReport={deleteReport}
            darkMode={darkMode}
          />
        );

      case "Settings":
        return <Settings darkMode={darkMode} setDarkMode={setDarkMode} />;

      default:
        return (
          <>
            {/* HEADER */}
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 mb-10">
              <div>
                <h1 className="text-4xl font-bold mb-2">
                  Natural Language Analytics
                </h1>
                <p className="text-gray-400">
                  Ask questions about your datasets using AI.
                </p>
              </div>
              <ThemeToggle darkMode={darkMode} setDarkMode={setDarkMode} />
            </div>

            {/* SEARCH */}
            <div className="mb-6">
              <input
                type="text"
                placeholder="Search datasets..."
                value={datasetSearch}
                onChange={(e) => setDatasetSearch(e.target.value)}
                className={`w-full lg:w-96 border rounded-2xl px-5 py-4 ${
                  darkMode
                    ? "bg-[#111827] border-white/10 text-white"
                    : "bg-white border-gray-300 text-black"
                }`}
              />
            </div>

            {/* UPLOAD */}
            <div className="mb-8">
              <UploadZone onFileUpload={uploadFile} />
            </div>

            {/* QUERY */}
            <div
              className={`border border-white/10 rounded-3xl p-6 mb-8 ${
                darkMode
                  ? "bg-[#111827]"
                  : "bg-white shadow-sm border border-gray-200"
              }`}
            >
              <div className="flex flex-col lg:flex-row gap-4">
                <input
                  type="text"
                  placeholder="Ask anything about your data..."
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && runQuery()}
                  className={`flex-1 border rounded-2xl px-5 py-4 ${
                    darkMode
                      ? "bg-[#1F2937] border-white/10 text-white"
                      : "bg-gray-100 border-gray-300 text-black"
                  }`}
                />
                <button
                  onClick={runQuery}
                  disabled={loading}
                  className="bg-indigo-500 hover:bg-indigo-600 transition px-8 py-4 rounded-2xl disabled:opacity-50"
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
                    className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-sm"
                  >
                    {query}
                  </button>
                ))}
              </div>
            </div>

            {/* ACTIVE DATASETS */}
            {datasetId && (
              <div className="mb-8">
                <div className="text-green-400 mb-4">
                  Active Dataset: {datasetId}
                </div>
                <div className="flex gap-3 flex-wrap">
                  {filteredDatasets.map((ds) => (
                    <div
                      key={ds.id}
                      className={`flex items-center gap-2 px-4 py-2 rounded-xl border transition ${
                        datasetId === ds.id
                          ? "bg-indigo-600 border-indigo-500"
                          : "bg-slate-800 border-slate-700"
                      }`}
                    >
                      <button onClick={() => setDatasetId(ds.id)}>
                        {ds.name}
                      </button>
                      <button
                        onClick={() => deleteDataset(ds.id)}
                        className="text-red-300 hover:text-red-500 text-xs font-bold"
                      >
                        ✕
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* RESPONSE */}
            {response && (
              <div className="space-y-8">
                {/* SUMMARY */}
                <div
                  className={`border border-white/10 rounded-3xl p-6 ${
                    darkMode
                      ? "bg-[#111827]"
                      : "bg-white shadow-sm border border-gray-200"
                  }`}
                >
{/* KPI CARDS */}

{
  response?.table?.rows?.length > 0 && (() => {

    const rowValues =
      response.table.rows.map((row) =>

        Array.isArray(row)
          ? row
          : Object.values(row)
      );

    const headers =
      response.table.headers || [];

    /* ───────────────────────────── */
    /* FIND NUMERIC COLUMN */
    /* ───────────────────────────── */

    const numericColumnIndex =
      rowValues[0]?.findIndex(
        (val) =>
          typeof val === "number" ||
          !isNaN(Number(val))
      ) ?? 1;

    /* ───────────────────────────── */
    /* FIND LABEL COLUMN */
    /* ───────────────────────────── */

    const labelColumnIndex =
      numericColumnIndex === 0
        ? 1
        : 0;

    /* ───────────────────────────── */
    /* EXTRACT VALUES */
    /* ───────────────────────────── */

    const numericValues =
      rowValues.map(
        (row) =>
          Number(
            row[numericColumnIndex]
          ) || 0
      );

    const totalValue =
      numericValues.reduce(
        (sum, val) => sum + val,
        0
      );

    const highestValue =
      Math.max(...numericValues);

    const averageValue =
      numericValues.length > 0
        ? totalValue /
          numericValues.length
        : 0;

    const topLabel =
      rowValues?.[0]?.[
        labelColumnIndex
      ] || "N/A";

    /* ───────────────────────────── */
    /* KPI LABELS */
    /* ───────────────────────────── */

    const metricLabel =
      headers[numericColumnIndex] ||
      "Value";

    const categoryLabel =
      headers[labelColumnIndex] ||
      "Category";

    return (

      <div className="
        grid
        grid-cols-1
        md:grid-cols-2
        xl:grid-cols-4
        gap-5
        mb-6
      ">

        {/* CARD 1 */}

        <div className="
          bg-[#111827]
          border border-white/10
          rounded-3xl
          p-6
        ">

          <p className="text-gray-400 text-sm">
            Total {metricLabel}
          </p>

          <h2 className="
            text-3xl
            font-bold
            text-white
            mt-2
          ">
            {totalValue.toLocaleString()}
          </h2>

        </div>

        {/* CARD 2 */}

        <div className="
          bg-[#111827]
          border border-white/10
          rounded-3xl
          p-6
        ">

          <p className="text-gray-400 text-sm">
            Highest {metricLabel}
          </p>

          <h2 className="
            text-3xl
            font-bold
            text-white
            mt-2
          ">
            {highestValue.toLocaleString()}
          </h2>

        </div>

        {/* CARD 3 */}

        <div className="
          bg-[#111827]
          border border-white/10
          rounded-3xl
          p-6
        ">

          <p className="text-gray-400 text-sm">
            Top {categoryLabel}
          </p>

          <h2 className="
            text-xl
            font-bold
            text-white
            mt-2
          ">
            {String(topLabel)}
          </h2>

        </div>

        {/* CARD 4 */}

        <div className="
          bg-[#111827]
          border border-white/10
          rounded-3xl
          p-6
        ">

          <p className="text-gray-400 text-sm">
            Average {metricLabel}
          </p>

          <h2 className="
            text-xl
            font-bold
            text-green-400
            mt-2
          ">
            {averageValue.toFixed(0)}
          </h2>

        </div>

      </div>
    );
  })()
}

                  <h2 className="text-2xl font-bold mb-4">AI Summary</h2>
                  <p className="text-gray-300">{response.answer}</p>
                </div>

                {/* CHART */}
                {response?.chart_data?.labels?.length > 0 && (
                  <div
                    ref={chartRef}
                    className={`border border-white/10 rounded-3xl p-6 ${
                      darkMode
                        ? "bg-[#111827]"
                        : "bg-white shadow-sm border border-gray-200"
                    }`}
                  >
                    <div className="flex items-center justify-between mb-6">
                      <h2 className="text-2xl font-bold">
                        Analytics Visualization
                      </h2>
                      <ChartDownloader chartRef={chartRef} />
                    </div>
                    <Charts chartData={response.chart_data} />
                  </div>
                )}

                {/* SQL */}
                <div
                  className={`border border-white/10 rounded-3xl p-6 ${
                    darkMode
                      ? "bg-[#111827]"
                      : "bg-white shadow-sm border border-gray-200"
                  }`}
                >
                  <h2 className="text-xl font-bold mb-4">Generated SQL</h2>
                  <pre
                    className={`p-4 rounded-2xl overflow-x-auto text-sm font-mono ${
                      darkMode
                        ? "bg-black/30 text-green-400"
                        : "bg-gray-100 text-black border border-gray-300"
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
                      className="bg-red-500 hover:bg-red-600 transition px-5 py-3 rounded-2xl font-medium"
                    >
                      Download PDF Report
                    </button>
                  )}

                  <button
                    onClick={saveReport}
                    className="bg-indigo-500 hover:bg-indigo-600 px-5 py-3 rounded-2xl"
                  >
                    Save Report
                  </button>

                  <button
                    onClick={exportExcel}
                    className="bg-green-500 hover:bg-green-600 px-5 py-3 rounded-2xl"
                  >
                    Export Excel
                  </button>
                </div>

                {/* TABLE */}
                {response.table?.headers && response.table?.rows && (
                  <div
                    className={`border border-white/10 rounded-3xl p-6 overflow-x-auto ${
                      darkMode
                        ? "bg-[#111827]"
                        : "bg-white shadow-sm border border-gray-200"
                    }`}
                  >
                    <h2 className="text-xl font-bold mb-4">Query Results</h2>
                    <table className="w-full">
                      <thead>
                        <tr className="border-b border-white/10 text-left text-gray-400 text-sm">
                          {response.table.headers.map((col) => (
                            <th key={col} className="py-4 pr-6">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {response.table.rows.map((row, idx) => {
                          const rowData = Array.isArray(row)
                            ? row
                            : Object.values(row);
                          return (
                            <tr
                              key={idx}
                              className="border-b border-white/5"
                            >
                              {rowData.map((cell, index) => (
                                <td key={index} className="py-4 pr-6">
                                  {String(cell)}
                                </td>
                              ))}
                            </tr>
                          );
                        })}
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

  // ───────────────── MAIN RETURN ─────────────────

  return (
    <div
      className={`min-h-screen flex transition-all duration-300 ${
        darkMode ? "bg-[#0B0F19] text-white" : "bg-[#F5F7FB] text-black"
      }`}
    >
      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
        darkMode={darkMode}
      />
      <main className="flex-1 p-6 lg:p-10 overflow-y-auto">{renderPage()}</main>
    </div>
  );
}
