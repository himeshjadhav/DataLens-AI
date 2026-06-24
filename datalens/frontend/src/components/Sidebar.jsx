export default function Sidebar({
  activePage,
  setActivePage,
  darkMode
}) {

  const items = [
    "Dashboard",
    "Datasets",
    "History",
    "Reports",
    "Settings"
  ];

  return (

    <div
      className={`
        w-[260px]
        min-h-screen
        p-5
        transition-all
        duration-300
        ${
          darkMode
            ? "bg-[#081028] border-r border-[#1d294d] text-white"
            : "bg-white border-r border-gray-200 text-black"
        }
      `}
    >

      {/* LOGO */}

      <div className="
        flex items-center gap-3 mb-10
      ">

        <div className="
          w-10 h-10 rounded-full
          bg-indigo-500
          flex items-center justify-center
          text-white font-bold
        ">
          D
        </div>

        <div>

          <h1
            className={`
              font-bold text-xl
              ${
                darkMode
                  ? "text-white"
                  : "text-black"
              }
            `}
          >
            DataLens AI
          </h1>

          <p
            className={`
              text-sm
              ${
                darkMode
                  ? "text-gray-400"
                  : "text-gray-500"
              }
            `}
          >
            AI Analytics Platform
          </p>

        </div>

      </div>

      {/* MENU */}

      <div className="space-y-4">

        {
          items.map((item) => (

            <button
              key={item}
              onClick={() =>
                setActivePage(item)
              }
              className={`
                w-full
                text-left
                px-5 py-4
                rounded-2xl
                transition-all
                duration-300

                ${
                  activePage === item

                    ? "bg-indigo-500 text-white"

                    : darkMode

                      ? "bg-[#141f3b] text-gray-200 hover:bg-[#1c2642]"

                      : "bg-gray-100 text-black hover:bg-gray-200"
                }
              `}
            >
              {item}
            </button>
          ))
        }

      </div>

      {/* FOOTER */}

      <div
        className={`
          mt-16
          rounded-2xl
          p-4
          text-sm
          transition-all
          duration-300
          ${
            darkMode

              ? "bg-[#141f3b] text-gray-300"

              : "bg-gray-100 text-gray-700"
          }
        `}
      >

        Running locally with Ollama + DuckDB

      </div>

    </div>
  );
}