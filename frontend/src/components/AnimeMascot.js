import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

const STORAGE_KEY = "taskpay_mascot_hidden";
const PHRASES = ["hello", "bonus", "tasks"];

function MascotSvg({ walking, waving, blinking }) {
  return (
    <svg viewBox="0 0 160 190" className="w-full h-auto overflow-visible" aria-hidden="true">
      <ellipse cx="80" cy="178" rx="34" ry="7" fill="rgba(0,0,0,0.16)" />

      <g className={walking ? "mascot-arm-left" : ""}>
        <path d="M52 92 C40 104, 36 122, 42 132" fill="none" stroke="#f6c7b0" strokeWidth="10" strokeLinecap="round" />
        <circle cx="42" cy="134" r="7" fill="#f6c7b0" />
      </g>
      <g className={waving ? "mascot-wave" : walking ? "mascot-arm-right" : ""}>
        <path d="M108 92 C122 100, 128 116, 124 128" fill="none" stroke="#f6c7b0" strokeWidth="10" strokeLinecap="round" />
        <circle cx="124" cy="130" r="7" fill="#f6c7b0" />
      </g>

      <g className={walking ? "mascot-leg-left" : ""}>
        <path d="M68 138 L64 168" stroke="#3b3358" strokeWidth="11" strokeLinecap="round" />
        <ellipse cx="62" cy="172" rx="11" ry="5" fill="#ff8fab" />
      </g>
      <g className={walking ? "mascot-leg-right" : ""}>
        <path d="M92 138 L98 168" stroke="#3b3358" strokeWidth="11" strokeLinecap="round" />
        <ellipse cx="100" cy="172" rx="11" ry="5" fill="#ff8fab" />
      </g>

      <path d="M50 96 C50 84, 110 84, 110 96 L116 140 C116 150, 44 150, 44 140 Z" fill="#ff9eb5" stroke="#2d2d2d" strokeWidth="2.4" />
      <path d="M58 96 L80 112 L102 96" fill="#fff7fb" stroke="#2d2d2d" strokeWidth="2" />
      <circle cx="80" cy="122" r="8" fill="#ffe08a" stroke="#2d2d2d" strokeWidth="1.8" />
      <path d="M80 117 L81.6 120.6 L85.5 121 L82.6 123.6 L83.5 127.4 L80 125.4 L76.5 127.4 L77.4 123.6 L74.5 121 L78.4 120.6 Z" fill="#f59e0b" />

      <g className="mascot-hair-back">
        <path d="M38 58 C34 28, 126 24, 124 60 C128 92, 112 108, 108 86 C96 108, 64 108, 52 86 C46 104, 34 90, 38 58 Z" fill="#5b3a8c" stroke="#2d2d2d" strokeWidth="2.4" />
        <path d="M112 54 C138 62, 142 98, 124 112 C132 86, 122 70, 110 64 Z" fill="#6d4aa3" stroke="#2d2d2d" strokeWidth="2.2" />
      </g>

      <circle cx="80" cy="62" r="34" fill="#ffd8c4" stroke="#2d2d2d" strokeWidth="2.4" />
      <ellipse cx="62" cy="70" rx="6" ry="3.4" fill="#ffb3c1" opacity="0.85" />
      <ellipse cx="98" cy="70" rx="6" ry="3.4" fill="#ffb3c1" opacity="0.85" />

      <g className="mascot-bangs">
        <path d="M48 58 C52 30, 110 28, 114 58 C104 46, 92 50, 80 42 C70 52, 58 48, 48 58 Z" fill="#6d4aa3" stroke="#2d2d2d" strokeWidth="2.2" />
      </g>

      {blinking ? (
        <>
          <path d="M60 64 Q68 68 76 64" fill="none" stroke="#2d2d2d" strokeWidth="2.4" strokeLinecap="round" />
          <path d="M84 64 Q92 68 100 64" fill="none" stroke="#2d2d2d" strokeWidth="2.4" strokeLinecap="round" />
        </>
      ) : (
        <>
          <ellipse cx="68" cy="64" rx="8" ry="10" fill="#fff" stroke="#2d2d2d" strokeWidth="1.8" />
          <ellipse cx="92" cy="64" rx="8" ry="10" fill="#fff" stroke="#2d2d2d" strokeWidth="1.8" />
          <circle cx="69" cy="65" r="5.2" fill="#3b82f6" />
          <circle cx="93" cy="65" r="5.2" fill="#3b82f6" />
          <circle cx="70.4" cy="63.2" r="1.8" fill="#fff" />
          <circle cx="94.4" cy="63.2" r="1.8" fill="#fff" />
        </>
      )}

      <path d="M74 78 Q80 84 86 78" fill="none" stroke="#d97706" strokeWidth="2" strokeLinecap="round" />
      <circle cx="118" cy="48" r="7" fill="#facc15" stroke="#2d2d2d" strokeWidth="1.8" />
      <path d="M118 44.5 L119.2 47.4 L122.3 47.6 L120 49.6 L120.8 52.6 L118 51 L115.2 52.6 L116 49.6 L113.7 47.6 L116.8 47.4 Z" fill="#fff7cc" />
    </svg>
  );
}

export default function AnimeMascot() {
  const { t } = useTranslation();
  const [hidden, setHidden] = useState(() => localStorage.getItem(STORAGE_KEY) === "1");
  const [x, setX] = useState(16);
  const [dir, setDir] = useState(1);
  const [walking, setWalking] = useState(true);
  const [waving, setWaving] = useState(false);
  const [blinking, setBlinking] = useState(false);
  const [speech, setSpeech] = useState("");
  const [width, setWidth] = useState(120);

  useEffect(() => {
    const updateWidth = () => {
      const mobile = window.innerWidth < 640;
      const next = mobile
        ? Math.min(140, Math.max(100, Math.round(window.innerWidth * 0.3)))
        : 118;
      setWidth(next);
    };
    updateWidth();
    window.addEventListener("resize", updateWidth);
    return () => window.removeEventListener("resize", updateWidth);
  }, []);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, hidden ? "1" : "0");
  }, [hidden]);

  useEffect(() => {
    const blinkTimer = setInterval(() => {
      setBlinking(true);
      setTimeout(() => setBlinking(false), 140);
    }, 2800);
    return () => clearInterval(blinkTimer);
  }, []);

  useEffect(() => {
    if (hidden) return undefined;
    let frame;
    let last = performance.now();
    let pauseUntil = 0;
    let currentX = 16;
    let currentDir = 1;

    const tick = (now) => {
      const dt = Math.min(32, now - last);
      last = now;
      const maxX = Math.max(12, window.innerWidth - width - 12);

      if (now < pauseUntil) {
        setWalking(false);
      } else {
        setWalking(true);
        setWaving(false);
        currentX += currentDir * dt * 0.045;
        if (currentX >= maxX) {
          currentX = maxX;
          currentDir = -1;
          setDir(-1);
          pauseUntil = now + 1400;
          setWaving(true);
        } else if (currentX <= 12) {
          currentX = 12;
          currentDir = 1;
          setDir(1);
          pauseUntil = now + 1400;
          setWaving(true);
        } else if (Math.random() < 0.0025) {
          pauseUntil = now + 1600;
          setWaving(true);
        }
        setX(currentX);
      }
      frame = requestAnimationFrame(tick);
    };

    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [hidden, width]);

  const speak = () => {
    const key = PHRASES[Math.floor(Math.random() * PHRASES.length)];
    setSpeech(t(`mascot.${key}`));
    setWaving(true);
    setTimeout(() => setSpeech(""), 3200);
  };

  if (hidden) {
    return (
      <button
        type="button"
        onClick={() => setHidden(false)}
        className="fixed bottom-3 right-3 z-[70] px-3 py-2 rounded-full border-2 border-black bg-white text-xs font-bold shadow-[0_3px_0_0_rgba(0,0,0,1)] text-[hsl(var(--foreground))]"
        data-testid="mascot-show"
      >
        {t("mascot.show")}
      </button>
    );
  }

  return (
    <div className="fixed inset-x-0 bottom-0 z-[70] pointer-events-none" data-testid="anime-mascot">
      <div
        className="absolute bottom-1 pointer-events-auto"
        style={{ left: x, width }}
      >
        {speech && (
          <div className="absolute -top-16 left-1/2 -translate-x-1/2 w-44 px-3 py-2 rounded-2xl border-2 border-black bg-white text-xs font-semibold text-center shadow-[0_3px_0_0_rgba(0,0,0,1)] text-[hsl(var(--foreground))]">
            {speech}
          </div>
        )}
        <button
          type="button"
          onClick={speak}
          className={`block w-full bg-transparent border-0 p-0 ${waving ? "mascot-bounce" : ""}`}
          style={{ transform: `scaleX(${dir})` }}
          aria-label={t("mascot.hello")}
          data-testid="mascot-character"
        >
          <MascotSvg walking={walking} waving={waving} blinking={blinking} />
        </button>
      </div>
      <button
        type="button"
        onClick={() => setHidden(true)}
        className="absolute bottom-3 right-3 pointer-events-auto w-10 h-10 rounded-full border-2 border-black bg-white text-lg font-bold shadow-[0_3px_0_0_rgba(0,0,0,1)] text-[hsl(var(--foreground))]"
        aria-label={t("mascot.hide")}
        title={t("mascot.hide")}
        data-testid="mascot-hide"
      >
        ×
      </button>
    </div>
  );
}
