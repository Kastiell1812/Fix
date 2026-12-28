import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth";
import { subscribeCoinDrop } from "../coinDrop";
import usePublicConfig from "../usePublicConfig";

const STORAGE_KEY = "taskpay_mascot_hidden";
const PHRASES = ["hello", "bonus", "tasks"];
const WALK_FRAMES = [
  "/pixel-art/mascot-walk1.png",
  "/pixel-art/mascot-stand.png",
  "/pixel-art/mascot-walk2.png",
  "/pixel-art/mascot-stand.png",
];
const STAND_FRAME = "/pixel-art/mascot-stand.png";
const HOP_FRAME = "/pixel-art/mascot-walk2.png";

function playCoinChime() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    const notes = [988, 1319];
    notes.forEach((freq, index) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "square";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.exponentialRampToValueAtTime(0.045, now + 0.02 + index * 0.08);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.16 + index * 0.1);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + index * 0.08);
      osc.stop(now + 0.22 + index * 0.1);
    });
    setTimeout(() => ctx.close().catch(() => {}), 500);
  } catch {
    // Audio can be blocked by the browser; the visual coin still plays.
  }
}

function formatAmount(amount) {
  const value = Number(amount);
  if (!Number.isFinite(value) || value === 0) return "";
  return Number.isInteger(value) ? String(value) : value.toFixed(2).replace(/\.00$/, "");
}

export default function AnimeMascot() {
  const { t } = useTranslation();
  const auth = useAuth();
  const user = auth?.user;
  const config = usePublicConfig();
  const [hidden, setHidden] = useState(() => localStorage.getItem(STORAGE_KEY) === "1");
  const [x, setX] = useState(16);
  const [dir, setDir] = useState(1);
  const [walking, setWalking] = useState(true);
  const [frame, setFrame] = useState(0);
  const [speech, setSpeech] = useState("");
  const [width, setWidth] = useState(120);
  const [coin, setCoin] = useState(null);
  const [hopping, setHopping] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  const showCrown = Boolean(
    user?.has_crown
    || user?.crown
    || user?.nick_style === "legend"
    || user?.nick_style === "crown_diamond"
    || user?.legend
    || user?.diamond
    || (user?.approved_tasks || 0) >= 50
    || user?.leaderboard_rank === 1
  );

  useEffect(() => {
    const updateWidth = () => {
      const mobile = window.innerWidth < 640;
      const next = mobile
        ? Math.min(138, Math.max(96, Math.round(window.innerWidth * 0.3)))
        : 132;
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
    const onMenu = (event) => setMenuOpen(Boolean(event.detail?.open));
    window.addEventListener("taskpay:mobile-menu", onMenu);
    return () => window.removeEventListener("taskpay:mobile-menu", onMenu);
  }, []);

  useEffect(() => {
    if (!walking || hopping) return undefined;
    const timer = setInterval(() => {
      setFrame((current) => (current + 1) % WALK_FRAMES.length);
    }, 160);
    return () => clearInterval(timer);
  }, [walking, hopping]);

  useEffect(() => {
    if (hidden) return undefined;
    let raf;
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
        currentX += currentDir * dt * 0.045;
        if (currentX >= maxX) {
          currentX = maxX;
          currentDir = -1;
          setDir(-1);
          pauseUntil = now + 1400;
        } else if (currentX <= 12) {
          currentX = 12;
          currentDir = 1;
          setDir(1);
          pauseUntil = now + 1400;
        } else if (Math.random() < 0.0025) {
          pauseUntil = now + 1600;
        }
        setX(currentX);
      }
      raf = requestAnimationFrame(tick);
    };

    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [hidden, width]);

  useEffect(() => {
    let hopTimer;
    let coinTimer;
    let speechTimer;
    const unsubscribe = subscribeCoinDrop(({ amount }) => {
      setHopping(true);
      setCoin({ amount, id: Date.now() });
      setSpeech(t("mascot.coin"));
      playCoinChime();
      clearTimeout(hopTimer);
      clearTimeout(coinTimer);
      clearTimeout(speechTimer);
      hopTimer = setTimeout(() => setHopping(false), 900);
      coinTimer = setTimeout(() => setCoin(null), 1400);
      speechTimer = setTimeout(() => setSpeech(""), 2800);
    });
    return () => {
      unsubscribe();
      clearTimeout(hopTimer);
      clearTimeout(coinTimer);
      clearTimeout(speechTimer);
    };
  }, [t]);

  const speak = () => {
    const key = PHRASES[Math.floor(Math.random() * PHRASES.length)];
    setSpeech(t(`mascot.${key}`));
    setTimeout(() => setSpeech(""), 3200);
  };

  if (menuOpen || config.show_mascot === false) {
    return null;
  }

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

  const sprite = hopping ? HOP_FRAME : walking ? WALK_FRAMES[frame] : STAND_FRAME;
  const popup = formatAmount(coin?.amount);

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
        {coin && (
          <div className="mascot-coin-drop" data-testid="mascot-coin" aria-hidden="true">
            <img src="/pixel-art/pixel-coin.png" alt="" className="mascot-coin-sprite" />
            <span className="mascot-coin-spark mascot-coin-spark-a" />
            <span className="mascot-coin-spark mascot-coin-spark-b" />
            <span className="mascot-coin-spark mascot-coin-spark-c" />
            {popup ? <span className="mascot-coin-popup">+{popup} pkt 🪙</span> : <span className="mascot-coin-popup">🪙</span>}
          </div>
        )}
        <button
          type="button"
          onClick={speak}
          className="relative block w-full bg-transparent border-0 p-0"
          style={{ transform: `scaleX(${dir})` }}
          aria-label={t("mascot.hello")}
          data-testid="mascot-character"
        >
          <span className={`relative block ${hopping ? "mascot-happy-hop" : ""}`}>
            {showCrown && (
              <img
                src="/pixel-art/pixel-crown.png"
                alt=""
                className="mascot-pixel-crown"
                data-testid="mascot-crown"
              />
            )}
            <img
              src={sprite}
              alt=""
              className="mascot-pixel-sprite"
              draggable="false"
            />
          </span>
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
