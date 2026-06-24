export default function History({
  history,
  reopenHistory,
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
        Query History
      </h1>

      {/* HISTORY LIST */}

      <div className="space-y-5">

        {
          history.length === 0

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

                No history available.

              </div>
            )

            : (

              history.map(
                (item, index) => {

                  const formattedDate =

                    item.created_at

                      ? new Date(
                          item.created_at
                        ).toLocaleString()

                      : "Unknown Date";

                  return (

                    <div
                      key={index}
                      onClick={() =>
                        reopenHistory(item)
                      }
                      className={`
                        border
                        rounded-3xl
                        p-6
                        cursor-pointer
                        transition-all
                        duration-300
                        ${
                          darkMode

                            ? "bg-[#101a35] border-[#26345f] hover:bg-[#16213e]"

                            : "bg-white border-gray-300 hover:bg-gray-100 shadow-sm"
                        }
                      `}
                    >

                      {/* QUERY TITLE */}

                      <h2
                        className={`
                          text-2xl
                          font-bold
                          mb-3
                          break-words
                          ${
                            darkMode
                              ? "text-white"
                              : "text-black"
                          }
                        `}
                      >

                        {
                          item.question ||
                          "Untitled Query"
                        }

                      </h2>

                      {/* META */}

                      <div
                        className={`
                          flex
                          flex-wrap
                          gap-5
                          text-sm
                          ${
                            darkMode
                              ? "text-gray-400"
                              : "text-gray-600"
                          }
                        `}
                      >

                        <p>

                          Dataset:
                          {" "}
                          {
                            item.dataset_id ||
                            "Unknown"
                          }

                        </p>

                        <p>

                          {formattedDate}

                        </p>

                      </div>

                    </div>
                  );
                }
              )
            )
        }

      </div>

    </div>
  );
}