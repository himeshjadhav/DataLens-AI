import ThemeToggle from "../components/ThemeToggle";

export default function Settings({
  darkMode,
  setDarkMode,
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
        Settings
      </h1>

      {/* SETTINGS CARD */}

      <div
        className={`
          border
          rounded-3xl
          p-8
          max-w-2xl
          transition-all
          duration-300
          ${
            darkMode

              ? "bg-[#101a35] border-[#26345f]"

              : "bg-white border-gray-300 shadow-sm"
          }
        `}
      >

        {/* INFO */}

        <div className="
          space-y-5
          text-lg
        ">

          <p
            className={
              darkMode
                ? "text-white"
                : "text-black"
            }
          >
            LLM Provider: Ollama
          </p>

          <p
            className={
              darkMode
                ? "text-white"
                : "text-black"
            }
          >
            Database: DuckDB
          </p>

          <p
            className={
              darkMode
                ? "text-white"
                : "text-black"
            }
          >
            Mode: Local AI Analytics
          </p>

        </div>

        {/* THEME TOGGLE */}

        <div className="mt-8">

          <ThemeToggle
            darkMode={darkMode}
            setDarkMode={setDarkMode}
          />

        </div>

      </div>

    </div>
  );
}