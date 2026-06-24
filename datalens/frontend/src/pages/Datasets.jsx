export default function Datasets({
  datasets,
  activeDataset,
  setActiveDataset,
  deleteDataset,
  renameDataset,
  darkMode,
}) {

  const handleRename = (
    datasetId,
    currentName
  ) => {

    const newName = prompt(
      "Enter new dataset name",
      currentName
    );

    if (
      newName &&
      newName.trim() !== ""
    ) {

      renameDataset(
        datasetId,
        newName
      );
    }
  };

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
        Datasets
      </h1>

      {/* DATASET GRID */}

      <div className="
        grid
        grid-cols-1
        md:grid-cols-2
        xl:grid-cols-3
        gap-6
      ">

        {
          datasets.length === 0 ? (

            <div
              className={`
                rounded-3xl
                p-8
                border
                ${
                  darkMode
                    ? "bg-[#101a35] border-[#26345f] text-gray-400"
                    : "bg-white border-gray-300 text-gray-600 shadow-sm"
                }
              `}
            >
              No datasets uploaded yet.
            </div>

          ) : (

            datasets.map((dataset) => (

              <div
                key={dataset.id}
                className={`
                  rounded-3xl
                  p-6
                  border
                  transition-all
                  duration-300
                  ${
                    darkMode

                      ? "bg-[#101a35] border-[#26345f] text-white"

                      : "bg-white border-gray-300 text-black shadow-sm"
                  }
                `}
              >

                {/* HEADER */}

                <div className="
                  flex items-center
                  justify-between
                  mb-5
                ">

                  <h2
                    className={`
                      text-2xl
                      font-bold
                      break-all
                      ${
                        darkMode
                          ? "text-white"
                          : "text-black"
                      }
                    `}
                  >
                    {dataset.name}
                  </h2>

                  <div
                    className={`
                      w-4
                      h-4
                      rounded-full
                      flex-shrink-0
                      ${
                        activeDataset === dataset.id
                          ? "bg-green-400"
                          : "bg-gray-500"
                      }
                    `}
                  />

                </div>

                {/* INFO */}

                <div
                  className={`
                    space-y-2
                    ${
                      darkMode
                        ? "text-gray-300"
                        : "text-gray-700"
                    }
                  `}
                >

                  <p>
                    Dataset ID: {dataset.id}
                  </p>

                  <p>
                    Rows: {dataset.rows || 0}
                  </p>

                  <p>
                    Columns: {dataset.columns || 0}
                  </p>

                </div>

                {/* ACTIONS */}

                <div className="
                  flex flex-wrap
                  gap-3
                  mt-6
                ">

                  <button
                    onClick={() =>
                      setActiveDataset(dataset.id)
                    }
                    className="
                      bg-indigo-500
                      hover:bg-indigo-600
                      text-white
                      px-5
                      py-3
                      rounded-2xl
                      transition
                    "
                  >
                    Use Dataset
                  </button>

                  <button
                    onClick={() =>
                      handleRename(
                        dataset.id,
                        dataset.name
                      )
                    }
                    className="
                      bg-yellow-500
                      hover:bg-yellow-600
                      text-white
                      px-5
                      py-3
                      rounded-2xl
                      transition
                    "
                  >
                    Rename
                  </button>

                  <button
                    onClick={() =>
                      deleteDataset(dataset.id)
                    }
                    className="
                      bg-red-500
                      hover:bg-red-600
                      text-white
                      px-5
                      py-3
                      rounded-2xl
                      transition
                    "
                  >
                    Delete
                  </button>

                </div>

              </div>
            ))
          )
        }

      </div>

    </div>
  );
}