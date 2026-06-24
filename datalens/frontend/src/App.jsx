// App.jsx

import { useEffect, useState } from "react";

import Dashboard from "./pages/Dashboard";

function App() {

  const [darkMode, setDarkMode] =
    useState(true);

  // ───────────────── LOAD THEME ─────────────────

  useEffect(() => {

    const savedTheme =
      localStorage.getItem("theme");

    if (savedTheme === "light") {

      setDarkMode(false);

    } else {

      setDarkMode(true);
    }

  }, []);

  // ───────────────── APPLY THEME ─────────────────

  useEffect(() => {

    if (darkMode) {

      document.body.style.background =
        "#0B0F19";

      document.body.style.color =
        "white";

      document.documentElement.classList.add(
        "dark"
      );

    } else {

      document.body.style.background =
        "#F3F4F6";

      document.body.style.color =
        "#111827";

      document.documentElement.classList.remove(
        "dark"
      );
    }

    localStorage.setItem(
      "theme",
      darkMode ? "dark" : "light"
    );

  }, [darkMode]);

  return (

    <div
      className={
        darkMode
          ? "dark min-h-screen bg-[#0B0F19] text-white"
          : "min-h-screen bg-gray-100 text-black"
      }
    >

      <Dashboard
        darkMode={darkMode}
        setDarkMode={setDarkMode}
      />

    </div>
  );
}

export default App;