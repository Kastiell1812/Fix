import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Moon, Sun } from "lucide-react";

export function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("theme", theme);
}

export default function ThemeToggle() {
  const { t } = useTranslation();
  const [theme, setTheme] = useState(() => localStorage.getItem("theme") || "light");
  const nextLabel = theme === "dark" ? t("theme.toLight") : t("theme.toDark");

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  return (
    <button
      type="button"
      onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
      className="inline-flex items-center justify-center w-8 h-8 sm:w-10 sm:h-10 rounded-xl border-2 border-black bg-white shrink-0"
      data-testid="theme-toggle"
      aria-label={nextLabel}
      title={nextLabel}
    >
      {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
    </button>
  );
}
