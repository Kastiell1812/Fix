import { useEffect, useState } from "react";

export function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("theme", theme);
}

export default function ThemeToggle() {
  const [theme, setTheme] = useState(() => localStorage.getItem("theme") || "light");

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  return (
    <button
      type="button"
      onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
      className="px-3 py-2 rounded-xl border-2 border-black bg-white text-sm font-semibold"
      data-testid="theme-toggle"
    >
      {theme === "dark" ? "Light" : "Dark"}
    </button>
  );
}
