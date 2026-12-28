import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Globe } from "lucide-react";

export default function LanguageSelector() {
  const { i18n } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const handleClick = (event) => {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  const currentLang = i18n.language === "en" ? "en" : (i18n.language === "ua" || i18n.language === "uk") ? "ua" : "pl";

  const changeLanguage = (lng) => {
    i18n.changeLanguage(lng);
    localStorage.setItem("language", lng);
    setIsOpen(false);
  };

  return (
    <div className="relative" ref={menuRef}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-1 px-1.5 py-1.5 sm:gap-1.5 sm:px-2.5 sm:py-2 rounded-xl border-2 border-black bg-white hover:bg-gray-50 transition-colors shrink-0"
        data-testid="language-selector"
        aria-expanded={isOpen}
      >
        <Globe className="w-3.5 h-3.5 sm:w-4 sm:h-4" />
        <span className="font-medium text-xs sm:text-sm whitespace-nowrap">{currentLang === "en" ? "EN" : currentLang === "ua" ? "UA" : "PL"}</span>
      </button>

      {isOpen && (
        <div className="absolute right-0 mt-2 w-40 bg-white border-2 border-black rounded-xl shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] overflow-hidden z-50">
          <button
            onClick={() => changeLanguage("pl")}
            className={`w-full px-4 py-2 text-left hover:bg-[hsl(var(--primary)/0.2)] ${currentLang === "pl" ? "bg-[hsl(var(--primary)/0.3)]" : ""}`}
            data-testid="lang-pl"
          >
            Polski
          </button>
          <button
            onClick={() => changeLanguage("ua")}
            className={`w-full px-4 py-2 text-left hover:bg-[hsl(var(--primary)/0.2)] ${currentLang === "ua" ? "bg-[hsl(var(--primary)/0.3)]" : ""}`}
            data-testid="lang-ua"
          >
            Українська
          </button>
          <button
            onClick={() => changeLanguage("en")}
            className={`w-full px-4 py-2 text-left hover:bg-[hsl(var(--primary)/0.2)] ${currentLang === "en" ? "bg-[hsl(var(--primary)/0.3)]" : ""}`}
            data-testid="lang-en"
          >
            English
          </button>
        </div>
      )}
    </div>
  );
}
