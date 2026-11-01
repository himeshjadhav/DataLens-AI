
import { useMemo, useState } from "react";

export default function Datasets({
  datasets = [],
  activeDataset,
  setActiveDataset,
  deleteDataset,
  renameDataset,
  canDeleteDataset = false,
  canRenameDataset = false,
  darkMode,
  fetchDatasetPreview,
}) {
  const [viewingDataset, setViewingDataset] = useState(null);
  const [preview, setPreview] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [previewError, setPreviewError] = useState("");
  const [search, setSearch] = useState("");
  const [datasetSearch, setDatasetSearch] = useState("");

  const theme = {
    card: darkMode
      ? "border-white/10 bg-[#101827] text-slate-100 shadow-[0_12px_35px_rgba(0,0,0,0.18)]"
      : "border-slate-200 bg-white text-slate-900 shadow-sm",

    muted: darkMode ? "text-slate-400" : "text-slate-500",

    input: darkMode
      ? "border-white/10 bg-[#0b1220] text-white placeholder-slate-500"
      : "border-slate-200 bg-white text-slate-900 placeholder-slate-400",

    modal: darkMode
      ? "border-white/10 bg-[#0b1220] text-slate-100"
      : "border-slate-200 bg-white text-slate-900",
  };

  // Filter datasets
  const visibleDatasets = useMemo(() => {
    const query = datasetSearch.trim().toLowerCase();

    if (!query) return datasets;

    return datasets.filter((dataset) =>
      `${dataset.name ?? ""} ${dataset.id ?? ""}`
        .toLowerCase()
        .includes(query)
    );
  }, [datasets, datasetSearch]);

  // Normalize preview columns
  const columns = useMemo(() => {
    if (!Array.isArray(preview?.columns)) return [];

    return preview.columns.map((column) =>
      typeof column === "string"
        ? column
        : column?.name ?? String(column)
    );
  }, [preview]);

  // Filter preview rows
  const filteredRows = useMemo(() => {
    const rows = preview?.rows ?? [];
    const query = search.trim().toLowerCase();

    if (!query) return rows;

    return rows.filter((row) =>
      columns.some((column) =>
        String(row?.[column] ?? "")
          .toLowerCase()
          .includes(query)
      )
    );
  }, [preview, columns, search]);

  // Rename dataset
  const handleRename = (dataset) => {
    if (!canRenameDataset || typeof renameDataset !== "function") {
      return;
    }

    const name = window.prompt(
      "Enter a new dataset name",
      dataset.name ?? ""
    );

    if (name === null) return;

    const trimmed = name.trim();

    if (trimmed && trimmed !== dataset.name) {
      renameDataset(dataset.id, trimmed);
    }
  };

  // Load dataset preview
  const handleViewDataset = async (dataset) => {
    setViewingDataset(dataset);
    setPreview(null);
    setPreviewError("");
    setSearch("");
    setLoadingPreview(true);

    try {
      if (typeof fetchDatasetPreview !== "function") {
        throw new Error(
          "Preview API is not connected. Check Dashboard.jsx."
        );
      }

      const result = await fetchDatasetPreview(dataset.id);

      if (!result || !Array.isArray(result.rows)) {
        throw new Error(
          "The API response does not contain a valid rows array."
        );
      }

      setPreview(result);
    } catch (error) {
      console.error("Dataset preview failed:", error);

      setPreviewError(
        error.response?.data?.detail ||
          error.message ||
          "Unable to load the dataset preview."
      );
    } finally {
      setLoadingPreview(false);
    }
  };

  // Close preview modal
  const closePreview = () => {
    setViewingDataset(null);
    setPreview(null);
    setPreviewError("");
    setSearch("");
  };

  // Format numbers
  const formatNumber = (value) =>
    Number(value ?? 0).toLocaleString();

  return (
    <main className="space-y-7">
      {/* HEADER */}
      <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p
            className={`mb-2 text-xs font-semibold uppercase tracking-[0.22em] ${
              darkMode ? "text-indigo-300" : "text-indigo-600"
            }`}
          >
            Workspace / Data library
          </p>

          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Datasets
          </h1>

          <p
            className={`mt-2 max-w-2xl text-sm sm:text-base ${theme.muted}`}
          >
            Manage your data sources, inspect records, and choose the
            dataset for your next analysis.
          </p>
        </div>

        <div
          className={`flex w-fit items-center gap-2 rounded-full border px-3.5 py-2 text-sm ${
            darkMode
              ? "border-white/10 bg-white/[0.04]"
              : "border-slate-200 bg-slate-50"
          }`}
        >
          <span
            className={`h-2 w-2 rounded-full ${
              datasets.length ? "bg-emerald-400" : "bg-slate-400"
            }`}
          />

          <span className="font-medium">
            {datasets.length}{" "}
            {datasets.length === 1 ? "dataset" : "datasets"}
          </span>
        </div>
      </header>

      {/* DATASET SEARCH */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-md">
          <svg
            className={`pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 ${theme.muted}`}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-4-4" />
          </svg>

          <input
            type="search"
            value={datasetSearch}
            onChange={(event) =>
              setDatasetSearch(event.target.value)
            }
            placeholder="Search by dataset name or ID..."
            aria-label="Search datasets"
            className={`w-full rounded-xl border py-3 pl-10 pr-4 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 ${theme.input}`}
          />
        </div>

        <p className={`text-sm ${theme.muted}`}>
          Showing{" "}
          <span className="font-semibold">
            {visibleDatasets.length}
          </span>{" "}
          of {datasets.length}
        </p>
      </div>

      {/* DATASET LIST */}
      {visibleDatasets.length === 0 ? (
        <section
          className={`rounded-2xl border border-dashed px-6 py-14 text-center ${theme.card}`}
        >
          <div
            className={`mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl ${
              darkMode
                ? "bg-indigo-400/10 text-indigo-300"
                : "bg-indigo-50 text-indigo-600"
            }`}
          >
            <svg
              viewBox="0 0 24 24"
              className="h-6 w-6"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.7"
            >
              <ellipse cx="12" cy="5" rx="8" ry="3" />
              <path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3" />
            </svg>
          </div>

          <h2 className="text-lg font-semibold">
            {datasets.length
              ? "No matching datasets"
              : "Your data library is empty"}
          </h2>

          <p className={`mt-2 text-sm ${theme.muted}`}>
            {datasets.length
              ? "Try another name or dataset ID."
              : "Upload a CSV or Excel file to get started with DataLens AI."}
          </p>

          {datasetSearch && (
            <button
              onClick={() => setDatasetSearch("")}
              className="mt-4 rounded-lg px-3 py-2 text-sm font-semibold text-indigo-400 hover:bg-indigo-500/10"
            >
              Clear search
            </button>
          )}
        </section>
      ) : (
        <section className="grid grid-cols-1 items-stretch gap-5 lg:grid-cols-2 2xl:grid-cols-3">
          {visibleDatasets.map((dataset) => {
            const isActive = activeDataset === dataset.id;

            return (
              <article
                key={dataset.id}
                className={`group flex min-w-0 flex-col rounded-2xl border p-5 transition duration-200 hover:-translate-y-0.5 hover:border-indigo-400/50 hover:shadow-xl ${theme.card} ${
                  isActive
                    ? darkMode
                      ? "ring-1 ring-emerald-400/30"
                      : "ring-1 ring-emerald-500/20"
                    : ""
                }`}
              >
                {/* DATASET INFORMATION */}
                <div className="flex items-start gap-3">
                  <div
                    className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${
                      isActive
                        ? "bg-emerald-500/10 text-emerald-400"
                        : darkMode
                          ? "bg-indigo-400/10 text-indigo-300"
                          : "bg-indigo-50 text-indigo-600"
                    }`}
                  >
                    <svg
                      viewBox="0 0 24 24"
                      className="h-5 w-5"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.7"
                    >
                      <ellipse cx="12" cy="5" rx="8" ry="3" />
                      <path d="M4 5v14c0 1.66 3.58 3 8 3s8-1.34 8-3V5M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3" />
                    </svg>
                  </div>

                  <div className="min-w-0 flex-1">
                    <h2 className="break-words text-base font-semibold leading-6">
                      {dataset.name || "Untitled dataset"}
                    </h2>

                    <p className={`mt-1 break-all text-xs ${theme.muted}`}>
                      ID: {dataset.id}
                    </p>
                  </div>

                  {isActive && (
                    <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-emerald-400/20 bg-emerald-400/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-400">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                      Active
                    </span>
                  )}
                </div>

                {/* DATASET STATISTICS */}
                <div className="mt-5 grid grid-cols-2 gap-3">
                  <div
                    className={`rounded-xl border p-3 ${
                      darkMode
                        ? "border-white/[0.07] bg-white/[0.025]"
                        : "border-slate-100 bg-slate-50"
                    }`}
                  >
                    <p className={`text-xs ${theme.muted}`}>Rows</p>

                    <p className="mt-1 text-xl font-bold tabular-nums">
                      {formatNumber(dataset.rows)}
                    </p>
                  </div>

                  <div
                    className={`rounded-xl border p-3 ${
                      darkMode
                        ? "border-white/[0.07] bg-white/[0.025]"
                        : "border-slate-100 bg-slate-50"
                    }`}
                  >
                    <p className={`text-xs ${theme.muted}`}>Columns</p>

                    <p className="mt-1 text-xl font-bold tabular-nums">
                      {formatNumber(dataset.columns)}
                    </p>
                  </div>
                </div>

                {/* DATASET ACTIONS */}
                <div className="mt-auto pt-5">
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => setActiveDataset?.(dataset.id)}
                      disabled={isActive}
                      className={`min-w-0 flex-1 rounded-lg px-3 py-2.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-indigo-400/50 ${
                        isActive
                          ? "cursor-default bg-emerald-500/10 text-emerald-400"
                          : "bg-indigo-600 text-white hover:bg-indigo-500"
                      }`}
                    >
                      {isActive ? "✓ In Use" : "Use Dataset"}
                    </button>

                    <button
                      type="button"
                      onClick={() => handleViewDataset(dataset)}
                      className={`min-w-0 flex-1 rounded-lg border px-3 py-2.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-indigo-400/50 ${
                        darkMode
                          ? "border-white/10 bg-white/[0.04] hover:bg-white/[0.09]"
                          : "border-slate-200 bg-white hover:bg-slate-50"
                      }`}
                    >
                      View
                    </button>

                    {canRenameDataset && (
                      <button
                        type="button"
                        onClick={() => handleRename(dataset)}
                        disabled={typeof renameDataset !== "function"}
                        className={`min-w-0 flex-1 rounded-lg border px-3 py-2.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-amber-400/50 ${
                          darkMode
                            ? "border-amber-400/20 bg-amber-400/10 text-amber-300 hover:bg-amber-400/20"
                            : "border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100"
                        }`}
                      >
                        Rename
                      </button>
                    )}

                    {canDeleteDataset && (
                      <button
                        type="button"
                        onClick={() => {
                          if (
                            typeof deleteDataset === "function" &&
                            window.confirm(
                              `Delete dataset "${dataset.name}"?`
                            )
                          ) {
                            deleteDataset(dataset.id);
                          }
                        }}
                        disabled={typeof deleteDataset !== "function"}
                        className={`w-full rounded-lg border px-3 py-2.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-red-400/50 ${
                          darkMode
                            ? "border-red-400/20 bg-red-400/[0.07] text-red-300 hover:bg-red-400/15"
                            : "border-red-200 bg-red-50 text-red-700 hover:bg-red-100"
                        }`}
                      >
                        Delete dataset
                      </button>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </section>
      )}

      {/* DATASET PREVIEW MODAL */}
      {viewingDataset && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-3 backdrop-blur-sm sm:p-6"
          onClick={closePreview}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-label="Dataset preview"
            onClick={(event) => event.stopPropagation()}
            className={`flex max-h-[92vh] w-full max-w-7xl flex-col overflow-hidden rounded-2xl border shadow-2xl ${theme.modal}`}
          >
            {/* MODAL HEADER */}
            <header
              className={`flex items-start justify-between gap-4 border-b p-5 ${
                darkMode ? "border-white/10" : "border-slate-200"
              }`}
            >
              <div className="min-w-0">
                <p className="text-xs font-semibold uppercase tracking-[0.18em] text-indigo-400">
                  Dataset preview
                </p>

                <h2 className="mt-1 break-words text-lg font-bold sm:text-2xl">
                  {viewingDataset.name}
                </h2>

                <p className={`mt-1 text-sm ${theme.muted}`}>
                  {formatNumber(
                    preview?.total_rows ?? viewingDataset.rows
                  )}{" "}
                  rows ·{" "}
                  {formatNumber(
                    preview?.total_columns ?? viewingDataset.columns
                  )}{" "}
                  columns
                </p>
              </div>

              <button
                type="button"
                onClick={closePreview}
                aria-label="Close preview"
                className={`rounded-lg p-2 transition ${
                  darkMode
                    ? "text-slate-400 hover:bg-white/10 hover:text-white"
                    : "text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                ✕
              </button>
            </header>

            {/* MODAL CONTENT */}
            <div className="min-h-0 overflow-auto p-4 sm:p-5">
              {loadingPreview ? (
                <div className="py-16 text-center">
                  <div className="mx-auto mb-4 h-9 w-9 animate-spin rounded-full border-4 border-indigo-500/25 border-t-indigo-500" />

                  <p className="text-sm">
                    Loading dataset preview…
                  </p>
                </div>
              ) : previewError ? (
                <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-5">
                  <p className="font-semibold text-red-400">
                    Could not load preview
                  </p>

                  <p className="mt-2 break-words text-sm">
                    {previewError}
                  </p>

                  <button
                    type="button"
                    onClick={() => handleViewDataset(viewingDataset)}
                    className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500"
                  >
                    Try again
                  </button>
                </div>
              ) : preview ? (
                <>
                  {/* PREVIEW STATISTICS */}
                  <div className="mb-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
                    {[
                      ["Total rows", preview.total_rows ?? 0],
                      [
                        "Total columns",
                        preview.total_columns ?? columns.length,
                      ],
                      ["Rows loaded", preview.rows.length],
                    ].map(([label, value]) => (
                      <div
                        key={label}
                        className={`rounded-xl border p-4 ${
                          darkMode
                            ? "border-white/10 bg-white/[0.03]"
                            : "border-slate-200 bg-slate-50"
                        }`}
                      >
                        <p className={`text-xs ${theme.muted}`}>
                          {label}
                        </p>

                        <p className="mt-1 text-2xl font-bold tabular-nums">
                          {formatNumber(value)}
                        </p>
                      </div>
                    ))}
                  </div>

                  {/* PREVIEW SEARCH */}
                  <input
                    type="search"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search within the loaded preview…"
                    aria-label="Search preview rows"
                    className={`mb-3 w-full rounded-xl border px-4 py-3 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 ${theme.input}`}
                  />

                  <p className={`mb-3 text-xs ${theme.muted}`}>
                    Showing {filteredRows.length} of{" "}
                    {preview.rows.length} loaded rows
                  </p>

                  {/* PREVIEW TABLE */}
                  {columns.length === 0 ? (
                    <p
                      className={`py-10 text-center text-sm ${theme.muted}`}
                    >
                      No columns were returned for this dataset.
                    </p>
                  ) : (
                    <div
                      className={`max-h-[48vh] overflow-auto rounded-xl border ${
                        darkMode
                          ? "border-white/10"
                          : "border-slate-200"
                      }`}
                    >
                      <table className="min-w-full border-collapse text-left text-sm">
                        <thead
                          className={`sticky top-0 z-10 ${
                            darkMode
                              ? "bg-[#18243a] text-slate-100"
                              : "bg-slate-100 text-slate-800"
                          }`}
                        >
                          <tr>
                            {columns.map((column) => (
                              <th
                                key={column}
                                className={`whitespace-nowrap border-b px-4 py-3 font-semibold ${
                                  darkMode
                                    ? "border-white/10"
                                    : "border-slate-200"
                                }`}
                              >
                                {column}
                              </th>
                            ))}
                          </tr>
                        </thead>

                        <tbody>
                          {filteredRows.map((row, index) => (
                            <tr
                              key={index}
                              className={`transition ${
                                darkMode
                                  ? "odd:bg-white/[0.02] hover:bg-indigo-500/10"
                                  : "odd:bg-slate-50 hover:bg-indigo-50"
                              }`}
                            >
                              {columns.map((column) => (
                                <td
                                  key={column}
                                  title={String(row?.[column] ?? "")}
                                  className={`max-w-xs truncate whitespace-nowrap border-b px-4 py-3 ${
                                    darkMode
                                      ? "border-white/[0.06]"
                                      : "border-slate-100"
                                  }`}
                                >
                                  {row?.[column] == null
                                    ? "—"
                                    : String(row[column])}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>

                      {filteredRows.length === 0 && (
                        <p
                          className={`py-8 text-center text-sm ${theme.muted}`}
                        >
                          No rows match your search.
                        </p>
                      )}
                    </div>
                  )}

                  <p className={`mt-4 text-xs ${theme.muted}`}>
                    Preview shows only the rows loaded from the API.
                    Search filters these rows, not the entire dataset.
                  </p>
                </>
              ) : null}
            </div>
          </section>
        </div>
      )}
    </main>
  );
}
