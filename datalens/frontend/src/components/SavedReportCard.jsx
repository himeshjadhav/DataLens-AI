export default function SavedReportCard({
  report,
  onOpen,
  onDelete
}) {

  return (
    <div className="bg-[#101a35] border border-[#26345f] rounded-2xl p-5 mb-4">

      <h2 className="text-xl font-bold text-white mb-2">
        {report.question}
      </h2>

      <p className="text-gray-400 text-sm mb-4">
        Dataset: {report.dataset_id}
      </p>

      <div className="flex gap-3">

        <button
          onClick={() => onOpen(report)}
          className="bg-indigo-500 hover:bg-indigo-600 text-white px-4 py-2 rounded-xl"
        >
          Open
        </button>

        <button
          onClick={() => onDelete(report.query_id)}
          className="bg-red-500 hover:bg-red-600 text-white px-4 py-2 rounded-xl"
        >
          Delete
        </button>

      </div>

    </div>
  )
}