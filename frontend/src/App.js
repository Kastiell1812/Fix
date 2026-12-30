import { useEffect, useState, useRef, useCallback } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, useNavigate, useLocation, Link, useParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import "@/i18n";
import axios from "axios";
import { motion, AnimatePresence } from "framer-motion";
import { Toaster, toast } from "sonner";

// Icons from lucide-react
import {
  Home, ListTodo, Wallet, User, LogOut, Menu, X, Shield,
  Youtube, Instagram, Send, MapPin, Music2, Upload, Check,
  ChevronRight, ChevronDown, Star, Sparkles, Plus, Facebook,
  Trophy, ScrollText, LifeBuoy
} from "lucide-react";
import AdminDashboard from "./pages/AdminDashboard";
import TermsPage from "./pages/TermsPage";
import HistoryPage from "./pages/HistoryPage";
import LeaderboardPage from "./pages/LeaderboardPage";
import SupportPage from "./pages/SupportPage";
import { AuthContext, useAuth } from "./auth";
import { API, clearSessionToken, consumeAuthResponse, getSessionToken } from "./api";
import { PLATFORMS, isStaffRole } from "./catalog";
import DisplayName from "./components/DisplayName";
import NotificationBell from "./components/NotificationBell";
import PayoutProgress from "./components/PayoutProgress";
import GoogleSignIn from "./components/GoogleSignIn";
import ThemeToggle from "./components/ThemeToggle";
import LanguageSelector from "./components/LanguageSelector";
import Avatar from "./components/Avatar";
import FaqPage from "./pages/FaqPage";
import UnsubscribePage from "./pages/UnsubscribePage";
import AnimeMascot from "./components/AnimeMascot";
import { apiErrorMessage } from "./apiError";
import { emitCoinDrop } from "./coinDrop";
import usePublicConfig, { enabledPlatforms } from "./usePublicConfig";
import SocialLinks from "./components/SocialLinks";

export { useAuth };

const PageLoader = () => (
  <div className="min-h-screen flex items-center justify-center bg-[hsl(var(--background))]">
    <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
  </div>
);

const platformIcon = (platform, className = "w-5 h-5") => {
  const icons = {
    youtube: <Youtube className={className} />,
    tiktok: <Music2 className={className} />,
    instagram: <Instagram className={className} />,
    telegram: <Send className={className} />,
    facebook: <Facebook className={className} />,
    znanylekarz: <Star className={className} />,
    google_maps: <MapPin className={className} />,
  };
  return icons[platform] || <ListTodo className={className} />;
};

const MapsHoldNote = ({ eligibleAt }) => {
  const { t } = useTranslation();
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(timer);
  }, []);
  if (!eligibleAt) return null;
  const remaining = new Date(eligibleAt).getTime() - now;
  if (remaining <= 0) {
    return <p className="text-xs text-gray-500 mt-1">{t("tasks.mapsHold")}</p>;
  }
  const hours = Math.floor(remaining / 3600000);
  const minutes = Math.floor((remaining % 3600000) / 60000);
  return (
    <p className="text-xs text-amber-700 mt-1">
      {t("tasks.mapsWait")}: {hours}h {minutes}m. {t("tasks.mapsHold")}
    </p>
  );
};

// ==================== AUTH PROVIDER ====================
const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const previousPoints = useRef(null);

  useEffect(() => {
    if (!user) {
      previousPoints.current = null;
      return;
    }
    const points = Number(user.points) || 0;
    if (previousPoints.current != null && points > previousPoints.current) {
      emitCoinDrop(Number((points - previousPoints.current).toFixed(2)));
    }
    previousPoints.current = points;
  }, [user]);

  useEffect(() => {
    let cancelled = false;

    axios.get(`${API}/auth/me`)
      .then((response) => {
        if (!cancelled) {
          setUser(response.data);
        }
      })
      .catch(() => {
        if (!cancelled) {
          // Keep a login that completed while this request was in flight.
          setUser((current) => (getSessionToken() ? current : null));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setReady(true);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <AuthContext.Provider value={{ user, setUser, ready }}>
      {children}
    </AuthContext.Provider>
  );
};

// ==================== PROTECTED ROUTE ====================
const ProtectedRoute = ({ children }) => {
  const { user, ready } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (ready && !user) {
      navigate("/login");
    }
  }, [ready, user, navigate]);

  if (!ready) {
    return <PageLoader />;
  }

  if (!user) return null;

  return children;
};

// ==================== ADMIN ROUTE ====================
const AdminRoute = ({ children }) => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (user && !isStaffRole(user.role)) {
      navigate("/dashboard");
      toast.error(t("auth.noAccess"));
    }
  }, [user, navigate, t]);

  if (!user || !isStaffRole(user.role)) return null;

  return children;
};

// ==================== NAVIGATION ====================
const Navigation = () => {
  const { t } = useTranslation();
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const moreRef = useRef(null);

  useEffect(() => {
    const handleClick = (event) => {
      if (moreRef.current && !moreRef.current.contains(event.target)) {
        setMoreOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  useEffect(() => {
    window.dispatchEvent(new CustomEvent("taskpay:mobile-menu", { detail: { open: mobileMenuOpen } }));
    return () => {
      window.dispatchEvent(new CustomEvent("taskpay:mobile-menu", { detail: { open: false } }));
    };
  }, [mobileMenuOpen]);

  const handleLogout = async () => {
    try {
      await axios.post(`${API}/auth/logout`);
    } catch (error) {
      console.error("Logout error:", error);
    } finally {
      clearSessionToken();
      setUser(null);
      setMobileMenuOpen(false);
      navigate("/");
    }
  };

  const primaryNav = [
    { to: "/dashboard", icon: Home, label: t("nav.dashboard") },
    { to: "/tasks", icon: ListTodo, label: t("nav.tasks") },
    { to: "/add-task", icon: Plus, label: t("nav.addTask") },
    { to: "/withdrawals", icon: Wallet, label: t("nav.withdrawals") },
  ];

  const moreNav = [
    { to: "/history", icon: ScrollText, label: t("nav.history") },
    { to: "/leaderboard", icon: Trophy, label: t("nav.leaderboard") },
    { to: "/support", icon: LifeBuoy, label: t("nav.support") },
    { to: "/profile", icon: User, label: t("nav.profile") },
  ];

  if (isStaffRole(user?.role)) {
    moreNav.push({ to: "/admin", icon: Shield, label: user?.role === "admin" || user?.role === "owner" ? t("nav.admin") : t("nav.staff") });
  }

  const navItems = [...primaryNav, ...moreNav];
  const isActive = (path) => location.pathname === path || location.pathname.startsWith(`${path}/`);
  const moreActive = moreNav.some((item) => isActive(item.to));

  return (
    <nav className={`bg-white border-b-2 border-black sticky top-0 ${mobileMenuOpen ? "z-[80]" : "z-40"}`}>
      <div className="max-w-7xl mx-auto px-2 sm:px-4">
        <div className="flex items-center justify-between h-14 sm:h-16 gap-1.5 sm:gap-3 min-w-0">
          <Link to="/dashboard" className="flex items-center gap-1.5 sm:gap-2 shrink min-w-0">
            <div className="w-8 h-8 sm:w-10 sm:h-10 bg-[hsl(var(--primary))] rounded-xl border-2 border-black flex items-center justify-center shrink-0">
              <Sparkles className="w-5 h-5 sm:w-6 sm:h-6" />
            </div>
            <span className="font-bold text-base sm:text-xl font-[Fredoka] whitespace-nowrap">TaskPay</span>
          </Link>

          <div className="hidden lg:flex items-center gap-1 min-w-0 flex-1 justify-center">
            {primaryNav.map(item => (
              <Link
                key={item.to}
                to={item.to}
                className={`flex items-center gap-1.5 px-2.5 py-2 rounded-xl transition-colors font-medium text-sm whitespace-nowrap ${
                  isActive(item.to) ? "bg-[hsl(var(--primary)/0.35)]" : "hover:bg-[hsl(var(--primary)/0.2)]"
                }`}
                data-testid={`nav-${item.to.slice(1)}`}
              >
                <item.icon className="w-4 h-4 shrink-0" />
                {item.label}
              </Link>
            ))}
            <div className="relative" ref={moreRef}>
              <button
                type="button"
                onClick={() => setMoreOpen((open) => !open)}
                className={`flex items-center gap-1.5 px-2.5 py-2 rounded-xl transition-colors font-medium text-sm whitespace-nowrap ${
                  moreActive || moreOpen ? "bg-[hsl(var(--primary)/0.35)]" : "hover:bg-[hsl(var(--primary)/0.2)]"
                }`}
                data-testid="nav-more"
                aria-expanded={moreOpen}
              >
                {t("nav.more")}
                <ChevronDown className="w-4 h-4" />
              </button>
              {moreOpen && (
                <div className="absolute left-0 mt-2 w-52 bg-white border-2 border-black rounded-xl shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] overflow-hidden z-50">
                  {moreNav.map((item) => (
                    <Link
                      key={item.to}
                      to={item.to}
                      onClick={() => setMoreOpen(false)}
                      className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium whitespace-nowrap ${
                        isActive(item.to) ? "bg-[hsl(var(--primary)/0.3)]" : "hover:bg-[hsl(var(--primary)/0.2)]"
                      }`}
                      data-testid={`nav-${item.to.slice(1)}`}
                    >
                      <item.icon className="w-4 h-4" />
                      {item.label}
                    </Link>
                  ))}
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="xl:hidden w-full flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-red-600 hover:bg-red-50 whitespace-nowrap"
                  >
                    <LogOut className="w-4 h-4" />
                    {t("nav.logout")}
                  </button>
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1 sm:gap-2 shrink-0">
            <div className="flex items-center gap-1 px-1.5 py-1 sm:gap-1.5 sm:px-3 sm:py-2 bg-[hsl(var(--accent))] border-2 border-black rounded-xl whitespace-nowrap">
              <Star className="w-3.5 h-3.5 sm:w-4 sm:h-4" />
              <span className="font-bold text-xs sm:text-sm">{user?.points || 0}<span className="hidden sm:inline"> pkt</span></span>
            </div>

            <div className="hidden md:flex items-center max-w-[140px] truncate">
              <DisplayName user={user} name={user?.nickname} />
            </div>
            <ThemeToggle />
            <NotificationBell />
            <LanguageSelector />

            <button
              onClick={handleLogout}
              className="hidden xl:inline-flex items-center justify-center gap-2 px-2.5 py-2 text-red-600 hover:bg-red-50 rounded-xl transition-colors whitespace-nowrap"
              data-testid="logout-btn"
              title={t("nav.logout")}
            >
              <LogOut className="w-4 h-4" />
              {t("nav.logout")}
            </button>

            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="lg:hidden inline-flex items-center justify-center w-8 h-8 sm:w-10 sm:h-10 rounded-xl border-2 border-black shrink-0"
              data-testid="mobile-menu-btn"
              aria-label={t("nav.menu")}
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        <AnimatePresence>
          {mobileMenuOpen && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="lg:hidden overflow-hidden border-t-2 border-black relative z-[80] bg-white"
            >
              <div className="py-4 space-y-2">
                {navItems.map(item => (
                  <Link
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileMenuOpen(false)}
                    className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-colors ${
                      isActive(item.to) ? "bg-[hsl(var(--primary)/0.35)]" : "hover:bg-[hsl(var(--primary)/0.2)]"
                    }`}
                  >
                    <item.icon className="w-5 h-5" />
                    {item.label}
                  </Link>
                ))}
                <button
                  onClick={handleLogout}
                  className="w-full flex items-center gap-3 px-4 py-3 text-red-600 rounded-xl hover:bg-red-50"
                >
                  <LogOut className="w-5 h-5" />
                  {t("nav.logout")}
                </button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </nav>
  );
};

const AppFooter = () => {
  const { t } = useTranslation();
  const config = usePublicConfig();
  return (
    <footer className="bg-white border-t-2 border-black mt-auto">
      <div className="max-w-7xl mx-auto px-4 py-8">
        <div className="grid md:grid-cols-3 gap-8">
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="w-10 h-10 bg-[hsl(var(--primary))] rounded-xl border-2 border-black flex items-center justify-center">
                <Sparkles className="w-6 h-6" />
              </div>
              <span className="font-bold text-xl font-[Fredoka]">TaskPay</span>
            </div>
            <p className="text-gray-600 text-sm">
              {t("landing.footerEarn")}
            </p>
          </div>

          <div>
            <h3 className="font-bold font-[Fredoka] mb-4">{t("landing.contact")}</h3>
            <SocialLinks config={config} placement="footer" />
          </div>

          <div>
            <h3 className="font-bold font-[Fredoka] mb-4">BLIK</h3>
            <p className="text-gray-600 text-sm mb-2">
              {t("landing.blikInfo")}
            </p>
            <Link to="/terms" className="font-semibold hover:underline">{t("nav.terms")}</Link>
          </div>
        </div>

        <div className="border-t border-gray-200 mt-8 pt-4 text-center text-sm text-gray-500">
          © {new Date().getFullYear()} TaskPay. {t("landing.rights")}
        </div>
      </div>
    </footer>
  );
};

const AnnouncementBanner = () => {
  const [config, setConfig] = useState(null);
  useEffect(() => {
    axios.get(`${API}/public/config`).then((res) => setConfig(res.data)).catch(() => {});
  }, []);
  if (!config?.announcement_enabled || !config?.announcement_text) return null;
  return (
    <div className="bg-[hsl(var(--accent))] border-b-2 border-black px-4 py-2 text-center font-semibold" data-testid="announcement-banner">
      {config.announcement_text}
    </div>
  );
};

const AppShell = ({ children }) => (
  <div className="min-h-screen bg-[hsl(var(--background))] flex flex-col">
    <AnnouncementBanner />
    <Navigation />
    <div className="flex-1 pb-36">{children}</div>
    <AppFooter />
  </div>
);

// ==================== PAGES ====================

// Landing Page
const RecentPayouts = () => {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);
  useEffect(() => {
    axios.get(`${API}/public/recent-payouts`).then((res) => setRows(res.data)).catch(() => setRows([]));
  }, []);
  if (!rows.length) return null;
  return (
    <section className="py-8 px-4" data-testid="recent-payouts">
      <div className="max-w-5xl mx-auto">
        <h2 className="text-2xl font-bold font-[Fredoka] mb-4">{t("landing.recentPayouts")}</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {rows.map((row, index) => (
            <div key={index} className="card-kawaii p-4 bg-white">
              <p className="font-bold">{row.username}</p>
              <p>{row.net_amount} zł • {row.method}</p>
              <p className="text-xs text-gray-500">{row.relative_time}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};

const LandingStats = () => {
  const { t } = useTranslation();
  const [stats, setStats] = useState(null);
  useEffect(() => {
    axios.get(`${API}/public/stats`).then((res) => setStats(res.data)).catch(() => setStats(null));
  }, []);
  if (!stats) return null;
  return (
    <section className="py-10 px-4" data-testid="landing-stats">
      <div className="max-w-5xl mx-auto grid sm:grid-cols-3 gap-4">
        {[
          { label: t("landingStats.tasks"), value: stats.approved_tasks },
          { label: t("landingStats.paid"), value: stats.total_paid_out },
          { label: t("landingStats.users"), value: stats.registered_users },
        ].map((item) => (
          <div key={item.label} className="card-kawaii p-5 bg-white text-center">
            <p className="text-3xl font-bold font-[Fredoka]">{item.value}</p>
            <p className="text-sm text-gray-600">{item.label}</p>
          </div>
        ))}
      </div>
    </section>
  );
};

const LandingPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const config = usePublicConfig();
  const visiblePlatforms = enabledPlatforms(config);

  return (
    <div className="min-h-screen bg-[hsl(var(--background))]">
      {/* Header */}
      <header className="border-b-2 border-black bg-white">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            <div className="w-10 h-10 bg-[hsl(var(--primary))] rounded-xl border-2 border-black flex items-center justify-center shrink-0">
              <Sparkles className="w-6 h-6" />
            </div>
            <span className="font-bold text-xl font-[Fredoka]">TaskPay</span>
          </div>
          <div className="flex items-center gap-2 sm:gap-3">
            <LanguageSelector />
            <button
              onClick={() => navigate("/login")}
              className="px-4 sm:px-6 py-2 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-semibold btn-kawaii"
              data-testid="login-btn"
            >
              {t("auth.login")}
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="py-12 md:py-24 px-4">
        <div className="max-w-7xl mx-auto">
          <div className="grid md:grid-cols-2 gap-10 md:gap-12 items-center">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6 }}
            >
              <h1 className="text-3xl sm:text-4xl md:text-5xl lg:text-6xl font-bold font-[Fredoka] leading-tight mb-6">
                {t("landing.hero")}
              </h1>
              <p className="text-lg md:text-xl text-gray-600 mb-8">
                {t("landing.subtitle")}
              </p>
              <div className="flex flex-col sm:flex-row gap-3">
                <button
                  onClick={() => navigate("/register")}
                  className="px-8 py-4 bg-[hsl(var(--primary))] border-2 border-black rounded-2xl font-bold text-lg btn-kawaii flex items-center justify-center gap-2"
                  data-testid="get-started-btn"
                >
                  {t("landing.getStarted")}
                  <ChevronRight className="w-5 h-5" />
                </button>
                <button
                  onClick={() => navigate("/login")}
                  className="px-8 py-4 bg-white border-2 border-black rounded-2xl font-bold text-lg btn-kawaii"
                >
                  {t("auth.login")}
                </button>
              </div>
            </motion.div>

            {config.show_hero_art !== false && (
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.6, delay: 0.2 }}
              className="relative"
            >
              <div className="card-kawaii p-3 sm:p-4 bg-white dark:bg-[hsl(var(--card))] rounded-3xl border-2 border-black shadow-[6px_6px_0_0_rgba(0,0,0,1)]">
                <img
                  src="/pixel-art/pixel-hero.jpg"
                  alt="TaskPay"
                  className="w-full h-56 sm:h-72 md:h-80 object-cover rounded-3xl border-2 border-black"
                  style={{ imageRendering: "pixelated" }}
                  data-testid="landing-pixel-hero"
                />
              </div>
              <div className="absolute -top-3 -right-2 sm:-top-4 sm:-right-4 w-14 h-14 sm:w-20 sm:h-20 bg-[hsl(var(--secondary))] rounded-2xl border-2 border-black flex items-center justify-center animate-float">
                <Youtube className="w-7 h-7 sm:w-10 sm:h-10 text-red-500" />
              </div>
              <div className="absolute -bottom-3 -left-2 sm:-bottom-4 sm:-left-4 w-12 h-12 sm:w-16 sm:h-16 bg-[hsl(var(--accent))] rounded-2xl border-2 border-black flex items-center justify-center animate-float" style={{ animationDelay: "0.5s" }}>
                <Instagram className="w-6 h-6 sm:w-8 sm:h-8 text-pink-500" />
              </div>
            </motion.div>
            )}
          </div>
        </div>
      </section>

      <LandingStats />
      <RecentPayouts />

      {/* How it works */}
      <section className="py-16 px-4 bg-white border-y-2 border-black">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-3xl md:text-4xl font-bold font-[Fredoka] text-center mb-12">
            {t("landing.howItWorks")}
          </h2>
          <div className="grid md:grid-cols-3 gap-8">
            {[
              { step: "1", title: t("landing.step1"), desc: t("landing.step1Desc"), color: "primary" },
              { step: "2", title: t("landing.step2"), desc: t("landing.step2Desc"), color: "secondary" },
              { step: "3", title: t("landing.step3"), desc: t("landing.step3Desc"), color: "accent" },
            ].map((item, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.1 }}
                className="card-kawaii p-6 text-center"
              >
                <div className={`w-16 h-16 bg-[hsl(var(--${item.color}))] rounded-2xl border-2 border-black flex items-center justify-center mx-auto mb-4`}>
                  <span className="text-2xl font-bold font-[Fredoka]">{item.step}</span>
                </div>
                <h3 className="text-xl font-bold font-[Fredoka] mb-2">{item.title}</h3>
                <p className="text-gray-600">{item.desc}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Platforms */}
      <section className="py-16 px-4">
        <div className="max-w-7xl mx-auto text-center">
          <p className="text-gray-500 mb-8">{t("landing.platforms")}</p>
          <div className="flex flex-wrap justify-center gap-6">
            {[
              { id: "youtube", icon: Youtube, color: "text-red-500", bg: "bg-red-100" },
              { id: "tiktok", icon: Music2, color: "text-black", bg: "bg-gray-100" },
              { id: "instagram", icon: Instagram, color: "text-pink-500", bg: "bg-pink-100" },
              { id: "telegram", icon: Send, color: "text-blue-500", bg: "bg-blue-100" },
              { id: "facebook", icon: Facebook, color: "text-blue-700", bg: "bg-blue-100" },
              { id: "znanylekarz", icon: Star, color: "text-amber-600", bg: "bg-amber-100" },
              { id: "google_maps", icon: MapPin, color: "text-green-500", bg: "bg-green-100" },
            ].filter((platform) => visiblePlatforms.includes(platform.id)).map((platform) => (
              <div
                key={platform.id}
                className={`w-16 h-16 ${platform.bg} rounded-2xl border-2 border-black flex items-center justify-center`}
                data-testid={`landing-platform-${platform.id}`}
              >
                <platform.icon className={`w-8 h-8 ${platform.color}`} />
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Landing Footer */}
      <footer className="bg-white border-t-2 border-black">
        <div className="max-w-7xl mx-auto px-4 py-8">
          <div className="grid md:grid-cols-3 gap-8">
            {/* Logo & Description */}
            <div>
              <div className="flex items-center gap-2 mb-4">
                <div className="w-10 h-10 bg-[hsl(var(--primary))] rounded-xl border-2 border-black flex items-center justify-center">
                  <Sparkles className="w-6 h-6" />
                </div>
                <span className="font-bold text-xl font-[Fredoka]">TaskPay</span>
              </div>
              <p className="text-gray-600 text-sm">
                {t("landing.footerEarn")}
              </p>
            </div>

            {/* Contact */}
            <div>
              <h3 className="font-bold font-[Fredoka] mb-4">{t("landing.contact")}</h3>
              <SocialLinks config={config} placement="footer" />
            </div>

            {/* Payment */}
            <div>
              <h3 className="font-bold font-[Fredoka] mb-4">BLIK</h3>
              <p className="text-gray-600 text-sm">
                {t("landing.payments")}
              </p>
              <Link to="/terms" className="inline-block mt-2 font-semibold hover:underline">{t("nav.terms")}</Link>
            <Link to="/faq" className="inline-block mt-2 ml-3 font-semibold hover:underline">{t("faq.title")}</Link>
            </div>
          </div>

          <div className="border-t border-gray-200 mt-8 pt-4 text-center text-sm text-gray-500">
            © {new Date().getFullYear()} TaskPay. {t("landing.rights")}
          </div>
        </div>
      </footer>
    </div>
  );
};

// Login Page
const LoginPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);

    try {
      const response = await axios.post(`${API}/auth/login`, { email, password });
      setUser(consumeAuthResponse(response.data));
      navigate("/dashboard");
    } catch (error) {
      const status = error.response?.status;
      const errorDetail = error.response?.data?.detail;
      if (status === 401) {
        toast.error(t("auth.invalidCredentials"));
      } else {
        toast.error(typeof errorDetail === "string" ? errorDetail : t("auth.invalidCredentials"));
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[hsl(var(--background))] flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-md"
      >
        <div className="card-kawaii p-6 sm:p-8 bg-white">
          <div className="flex items-center justify-between mb-6">
            <Link to="/" className="flex items-center gap-2">
              <span className="inline-flex w-10 h-10 bg-[hsl(var(--primary))] rounded-xl border-2 border-black items-center justify-center">
                <Sparkles className="w-6 h-6" />
              </span>
              <span className="font-bold text-xl font-[Fredoka]">TaskPay</span>
            </Link>
            <LanguageSelector />
          </div>
          <div className="text-center mb-6">
            <h1 className="text-2xl font-bold font-[Fredoka]">{t("auth.login")}</h1>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.email")}</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full input-kawaii"
                required
                data-testid="login-email"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.password")}</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full input-kawaii"
                required
                data-testid="login-password"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
              data-testid="login-submit"
            >
              {loading ? t("common.loading") : t("auth.login")}
            </button>
          </form>
          <GoogleSignIn acceptedTerms />

          <p className="text-center mt-6 text-gray-600">
            {t("auth.noAccount")}{" "}
            <Link to="/register" className="text-rose-700 font-semibold hover:underline" data-testid="register-link">
              {t("auth.register")}
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
};

// Register Page
const RegisterPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const [formData, setFormData] = useState({
    email: "",
    password: "",
    name: "",
    nickname: "",
    referral_code: "",
    accepted_terms: false
  });
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.accepted_terms) {
      toast.error(t("auth.mustAcceptTerms"));
      return;
    }
    setLoading(true);

    try {
      const response = await axios.post(`${API}/auth/register`, formData);
      setUser(consumeAuthResponse(response.data));
      toast.success(t("common.success"));
      navigate("/dashboard");
    } catch (error) {
      const errorDetail = error.response?.data?.detail;
      const errorMsg = typeof errorDetail === 'string' ? errorDetail : t("common.error");
      toast.error(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[hsl(var(--background))] flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-md"
      >
        <div className="card-kawaii p-6 sm:p-8 bg-white">
          <div className="flex items-center justify-between mb-6">
            <Link to="/" className="flex items-center gap-2">
              <span className="inline-flex w-10 h-10 bg-[hsl(var(--secondary))] rounded-xl border-2 border-black items-center justify-center">
                <User className="w-6 h-6" />
              </span>
              <span className="font-bold text-xl font-[Fredoka]">TaskPay</span>
            </Link>
            <LanguageSelector />
          </div>
          <div className="text-center mb-6">
            <h1 className="text-2xl font-bold font-[Fredoka]">{t("auth.register")}</h1>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.name")}</label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="w-full input-kawaii"
                required
                data-testid="register-name"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.nickname")}</label>
              <input
                type="text"
                value={formData.nickname}
                onChange={(e) => setFormData({ ...formData, nickname: e.target.value })}
                className="w-full input-kawaii"
                required
                data-testid="register-nickname"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.email")}</label>
              <input
                type="email"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="w-full input-kawaii"
                required
                data-testid="register-email"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.password")}</label>
              <input
                type="password"
                value={formData.password}
                onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                className="w-full input-kawaii"
                required
                minLength={6}
                data-testid="register-password"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.referralCode")}</label>
              <input
                type="text"
                value={formData.referral_code}
                onChange={(e) => setFormData({ ...formData, referral_code: e.target.value })}
                className="w-full input-kawaii"
                data-testid="register-referral"
              />
            </div>
            <label className="flex items-start gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={formData.accepted_terms}
                onChange={(e) => setFormData({ ...formData, accepted_terms: e.target.checked })}
                className="mt-1"
                data-testid="register-terms"
              />
              <span>
                {t("auth.acceptTerms")}{" "}
                <Link to="/terms" className="text-rose-700 font-semibold hover:underline">{t("auth.termsLink")}</Link>
              </span>
            </label>
            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-[hsl(var(--secondary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
              data-testid="register-submit"
            >
              {loading ? t("common.loading") : t("auth.register")}
            </button>
          </form>
          <GoogleSignIn acceptedTerms={formData.accepted_terms} referralCode={formData.referral_code} />

          <p className="text-center mt-6 text-gray-600">
            {t("auth.hasAccount")}{" "}
            <Link to="/login" className="text-rose-700 font-semibold hover:underline" data-testid="login-link">
              {t("auth.login")}
            </Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
};

// Dashboard Page
const DashboardPage = () => {
  const { t } = useTranslation();
  const { user, setUser } = useAuth();
  const [tasks, setTasks] = useState([]);
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [tasksRes, subsRes, userRes] = await Promise.all([
          axios.get(`${API}/tasks`),
          axios.get(`${API}/submissions/my`),
          axios.get(`${API}/auth/me`)
        ]);
        setTasks(tasksRes.data);
        setSubmissions(subsRes.data);
        setUser(userRes.data);
      } catch (error) {
        console.error("Error fetching data:", error);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, [setUser]);

  const getPlatformIcon = (platform) => {
    const icons = {
      youtube: <Youtube className="w-5 h-5" />,
      tiktok: <Music2 className="w-5 h-5" />,
      instagram: <Instagram className="w-5 h-5" />,
      telegram: <Send className="w-5 h-5" />,
      google_maps: <MapPin className="w-5 h-5" />
    };
    return icons[platform] || <ListTodo className="w-5 h-5" />;
  };

  if (loading) {
    return <PageLoader />;
  }

  return (
    <AppShell>
      <main className="max-w-7xl mx-auto px-4 py-8" data-testid="dashboard-page">
        {/* Welcome Section */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-8"
        >
          <h1 className="text-3xl font-bold font-[Fredoka] mb-2">
            {t("dashboard.welcome")}, <DisplayName user={user} name={user?.name} />! 👋
          </h1>
          {user?.trusted_worker && (
            <p className="text-sm font-semibold text-amber-700 mb-2">{t("checkin.trusted")}</p>
          )}
          <p className="text-sm text-gray-600 mb-3">{t(`levels.${user?.level || "newcomer"}`)}</p>
          <div className="card-kawaii p-6 bg-gradient-to-r from-[hsl(var(--primary)/0.3)] to-[hsl(var(--secondary)/0.3)]">
            <div className="flex items-center gap-4">
              <div className="w-16 h-16 bg-white rounded-2xl border-2 border-black flex items-center justify-center">
                <Star className="w-8 h-8 text-yellow-500" />
              </div>
              <div>
                <p className="text-sm text-gray-600">{t("dashboard.balance")}</p>
                <p className="text-4xl font-bold font-[Fredoka]" data-testid="user-balance">
                  {user?.points || 0} <span className="text-xl">{t("dashboard.points")}</span>
                </p>
              </div>
            </div>
          </div>
          <div className="mt-4">
            <PayoutProgress points={user?.points || 0} />
          </div>
          <div className="card-kawaii p-4 bg-white mt-4" data-testid="checkin-card">
            <button
              type="button"
              disabled={!user?.can_checkin}
              onClick={async () => {
                try {
                  const res = await axios.post(`${API}/checkin`);
                  emitCoinDrop(res.data.bonus ?? 0.5);
                  setUser(res.data.user);
                  toast.success("+0.50 zł");
                } catch (error) {
                  toast.error(t("common.error"));
                }
              }}
              className="px-4 py-2 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
              data-testid="claim-daily-bonus"
            >
              {t("checkin.claim")}
            </button>
            {!user?.can_checkin && user?.next_checkin_at && (
              <p className="text-sm text-gray-600 mt-2">{t("checkin.wait")}: {new Date(user.next_checkin_at).toLocaleString()}</p>
            )}
          </div>
          <form
            className="card-kawaii p-4 bg-white mt-4 flex gap-2"
            data-testid="promo-redeem"
            onSubmit={async (e) => {
              e.preventDefault();
              const code = e.target.elements.promo.value;
              try {
                const res = await axios.post(`${API}/promo/redeem`, { code });
                emitCoinDrop(res.data.reward);
                setUser(res.data.user);
                toast.success(`+${res.data.reward} zł`);
              } catch (error) {
                toast.error(error.response?.data?.detail || t("common.error"));
              }
            }}
          >
            <input name="promo" className="flex-1 input-kawaii" placeholder="TaskPayPromo" />
            <button type="submit" className="px-4 py-2 border-2 border-black rounded-xl font-bold">{t("promo.redeem")}</button>
          </form>
          {user?.referral_code && (
            <div className="card-kawaii p-4 bg-white mt-4" data-testid="referral-card">
              <p className="font-semibold mb-1">{t("dashboard.referralTitle")}</p>
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold">{user.referral_code}</span>
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard.writeText(user.referral_code);
                    toast.success(t("dashboard.copied"));
                  }}
                  className="px-3 py-1 bg-green-500 text-white rounded-lg text-sm font-semibold"
                >
                  {t("dashboard.copy")}
                </button>
              </div>
              <div className="flex flex-wrap gap-2 mt-3">
                {(() => {
                  const invite = t("share.invite", { code: user.referral_code });
                  return (
                    <>
                      <a className="px-3 py-1 border-2 border-black rounded-lg text-sm font-semibold" href={`https://t.me/share/url?url=${encodeURIComponent("https://task-pay.eu")}&text=${encodeURIComponent(invite)}`} target="_blank" rel="noreferrer">Telegram</a>
                      <a className="px-3 py-1 border-2 border-black rounded-lg text-sm font-semibold" href={`https://wa.me/?text=${encodeURIComponent(invite)}`} target="_blank" rel="noreferrer">WhatsApp</a>
                      <button type="button" className="px-3 py-1 border-2 border-black rounded-lg text-sm font-semibold" onClick={() => { navigator.clipboard.writeText(invite); toast.success(t("dashboard.copied")); }}>{t("share.copyInvite")}</button>
                    </>
                  );
                })()}
              </div>
              <p className="text-sm text-gray-600 mt-2">{t("dashboard.referralHint")}</p>
            </div>
          )}
        </motion.div>

        <div className="grid lg:grid-cols-2 gap-8">
          {/* Available Tasks */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
          >
            <h2 className="text-xl font-bold font-[Fredoka] mb-4 flex items-center gap-2">
              <ListTodo className="w-5 h-5" />
              {t("dashboard.availableTasks")}
            </h2>
            <div className="space-y-4">
              {tasks.length === 0 ? (
                <p className="text-gray-500">{t("dashboard.noTasks")}</p>
              ) : (
                tasks.slice(0, 5).map(task => (
                  <Link
                    key={task.task_id}
                    to={`/tasks/${task.task_id}`}
                    className="card-kawaii p-4 bg-white flex items-center gap-4 hover:translate-y-[-2px] transition-transform"
                    data-testid={`task-${task.task_id}`}
                  >
                    <div className={`w-12 h-12 rounded-xl border-2 border-black flex items-center justify-center platform-${task.platform}`}>
                      {getPlatformIcon(task.platform)}
                    </div>
                    <div className="flex-1 min-w-0">
                      <h3 className="font-semibold">{task.title}</h3>
                      <p className="text-sm text-gray-500">{t(`tasks.platforms.${task.platform}`)}</p>
                    </div>
                    <div className="text-right">
                      <span className="px-3 py-1 bg-[hsl(var(--accent))] border-2 border-black rounded-full text-sm font-bold">
                        +{task.reward_points} pkt
                      </span>
                    </div>
                  </Link>
                ))
              )}
            </div>
            {tasks.length > 5 && (
              <Link
                to="/tasks"
                className="block mt-4 text-center text-[hsl(var(--primary))] font-semibold hover:underline"
              >
                {t("dashboard.seeAll")}
              </Link>
            )}
          </motion.div>

          {/* Recent Submissions */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
          >
            <h2 className="text-xl font-bold font-[Fredoka] mb-4 flex items-center gap-2">
              <Upload className="w-5 h-5" />
              {t("dashboard.recentSubmissions")}
            </h2>
            <div className="space-y-4">
              {submissions.length === 0 ? (
                <p className="text-gray-500">{t("dashboard.noSubmissions")}</p>
              ) : (
                submissions.slice(0, 5).map(sub => (
                  <div
                    key={sub.submission_id}
                    className="card-kawaii p-4 bg-white"
                    data-testid={`submission-${sub.submission_id}`}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <h3 className="font-semibold">{sub.task_title}</h3>
                        <p className="text-sm text-gray-500">
                          {new Date(sub.created_at).toLocaleDateString()}
                        </p>
                      </div>
                      <span className={`px-3 py-1 border-2 rounded-full text-sm font-semibold status-${sub.status}`}>
                        {t(`tasks.status.${sub.status}`)}
                      </span>
                    </div>
                    {sub.admin_note && sub.status === "rejected" && (
                      <p className="text-sm text-red-600 mt-2">{t("tasks.rejectionReason")}: {sub.admin_note}</p>
                    )}
                    <MapsHoldNote eligibleAt={sub.eligible_for_review_at} />
                  </div>
                ))
              )}
            </div>
          </motion.div>
        </div>
      </main>
    </AppShell>
  );
};

// Tasks Page
const TasksPage = () => {
  const { t } = useTranslation();
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("all");
  const [sort, setSort] = useState("newest");
  const [query, setQuery] = useState("");
  const [showHidden, setShowHidden] = useState(false);
  const config = usePublicConfig();
  const visiblePlatforms = enabledPlatforms(config);

  const loadTasks = useCallback(() => {
    axios.get(`${API}/tasks${showHidden ? "?include_hidden=true" : ""}`)
      .then(res => setTasks(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [showHidden]);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  const getPlatformIcon = (platform) => {
    const icons = {
      youtube: <Youtube className="w-6 h-6" />,
      tiktok: <Music2 className="w-6 h-6" />,
      instagram: <Instagram className="w-6 h-6" />,
      telegram: <Send className="w-6 h-6" />,
      google_maps: <MapPin className="w-6 h-6" />
    };
    return icons[platform] || <ListTodo className="w-6 h-6" />;
  };

  const filteredTasks = (filter === "all" ? tasks : tasks.filter(task => task.platform === filter))
    .filter((task) => {
      const hay = `${task.title} ${task.description} ${task.task_link}`.toLowerCase();
      return hay.includes(query.toLowerCase());
    })
    .slice()
    .sort((a, b) => sort === "highest" ? (b.reward_points - a.reward_points) : String(b.created_at).localeCompare(String(a.created_at)));

  if (loading) {
    return <PageLoader />;
  }

  return (
    <AppShell>
      <main className="max-w-7xl mx-auto px-4 py-8" data-testid="tasks-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("nav.tasks")}</h1>

        {/* Filters */}
        <div className="flex flex-wrap gap-2 mb-8">
          {["all", ...visiblePlatforms].map(platform => (
            <button
              key={platform}
              onClick={() => setFilter(platform)}
              className={`px-4 py-2 rounded-xl border-2 border-black font-medium transition-colors ${
                filter === platform
                  ? "bg-[hsl(var(--primary))]"
                  : "bg-white hover:bg-gray-50"
              }`}
              data-testid={`filter-${platform}`}
            >
              {platform === "all" ? t("tasks.all") : t(`tasks.platforms.${platform}`)}
            </button>
          ))}
        </div>
        <div className="mb-6">
          <select value={sort} onChange={(e) => setSort(e.target.value)} className="input-kawaii" data-testid="task-sort">
            <option value="newest">{t("sort.newest")}</option>
            <option value="highest">{t("sort.highest")}</option>
          </select>
          <input value={query} onChange={(e) => setQuery(e.target.value)} className="input-kawaii ml-2" placeholder={t("search.tasks")} data-testid="task-search" />
          <label className="ml-3 text-sm font-medium">
            <input type="checkbox" checked={showHidden} onChange={(e) => setShowHidden(e.target.checked)} /> {t("tasks.showHidden")}
          </label>
        </div>

        {/* Tasks Grid */}
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredTasks.map((task, i) => (
            <motion.div
              key={task.task_id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05 }}
            >
              <div className="card-kawaii p-6 bg-white" data-testid={`task-card-${task.task_id}`}>
              <Link
                to={`/tasks/${task.task_id}`}
                className="block hover:translate-y-[-4px] transition-transform"
              >
                <div className={`w-14 h-14 rounded-xl border-2 border-black flex items-center justify-center mb-4 platform-${task.platform}`}>
                  {getPlatformIcon(task.platform)}
                </div>
                <h3 className="text-lg font-bold font-[Fredoka] mb-2">{task.title}</h3>
                <p className="text-gray-600 text-sm mb-4 line-clamp-2">{task.description}</p>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-gray-500">{t(`tasks.platforms.${task.platform}`)}</span>
                  <span className="px-4 py-1 bg-[hsl(var(--accent))] border-2 border-black rounded-full font-bold">
                    +{task.reward_points} pkt
                  </span>
                </div>
              </Link>
              <button
                type="button"
                className="mt-3 text-sm font-semibold text-rose-700 hover:underline"
                onClick={async () => {
                  const reason = window.prompt(t("report.reason"));
                  if (!reason) return;
                  try {
                    await axios.post(`${API}/tasks/${task.task_id}/report`, { reason });
                    toast.success(t("common.success"));
                  } catch (error) {
                    toast.error(t("common.error"));
                  }
                }}
              >
                {t("report.button")}
              </button>
              <button
                type="button"
                className="mt-2 ml-3 text-sm font-semibold hover:underline"
                onClick={async () => {
                  await axios.post(`${API}/tasks/${task.task_id}/hide`, { hidden: !task.hidden });
                  loadTasks();
                }}
              >
                {task.hidden ? t("tasks.unhide") : t("tasks.hide")}
              </button>
              </div>
            </motion.div>
          ))}
        </div>

        {filteredTasks.length === 0 && (
          <p className="text-center text-gray-500 py-12">{t("dashboard.noTasks")}</p>
        )}
      </main>
    </AppShell>
  );
};

// Task Detail Page
const TaskDetailPage = () => {
  const { t } = useTranslation();
  const { taskId } = useParams();
  const navigate = useNavigate();
  const [task, setTask] = useState(null);
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    axios.get(`${API}/tasks/${taskId}`)
      .then(res => setTask(res.data))
      .catch(() => navigate("/tasks"))
      .finally(() => setLoading(false));
  }, [taskId, navigate]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      toast.error(t("tasks.uploadScreenshot"));
      return;
    }

    setSubmitting(true);
    const formData = new FormData();
    formData.append("screenshot", file);

    try {
      await axios.post(`${API}/submissions?task_id=${taskId}`, formData, {
        headers: { "Content-Type": "multipart/form-data" }
      });
      emitCoinDrop(task?.reward_points || 1);
      toast.success(t("common.success"));
      navigate("/dashboard");
    } catch (error) {
      const errorDetail = error.response?.data?.detail;
      const errorMsg = typeof errorDetail === 'string' ? errorDetail : t("common.error");
      toast.error(errorMsg);
    } finally {
      setSubmitting(false);
    }
  };

  const getPlatformIcon = (platform) => {
    const icons = {
      youtube: <Youtube className="w-8 h-8" />,
      tiktok: <Music2 className="w-8 h-8" />,
      instagram: <Instagram className="w-8 h-8" />,
      telegram: <Send className="w-8 h-8" />,
      google_maps: <MapPin className="w-8 h-8" />
    };
    return icons[platform] || <ListTodo className="w-8 h-8" />;
  };

  if (loading) {
    return <PageLoader />;
  }

  if (!task) return null;

  return (
    <AppShell>
      <main className="max-w-3xl mx-auto px-4 py-8" data-testid="task-detail-page">
        <button
          onClick={() => navigate(-1)}
          className="flex items-center gap-2 text-gray-600 hover:text-black mb-6"
        >
          ← {t("common.back")}
        </button>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="card-kawaii p-5 sm:p-8 bg-white"
        >
          <div className="flex flex-col sm:flex-row sm:items-start gap-4 mb-6">
            <div className={`w-16 h-16 rounded-xl border-2 border-black flex items-center justify-center platform-${task.platform} shrink-0`}>
              {getPlatformIcon(task.platform)}
            </div>
            <div className="flex-1 min-w-0">
              <h1 className="text-2xl font-bold font-[Fredoka]">{task.title}</h1>
              <p className="text-gray-500">
                {t(`tasks.platforms.${task.platform}`)}
                {task.action_type ? ` • ${t(`tasks.actions.${task.action_type}`)}` : ""}
              </p>
              {task.platform === "google_maps" && (
                <p className="text-sm text-amber-700 mt-2">{t("tasks.mapsHold")}</p>
              )}
            </div>
            <span className="self-start px-4 py-2 bg-[hsl(var(--accent))] border-2 border-black rounded-xl font-bold text-lg">
              +{task.reward_points} pkt
            </span>
          </div>

          <p className="text-gray-700 mb-8 leading-relaxed">{task.description}</p>

          <a
            href={task.task_link}
            target="_blank"
            rel="noopener noreferrer"
            className="block w-full py-4 bg-[hsl(var(--secondary))] border-2 border-black rounded-xl font-bold text-center btn-kawaii mb-8"
            data-testid="task-link"
          >
            {t("tasks.goToTask")} →
          </a>

          <div className="border-t-2 border-gray-200 pt-8">
            <h2 className="text-xl font-bold font-[Fredoka] mb-4">{t("tasks.uploadScreenshot")}</h2>
            
            <form onSubmit={handleSubmit}>
              <div className="border-2 border-dashed border-gray-300 rounded-xl p-8 text-center mb-6">
                <input
                  type="file"
                  accept="image/*"
                  onChange={(e) => setFile(e.target.files[0])}
                  className="hidden"
                  id="screenshot"
                  data-testid="screenshot-input"
                />
                <label
                  htmlFor="screenshot"
                  className="cursor-pointer"
                >
                  {file ? (
                    <div className="flex items-center justify-center gap-2 text-green-600">
                      <Check className="w-6 h-6" />
                      <span className="font-medium">{file.name}</span>
                    </div>
                  ) : (
                    <div>
                      <Upload className="w-12 h-12 mx-auto text-gray-400 mb-2" />
                      <p className="text-gray-500">{t("tasks.chooseFile")}</p>
                    </div>
                  )}
                </label>
              </div>

              <button
                type="submit"
                disabled={submitting || !file}
                className="w-full py-4 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
                data-testid="submit-btn"
              >
                {submitting ? t("common.loading") : t("tasks.submit")}
              </button>
            </form>
          </div>
        </motion.div>
      </main>
    </AppShell>
  );
};

// Withdrawals Page
const WithdrawalsPage = () => {
  const { t } = useTranslation();
  const { user, setUser } = useAuth();
  const [amount, setAmount] = useState("");
  const amountValue = amount === "" ? 0 : parseInt(amount, 10) || 0;
  const [withdrawals, setWithdrawals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [wdRes, userRes] = await Promise.all([
          axios.get(`${API}/withdrawals/my`),
          axios.get(`${API}/auth/me`)
        ]);
        setWithdrawals(wdRes.data);
        setUser(userRes.data);
      } catch (error) {
        console.error(error);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, [setUser]);

  const handleWithdraw = async (e) => {
    e.preventDefault();
    
    if ((user?.payout_method || "").toLowerCase() !== "blik" || !user?.payout_details) {
      toast.error(t("withdrawals.setPayoutFirst"));
      return;
    }

    if (!amount || amountValue < 20) {
      toast.error(t("withdrawals.minAmount"));
      return;
    }

    if (amountValue > user.points) {
      toast.error(t("withdrawals.insufficientBalance"));
      return;
    }

    setSubmitting(true);
    try {
      await axios.post(`${API}/withdrawals`, { amount: amountValue });
      toast.success(t("common.success"));
      const [wdRes, userRes] = await Promise.all([
        axios.get(`${API}/withdrawals/my`),
        axios.get(`${API}/auth/me`)
      ]);
      setWithdrawals(wdRes.data);
      setUser(userRes.data);
      setAmount("");
    } catch (error) {
      const errorDetail = error.response?.data?.detail;
      const errorMsg = typeof errorDetail === 'string' ? errorDetail : t("common.error");
      toast.error(errorMsg);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <PageLoader />;
  }

  return (
    <AppShell>
      <main className="max-w-3xl mx-auto px-4 py-8" data-testid="withdrawals-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-2">{t("withdrawals.title")}</h1>
        <p className="text-gray-600 mb-4">{t("withdrawals.blikOnly")} {t("withdrawals.payoutTime")} {t("withdrawals.rate")}.</p>
        <div className="mb-6"><PayoutProgress points={user?.points || 0} /></div>

        {/* Balance Card */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="card-kawaii p-6 bg-gradient-to-r from-[hsl(var(--primary)/0.3)] to-[hsl(var(--accent)/0.3)] mb-8"
        >
          <p className="text-sm text-gray-600 mb-1">{t("withdrawals.currentBalance")}</p>
          <p className="text-4xl font-bold font-[Fredoka]" data-testid="withdrawal-balance">
            {user?.points || 0} PLN
          </p>
        </motion.div>

        {/* Withdrawal Form */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="card-kawaii p-6 bg-white mb-8"
        >
          <h2 className="text-xl font-bold font-[Fredoka] mb-4">{t("withdrawals.requestWithdrawal")}</h2>
          
          {!user?.payout_method && (
            <div className="p-4 bg-yellow-50 border-2 border-yellow-300 rounded-xl mb-4">
              <p className="text-yellow-700">{t("withdrawals.setPayoutFirst")}</p>
              <Link to="/profile" className="text-rose-700 font-semibold hover:underline">
                {t("withdrawals.goToProfile")}
              </Link>
            </div>
          )}

          <form onSubmit={handleWithdraw}>
            <div className="mb-4">
              <label className="block text-sm font-medium mb-2">{t("withdrawals.amount")} (PLN)</label>
              <input
                type="text"
                inputMode="numeric"
                value={amount}
                onChange={(e) => setAmount(e.target.value.replace(/[^\d]/g, ""))}
                className="w-full input-kawaii"
                placeholder="Min. 20"
                data-testid="withdrawal-amount"
              />
              <p className="text-sm text-gray-500 mt-1">{t("withdrawals.minAmount")}</p>
              {amountValue >= 20 && (
                <div className="mt-3 text-sm space-y-1" data-testid="payout-breakdown">
                  <p>{t("fees.amount")}: {amountValue} zł</p>
                  <p>{t("fees.fee")}</p>
                  <p className="font-bold">{t("fees.net")}: {amountValue - 1} zł</p>
                </div>
              )}
            </div>

            {user?.payout_method && (
              <div className="p-4 bg-gray-50 rounded-xl mb-4">
                <p className="text-sm text-gray-600">{t("withdrawals.payoutMethod")}:</p>
                <p className="font-semibold">{t(`profile.methods.${user.payout_method}`)} - {user.payout_details}</p>
              </div>
            )}

            <div className="p-4 bg-gray-50 border-2 border-gray-200 rounded-xl mb-4">
              <h3 className="font-bold text-sm mb-2">{t("terms.title")}</h3>
              <ul className="text-xs text-gray-600 space-y-1 list-disc list-inside">
                <li>{t("withdrawals.minAmount")}</li>
                <li>{t("withdrawals.payoutTime")}</li>
                <li>{t("withdrawals.blikOnly")}</li>
                <li>{t("withdrawals.rate")}</li>
              </ul>
              <Link to="/terms" className="text-rose-700 text-sm font-semibold hover:underline">{t("nav.terms")}</Link>
            </div>

            <button
              type="submit"
              disabled={submitting || (user?.payout_method || "").toLowerCase() !== "blik" || amountValue < 20 || amountValue > (user?.points || 0)}
              className="w-full py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
              data-testid="withdrawal-submit"
            >
              {submitting ? t("common.loading") : t("withdrawals.requestWithdrawal")}
            </button>
          </form>
        </motion.div>

        {/* Withdrawal History */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
        >
          <h2 className="text-xl font-bold font-[Fredoka] mb-4">{t("withdrawals.history")}</h2>
          
          {withdrawals.length === 0 ? (
            <p className="text-gray-500">{t("withdrawals.noHistory")}</p>
          ) : (
            <div className="space-y-4">
              {withdrawals.map(wd => (
                <div
                  key={wd.withdrawal_id}
                  className="card-kawaii p-4 bg-white"
                  data-testid={`withdrawal-${wd.withdrawal_id}`}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-bold text-lg">{wd.amount} PLN</p>
                      <p className="text-sm text-gray-500">{t("fees.fee")} • {t("fees.net")}: {wd.net_amount ?? (wd.amount - 1)} zł</p>
                      <p className="text-sm text-gray-500">
                        {t(`profile.methods.${wd.payout_method}`)} • {new Date(wd.created_at).toLocaleDateString()}
                      </p>
                    </div>
                    <span className={`px-3 py-1 border-2 rounded-full text-sm font-semibold status-${wd.status}`}>
                      {t(`withdrawals.status.${wd.status}`)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </motion.div>
      </main>
    </AppShell>
  );
};

// Profile Page
const ProfilePage = () => {
  const { t } = useTranslation();
  const { user, setUser } = useAuth();
  const profileConfig = usePublicConfig();
  const [formData, setFormData] = useState({
    name: user?.name || "",
    nickname: user?.nickname || "",
    payout_method: user?.payout_method || "",
    payout_details: user?.payout_details || "",
    email_notifications: Boolean(user?.email_notifications),
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setFormData({
        name: user.name || "",
        nickname: user.nickname || "",
        payout_method: user.payout_method || "",
        payout_details: user.payout_details || "",
        email_notifications: Boolean(user.email_notifications),
      });
    }
  }, [user]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);

    try {
      const payload = {
        name: (formData.name || "").trim(),
        nickname: (formData.nickname || "").trim(),
        payout_details: (formData.payout_details || "").trim(),
        email_notifications: Boolean(formData.email_notifications),
      };
      if (payload.payout_details) {
        payload.payout_method = "blik";
      }
      const response = await axios.put(`${API}/auth/profile`, payload);
      setUser(response.data);
      toast.success(t("common.success"));
    } catch (error) {
      toast.error(apiErrorMessage(error, t));
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <main className="max-w-2xl mx-auto px-4 py-8" data-testid="profile-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("profile.title")}</h1>
        <div className="flex items-center gap-3 mb-4">
          <Avatar user={user} size={64} />
          <div>
            <DisplayName user={user} name={user?.nickname} showRole />
            <SocialLinks config={profileConfig} placement="profile" className="mt-2" />
          </div>
        </div>
        <div className="flex flex-wrap gap-2 mb-4">
          {(user?.achievements || []).map((badge) => (
            <span key={badge} className="px-2 py-1 rounded-full bg-[hsl(var(--accent))] text-xs font-bold">{t(`badges.${badge}`)}</span>
          ))}
        </div>
        <div className="flex gap-2 mb-6">
          <input type="file" accept="image/*" data-testid="avatar-input" onChange={async (e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            const data = new FormData();
            data.append("avatar", file);
            try {
              const res = await axios.post(`${API}/profile/avatar`, data);
              setUser(res.data);
              toast.success(t("common.success"));
            } catch (error) {
              toast.error(apiErrorMessage(error, t));
            }
          }} />
          <button type="button" className="px-3 py-2 border-2 border-black rounded-xl" onClick={async () => {
            try {
              const res = await axios.delete(`${API}/profile/avatar`);
              setUser(res.data);
            } catch (error) {
              toast.error(apiErrorMessage(error, t));
            }
          }}>{t("profile.removeAvatar")}</button>
        </div>
        {user?.role === "owner" && (
          <form
            className="card-kawaii p-4 bg-white mb-6 space-y-3"
            data-testid="owner-rank-preview"
            onSubmit={async (e) => {
              e.preventDefault();
              const style = e.target.elements.nickStyle.value;
              const pin = e.target.elements.pinRank.value;
              try {
                const res = await axios.put(`${API}/admin/users/${user.user_id}/rank-style`, {
                  custom_nick_style: style,
                  leaderboard_pin_rank: pin === "" ? null : Number(pin),
                  leaderboard_hidden: e.target.elements.hideBoard.checked,
                });
                setUser({ ...user, ...res.data });
                toast.success(t("common.success"));
              } catch (error) {
                toast.error(apiErrorMessage(error, t));
              }
            }}
          >
            <h2 className="font-bold font-[Fredoka]">{t("rank.title")}</h2>
            <label className="block text-sm font-medium">{t("rank.style")}</label>
            <select name="nickStyle" defaultValue={user.custom_nick_style || "auto"} className="w-full input-kawaii" data-testid="owner-nick-style">
              <option value="auto">{t("rank.auto")}</option>
              <option value="none">{t("rank.none")}</option>
              <option value="gold">{t("rank.gold")}</option>
              <option value="legend">{t("rank.legend")}</option>
              <option value="diamond">{t("rank.diamond")}</option>
              <option value="crown_diamond">{t("rank.crownDiamond")}</option>
            </select>
            <label className="block text-sm font-medium">{t("rank.pin")}</label>
            <select name="pinRank" defaultValue={user.leaderboard_pin_rank || ""} className="w-full input-kawaii" data-testid="owner-pin-rank">
              <option value="">{t("rank.pinAuto")}</option>
              {[1,2,3,4,5,6,7,8,9,10].map((n) => <option key={n} value={n}>#{n}</option>)}
            </select>
            <label className="flex items-center gap-2 text-sm font-medium">
              <input type="checkbox" name="hideBoard" defaultChecked={Boolean(user.leaderboard_hidden)} />
              {t("rank.hide")}
            </label>
            <button type="submit" className="px-4 py-2 border-2 border-black rounded-xl font-bold">{t("rank.save")}</button>
          </form>
        )}

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="card-kawaii p-5 sm:p-8 bg-white"
        >
          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.email")}</label>
              <input
                type="email"
                value={user?.email || ""}
                disabled
                className="w-full input-kawaii bg-gray-100 cursor-not-allowed"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.name")}</label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="w-full input-kawaii"
                data-testid="profile-name"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">{t("auth.nickname")}</label>
              <input
                type="text"
                value={formData.nickname}
                onChange={(e) => setFormData({ ...formData, nickname: e.target.value })}
                className="w-full input-kawaii"
                data-testid="profile-nickname"
              />
            </div>

            {user?.referral_code && (
              <div>
                <label className="block text-sm font-medium mb-2">{t("profile.referralCode")}</label>
                <div className="flex items-center gap-2">
                  <input type="text" value={user.referral_code} disabled className="w-full input-kawaii bg-gray-100" />
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(user.referral_code);
                      toast.success(t("dashboard.copied"));
                    }}
                    className="px-4 py-2 bg-green-500 text-white rounded-lg font-semibold"
                  >
                    {t("common.copy")}
                  </button>
                </div>
              </div>
            )}

            <div className="border-t-2 border-gray-200 pt-6">
              <h2 className="text-lg font-bold font-[Fredoka] mb-2">{t("profile.emailNotifications")}</h2>
              <label className="flex items-start gap-3 text-sm">
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={Boolean(formData.email_notifications)}
                  onChange={(e) => setFormData({ ...formData, email_notifications: e.target.checked })}
                  data-testid="profile-email-notifications"
                />
                <span>{t("profile.emailNotificationsHint")}</span>
              </label>
            </div>

            <div className="border-t-2 border-gray-200 pt-6">
              <h2 className="text-lg font-bold font-[Fredoka] mb-4">{t("profile.payoutMethod")}</h2>
              <label className="block text-sm font-medium mb-2">{t("profile.payoutDetails")}</label>
              <input
                type="text"
                value={formData.payout_details}
                onChange={(e) => setFormData({ ...formData, payout_method: "blik", payout_details: e.target.value })}
                className="w-full input-kawaii"
                placeholder={t("profile.placeholders.blik")}
                data-testid="payout-details"
              />
            </div>

            <button
              type="submit"
              disabled={saving}
              className="w-full py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
              data-testid="profile-save"
            >
              {saving ? t("common.loading") : t("profile.save")}
            </button>
          </form>
          <form
            className="mt-6 space-y-3"
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await axios.post(`${API}/auth/change-password`, {
                  current_password: e.target.current.value,
                  new_password: e.target.next.value,
                });
                toast.success(t("common.success"));
              } catch (error) {
                toast.error(apiErrorMessage(error, t));
              }
            }}
          >
            <h2 className="font-bold">{t("profile.changePassword")}</h2>
            <input name="current" type="password" className="w-full input-kawaii" placeholder={t("profile.currentPassword")} required />
            <input name="next" type="password" className="w-full input-kawaii" placeholder={t("profile.newPassword")} required minLength={6} />
            <button type="submit" className="px-4 py-2 border-2 border-black rounded-xl font-bold">{t("profile.changePassword")}</button>
          </form>
        </motion.div>
      </main>
    </AppShell>
  );
};

// ==================== ADD TASK PAGE ====================
const AddTaskPage = () => {
  const { t } = useTranslation();
  const { user, setUser } = useAuth();
  const [formData, setFormData] = useState({
    platform: "youtube",
    action_type: "like",
    task_link: "",
    description: "",
    quantity: "",
    price_per_completion: "",
  });
  const [myTasks, setMyTasks] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [paymentInfo, setPaymentInfo] = useState(null);
  const config = usePublicConfig();
  const visiblePlatforms = enabledPlatforms(config);

  const quantityValue = formData.quantity === "" ? 0 : parseInt(formData.quantity, 10) || 0;
  const priceValue = formData.price_per_completion === "" ? 0 : parseInt(formData.price_per_completion, 10) || 0;
  const totalCost = quantityValue * priceValue;

  const fetchData = async () => {
    try {
      const tasksRes = await axios.get(`${API}/my-tasks`);
      setMyTasks(tasksRes.data);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  useEffect(() => {
    if (visiblePlatforms.length && !visiblePlatforms.includes(formData.platform)) {
      const next = visiblePlatforms[0];
      const actions = {
        youtube: ["like", "comment", "subscribe"],
        telegram: ["subscribe", "like", "comment"],
        instagram: ["subscribe", "like", "comment"],
        tiktok: ["subscribe", "like", "comment"],
        facebook: ["subscribe", "like", "comment"],
        znanylekarz: ["review"],
        google_maps: ["review"],
      };
      setFormData((current) => ({ ...current, platform: next, action_type: (actions[next] || ["like"])[0] }));
    }
  }, [visiblePlatforms, formData.platform]);

  const updatePlatform = (platform) => {
    const actions = {
      youtube: ["like", "comment", "subscribe"],
      telegram: ["subscribe", "like", "comment"],
      instagram: ["subscribe", "like", "comment"],
      tiktok: ["subscribe", "like", "comment"],
      facebook: ["subscribe", "like", "comment"],
      znanylekarz: ["review"],
      google_maps: ["review"],
    };
    setFormData({ ...formData, platform, action_type: actions[platform][0] });
  };

  const submitTask = async (payment_method) => {
    if (!formData.task_link || !formData.description || quantityValue < 1 || priceValue < 1) {
      toast.error(t("common.error"));
      return;
    }
    setSubmitting(true);
    try {
      const response = await axios.post(`${API}/my-tasks`, {
        ...formData,
        quantity: quantityValue,
        price_per_completion: priceValue,
        payment_method,
      });
      if (payment_method === "points") {
        toast.success(t("common.success"));
        const me = await axios.get(`${API}/auth/me`);
        setUser(me.data);
        setPaymentInfo(null);
      } else {
        setPaymentInfo(response.data);
      }
      setFormData({
        platform: "youtube",
        action_type: "like",
        task_link: "",
        description: "",
        quantity: "",
        price_per_completion: "",
      });
      fetchData();
    } catch (error) {
      const errorDetail = error.response?.data?.detail;
      toast.error(typeof errorDetail === "string" ? errorDetail : t("common.error"));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <PageLoader />;

  return (
    <AppShell>
      <main className="max-w-4xl mx-auto px-4 py-8 w-full" data-testid="add-task-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-2">{t("addTask.title")}</h1>
        <p className="text-gray-600 mb-8">{t("addTask.subtitle")}</p>

        <div className="grid lg:grid-cols-2 gap-8">
          <div className="card-kawaii p-6 bg-white">
            <form className="space-y-4" onSubmit={(e) => e.preventDefault()}>
              <div>
                <label className="block text-sm font-medium mb-2">{t("addTask.service")}</label>
                <select
                  value={formData.platform}
                  onChange={(e) => updatePlatform(e.target.value)}
                  className="w-full input-kawaii"
                  data-testid="add-task-platform"
                >
                  {visiblePlatforms.map((platform) => (
                    <option key={platform} value={platform}>{t(`tasks.platforms.${platform}`)}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-2">{t("addTask.action")}</label>
                <select
                  value={formData.action_type}
                  onChange={(e) => setFormData({ ...formData, action_type: e.target.value })}
                  className="w-full input-kawaii"
                  data-testid="add-task-action"
                >
                  {(
                    {
                      youtube: ["like", "comment", "subscribe"],
                      telegram: ["subscribe", "like", "comment"],
                      instagram: ["subscribe", "like", "comment"],
                      tiktok: ["subscribe", "like", "comment"],
                      facebook: ["subscribe", "like", "comment"],
                      znanylekarz: ["review"],
                      google_maps: ["review"],
                    }[formData.platform] || ["like"]
                  ).map((action) => (
                    <option key={action} value={action}>{t(`tasks.actions.${action}`)}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium mb-2">{t("addTask.link")}</label>
                <input type="url" value={formData.task_link} onChange={(e) => setFormData({ ...formData, task_link: e.target.value })} className="w-full input-kawaii" placeholder={t("addTask.linkPlaceholder")} required data-testid="add-task-link" />
              </div>
              <div>
                <label className="block text-sm font-medium mb-2">{t("addTask.description")}</label>
                <textarea value={formData.description} onChange={(e) => setFormData({ ...formData, description: e.target.value })} className="w-full input-kawaii min-h-[100px] py-3" required data-testid="add-task-description" />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium mb-2">{t("addTask.quantity")}</label>
                  <input type="text" inputMode="numeric" value={formData.quantity} onChange={(e) => setFormData({ ...formData, quantity: e.target.value.replace(/[^\d]/g, "") })} className="w-full input-kawaii" data-testid="add-task-quantity" />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-2">{t("addTask.price")}</label>
                  <input type="text" inputMode="numeric" value={formData.price_per_completion} onChange={(e) => setFormData({ ...formData, price_per_completion: e.target.value.replace(/[^\d]/g, "") })} className="w-full input-kawaii" data-testid="add-task-price" />
                </div>
              </div>
              <p className="font-semibold">{t("fees.budget")}: {totalCost} zł</p>
              <p className="text-sm">{t("fees.blikFee")}</p>
              <p className="font-semibold">{t("fees.payable")}: {totalCost + 2} zł</p>
              <p className="text-sm text-gray-600">{t("dashboard.balance")}: {user?.points || 0}</p>
              <div className="grid sm:grid-cols-2 gap-3">
                <button type="button" disabled={submitting} onClick={() => submitTask("points")} className="py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50" data-testid="pay-points-btn">
                  {t("addTask.payPoints")}
                </button>
                <button type="button" disabled={submitting} onClick={() => submitTask("blik")} className="py-3 bg-[hsl(var(--secondary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50" data-testid="pay-blik-btn">
                  {t("addTask.payBlik")}
                </button>
              </div>
            </form>

            {paymentInfo && (
              <div className="mt-6 p-4 border-2 border-black rounded-xl bg-[hsl(var(--secondary)/0.25)]" data-testid="blik-payment-box">
                <p className="font-semibold mb-2">{t("addTask.blikPhone")}: {paymentInfo.blik_phone || t("addTask.blikMissing")}</p>
                <p className="text-sm mb-2">{t("addTask.commentCode")}</p>
                <div className="flex items-center gap-2 mb-3">
                  <span className="flex-1 font-mono font-bold bg-white px-3 py-2 rounded border text-center">{paymentInfo.payment_comment}</span>
                  <button type="button" onClick={() => { navigator.clipboard.writeText(paymentInfo.payment_comment); toast.success(t("dashboard.copied")); }} className="px-4 py-2 bg-green-500 text-white rounded-lg font-semibold">
                    {t("common.copy")}
                  </button>
                </div>
                <p className="text-sm">{t("fees.budget")}: {paymentInfo.budget} zł</p>
                <p className="text-sm">{t("fees.blikFee")}</p>
                <p className="font-semibold mb-2">{t("fees.payable")}: {paymentInfo.total_payable} zł</p>
                <p className="font-bold text-red-700">{t("addTask.blikWarning")}</p>
              </div>
            )}
          </div>

          <div>
            <h2 className="text-xl font-bold font-[Fredoka] mb-4">{t("addTask.myTasks")}</h2>
            {myTasks.length === 0 ? (
              <p className="text-gray-500">{t("dashboard.noTasks")}</p>
            ) : (
              <div className="space-y-4">
                {myTasks.map((task) => (
                  <div key={task.task_id} className="card-kawaii p-4 bg-white">
                    <h3 className="font-semibold">{task.title}</h3>
                    <p className="text-sm text-gray-500">{t(`tasks.platforms.${task.platform}`)} • {task.reward_points} pkt • {task.quantity || 1}x</p>
                    {task.status === "pending_payment" && (
                      <p className="text-sm font-semibold text-amber-700 mt-1">{t("addTask.pendingPayment")}: {task.payment_comment}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </main>
    </AppShell>
  );
};

const NotFoundPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();
  return (
    <div className="min-h-screen bg-[hsl(var(--background))] flex items-center justify-center p-4">
      <div className="card-kawaii p-8 bg-white text-center max-w-md w-full">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-3">404</h1>
        <p className="text-gray-600 mb-6">{t("notFound.title")}</p>
        <button
          onClick={() => navigate("/")}
          className="px-6 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii"
        >
          {t("notFound.home")}
        </button>
      </div>
    </div>
  );
};

// ==================== APP ROUTER ====================
function AppRouter() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/faq" element={<FaqPage />} />
      <Route path="/unsubscribe" element={<UnsubscribePage />} />
      <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/tasks" element={<ProtectedRoute><TasksPage /></ProtectedRoute>} />
      <Route path="/tasks/:taskId" element={<ProtectedRoute><TaskDetailPage /></ProtectedRoute>} />
      <Route path="/add-task" element={<ProtectedRoute><AddTaskPage /></ProtectedRoute>} />
      <Route path="/withdrawals" element={<ProtectedRoute><WithdrawalsPage /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
      <Route path="/history" element={<ProtectedRoute><HistoryPage Shell={AppShell} /></ProtectedRoute>} />
      <Route path="/leaderboard" element={<ProtectedRoute><LeaderboardPage Shell={AppShell} /></ProtectedRoute>} />
      <Route path="/support" element={<ProtectedRoute><SupportPage Shell={AppShell} /></ProtectedRoute>} />
      <Route path="/admin/*" element={<ProtectedRoute><AdminRoute><AdminDashboard /></AdminRoute></ProtectedRoute>} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

function MaintenanceGate({ children }) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [config, setConfig] = useState(null);
  useEffect(() => {
    axios.get(`${API}/public/config`).then((res) => setConfig(res.data)).catch(() => setConfig({}));
  }, []);
  const staff = user && (user.role === "owner" || user.role === "admin");
  if (config?.maintenance_mode && !staff) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4" data-testid="maintenance-screen">
        <div className="card-kawaii p-8 bg-white max-w-md text-center">
          <h1 className="text-2xl font-bold mb-3">{t("maintenance.title")}</h1>
          <p>{config.maintenance_message || t("maintenance.default")}</p>
        </div>
      </div>
    );
  }
  return children;
}

function App() {
  return (
    <div>
      <Toaster position="top-right" richColors toastOptions={{ style: { fontFamily: "Nunito, sans-serif" } }} />
      <BrowserRouter>
        <AuthProvider>
          <MaintenanceGate>
            <AppRouter />
          </MaintenanceGate>
          <AnimeMascot />
        </AuthProvider>
      </BrowserRouter>
    </div>
  );
}

export default App;
