import SavedReportCard from "../components/SavedReportCard";

export default function Reports({
  reports,
  openReport,
  deleteReport,
  darkMode,
}) {

  return (

    <div>

      {/* PAGE TITLE */}

      <h1
        className={`
          text-4xl
          font-bold
          mb-8
          ${
            darkMode
              ? "text-white"
              : "text-black"
          }
        `}
      >
        Saved Reports
      </h1>

      {/* REPORTS */}

      {
        reports.length === 0

          ? (

            <div
              className={`
                border
                rounded-3xl
                p-8
                transition-all
                duration-300
                ${
                  darkMode

                    ? "bg-[#101a35] border-[#26345f] text-gray-400"

                    : "bg-white border-gray-300 text-gray-600 shadow-sm"
                }
              `}
            >

              No saved reports yet.

            </div>
          )

          : (

            <div className="
              space-y-6
            ">

              {
                reports.map((report, index) => (

                  <SavedReportCard
                    key={
                      report.query_id ||
                      report.id ||
                      index
                    }
                    report={report}
                    onOpen={openReport}
                    onDelete={deleteReport}
                    darkMode={darkMode}
                  />
                ))
              }

            </div>
          )
      }

    </div>
  );
}