export default function SavedReportCard({
  report,
  onOpen,
  onDelete,
  darkMode = true,
}) {

  const cardClass = darkMode
    ? "bg-[#101a35] border-[#26345f] text-white"
    : "bg-white border-gray-300 text-gray-900 shadow-sm";
  const mutedTextClass = darkMode ? "text-gray-400" : "text-gray-600";
  return (
    <div className={`border rounded-2xl p-5 mb-4 ${cardClass}`}>

      <h2 className="text-xl font-bold mb-2 break-words">
        {report.question || "Untitled Report"}
      </h2>

      <p className={`text-sm mb-4 ${mutedTextClass}`}>
        Dataset: {report.dataset_id || "Unknown"}
      </p>

      <div className="flex gap-3">

        <button
          type="button"
          onClick={() => onOpen(report)}
          className="bg-indigo-500 hover:bg-indigo-600 text-white px-4 py-2 rounded-xl"
        >
          Open
        </button>

        <button
          type="button"
          onClick={() => onDelete(report)}
          className="bg-red-500 hover:bg-red-600 text-white px-4 py-2 rounded-xl"
        >
          Delete
        </button>

      </div>

    </div>
  )
}
