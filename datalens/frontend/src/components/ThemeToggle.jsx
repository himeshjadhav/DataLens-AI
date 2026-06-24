export default function ThemeToggle({
  darkMode,
  setDarkMode,
}) {

  const toggleTheme = () => {

    const next = !darkMode;

    setDarkMode(next);

    localStorage.setItem(
      "theme",
      next ? "dark" : "light"
    );
  };

  return (

    <button
      onClick={toggleTheme}
      className="
        bg-indigo-500
        hover:bg-indigo-600
        px-5 py-3
        rounded-2xl
        text-white
      "
    >
      {
        darkMode
          ? "Switch to Light Mode"
          : "Switch to Dark Mode"
      }
    </button>
  );
}