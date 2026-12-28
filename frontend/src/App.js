import { useEffect, useState, useRef } from "react";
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
  ChevronRight, Star, Sparkles, Globe, Plus, Phone
} from "lucide-react";
import AdminDashboard from "./pages/AdminDashboard";
import { AuthContext, useAuth } from "./auth";
import { API, clearSessionToken, consumeAuthResponse, getSessionToken } from "./api";

export { useAuth };

const PageLoader = () => (
  <div className="min-h-screen flex items-center justify-center bg-[hsl(var(--background))]">
    <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
  </div>
);

// ==================== AUTH PROVIDER ====================
const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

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
  const { user } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (user && user.role !== "admin") {
      navigate("/dashboard");
      toast.error("Brak dostępu administratora");
    }
  }, [user, navigate]);

  if (!user || user.role !== "admin") return null;

  return children;
};

// ==================== LANGUAGE SELECTOR ====================
const LanguageSelector = () => {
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

  const changeLanguage = (lng) => {
    i18n.changeLanguage(lng);
    localStorage.setItem("language", lng);
    setIsOpen(false);
  };

  return (
    <div className="relative" ref={menuRef}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-2 px-3 py-2 rounded-xl border-2 border-black bg-white hover:bg-gray-50 transition-colors"
        data-testid="language-selector"
        aria-expanded={isOpen}
      >
        <Globe className="w-4 h-4" />
        <span className="font-medium">{i18n.language === "pl" ? "PL" : "UA"}</span>
      </button>

      {isOpen && (
        <div className="absolute right-0 mt-2 w-40 bg-white border-2 border-black rounded-xl shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] overflow-hidden z-50">
          <button
            onClick={() => changeLanguage("pl")}
            className={`w-full px-4 py-2 text-left hover:bg-[hsl(var(--primary)/0.2)] ${i18n.language === "pl" ? "bg-[hsl(var(--primary)/0.3)]" : ""}`}
            data-testid="lang-pl"
          >
            Polski
          </button>
          <button
            onClick={() => changeLanguage("ua")}
            className={`w-full px-4 py-2 text-left hover:bg-[hsl(var(--primary)/0.2)] ${i18n.language === "ua" ? "bg-[hsl(var(--primary)/0.3)]" : ""}`}
            data-testid="lang-ua"
          >
            Українська
          </button>
        </div>
      )}
    </div>
  );
};

// ==================== NAVIGATION ====================
const Navigation = () => {
  const { t } = useTranslation();
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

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

  const navItems = [
    { to: "/dashboard", icon: Home, label: t("nav.dashboard") },
    { to: "/tasks", icon: ListTodo, label: t("nav.tasks") },
    { to: "/add-task", icon: Plus, label: t("nav.addTask") },
    { to: "/withdrawals", icon: Wallet, label: t("nav.withdrawals") },
    { to: "/profile", icon: User, label: t("nav.profile") },
  ];

  if (user?.role === "admin") {
    navItems.push({ to: "/admin", icon: Shield, label: t("nav.admin") });
  }

  const isActive = (path) => location.pathname === path || location.pathname.startsWith(`${path}/`);

  return (
    <nav className="bg-white border-b-2 border-black sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4">
        <div className="flex items-center justify-between h-16 gap-3">
          <Link to="/dashboard" className="flex items-center gap-2 shrink-0">
            <div className="w-10 h-10 bg-[hsl(var(--primary))] rounded-xl border-2 border-black flex items-center justify-center">
              <Sparkles className="w-6 h-6" />
            </div>
            <span className="font-bold text-xl font-[Fredoka]">TaskPay</span>
          </Link>

          <div className="hidden lg:flex items-center gap-1 min-w-0">
            {navItems.map(item => (
              <Link
                key={item.to}
                to={item.to}
                className={`flex items-center gap-2 px-3 py-2 rounded-xl transition-colors font-medium text-sm ${
                  isActive(item.to) ? "bg-[hsl(var(--primary)/0.35)]" : "hover:bg-[hsl(var(--primary)/0.2)]"
                }`}
                data-testid={`nav-${item.to.slice(1)}`}
              >
                <item.icon className="w-4 h-4" />
                {item.label}
              </Link>
            ))}
          </div>

          <div className="flex items-center gap-2 sm:gap-3 shrink-0">
            <div className="flex items-center gap-1.5 px-2.5 sm:px-4 py-2 bg-[hsl(var(--accent))] border-2 border-black rounded-xl">
              <Star className="w-4 h-4" />
              <span className="font-bold text-sm sm:text-base">{user?.points || 0} pkt</span>
            </div>

            <LanguageSelector />

            <button
              onClick={handleLogout}
              className="hidden lg:flex items-center gap-2 px-3 py-2 text-red-600 hover:bg-red-50 rounded-xl transition-colors"
              data-testid="logout-btn"
            >
              <LogOut className="w-4 h-4" />
              {t("nav.logout")}
            </button>

            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="lg:hidden p-2 rounded-xl border-2 border-black"
              data-testid="mobile-menu-btn"
              aria-label="Menu"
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
              className="lg:hidden overflow-hidden border-t-2 border-black"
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
              Zarabiaj wykonując proste zadania w social media. 1 punkt = 1 PLN.
            </p>
          </div>

          <div>
            <h3 className="font-bold font-[Fredoka] mb-4">Kontakt</h3>
            <div className="space-y-3">
              <a
                href="https://instagram.com/stroibat_channel"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 text-gray-600 hover:text-pink-500 transition-colors"
              >
                <Instagram className="w-5 h-5" />
                <span>@stroibat_channel</span>
              </a>
              <a
                href="https://t.me/stroibat_channel"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 text-gray-600 hover:text-blue-500 transition-colors"
              >
                <Send className="w-5 h-5" />
                <span>@stroibat_channel</span>
              </a>
              <a
                href="https://wa.me/48507771305"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 text-gray-600 hover:text-green-500 transition-colors"
              >
                <Phone className="w-5 h-5" />
                <span>+48 507 771 305</span>
              </a>
            </div>
          </div>

          <div>
            <h3 className="font-bold font-[Fredoka] mb-4">Płatności</h3>
            <p className="text-gray-600 text-sm mb-2">
              Akceptujemy płatności przez Revolut:
            </p>
            <a
              href="https://revolut.me/valent59m2"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-block px-4 py-2 bg-[hsl(var(--secondary))] border-2 border-black rounded-xl font-semibold hover:translate-y-[-2px] transition-transform"
            >
              revolut.me/valent59m2
            </a>
          </div>
        </div>

        <div className="border-t border-gray-200 mt-8 pt-4 text-center text-sm text-gray-500">
          © {new Date().getFullYear()} TaskPay. Wszystkie prawa zastrzeżone.
        </div>
      </div>
    </footer>
  );
};

const AppShell = ({ children }) => (
  <div className="min-h-screen bg-[hsl(var(--background))] flex flex-col">
    <Navigation />
    <div className="flex-1">{children}</div>
    <AppFooter />
  </div>
);

// ==================== PAGES ====================

// Landing Page
const LandingPage = () => {
  const { t } = useTranslation();
  const navigate = useNavigate();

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

            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.6, delay: 0.2 }}
              className="relative"
            >
              <div className="card-kawaii p-4 sm:p-6 bg-white">
                <img
                  src="https://images.pexels.com/photos/16887187/pexels-photo-16887187.png"
                  alt="TaskPay"
                  className="w-full h-56 sm:h-64 object-cover rounded-xl border-2 border-black"
                />
              </div>
              <div className="absolute -top-3 -right-2 sm:-top-4 sm:-right-4 w-14 h-14 sm:w-20 sm:h-20 bg-[hsl(var(--secondary))] rounded-2xl border-2 border-black flex items-center justify-center animate-float">
                <Youtube className="w-7 h-7 sm:w-10 sm:h-10 text-red-500" />
              </div>
              <div className="absolute -bottom-3 -left-2 sm:-bottom-4 sm:-left-4 w-12 h-12 sm:w-16 sm:h-16 bg-[hsl(var(--accent))] rounded-2xl border-2 border-black flex items-center justify-center animate-float" style={{ animationDelay: "0.5s" }}>
                <Instagram className="w-6 h-6 sm:w-8 sm:h-8 text-pink-500" />
              </div>
            </motion.div>
          </div>
        </div>
      </section>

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
          <p className="text-gray-500 mb-8">Wykonuj zadania na popularnych platformach</p>
          <div className="flex flex-wrap justify-center gap-6">
            {[
              { icon: Youtube, color: "text-red-500", bg: "bg-red-100" },
              { icon: Music2, color: "text-black", bg: "bg-gray-100" },
              { icon: Instagram, color: "text-pink-500", bg: "bg-pink-100" },
              { icon: Send, color: "text-blue-500", bg: "bg-blue-100" },
              { icon: MapPin, color: "text-green-500", bg: "bg-green-100" },
            ].map((platform, i) => (
              <div
                key={i}
                className={`w-16 h-16 ${platform.bg} rounded-2xl border-2 border-black flex items-center justify-center`}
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
                Zarabiaj wykonując proste zadania w social media. 1 punkt = 1 PLN.
              </p>
            </div>

            {/* Contact */}
            <div>
              <h3 className="font-bold font-[Fredoka] mb-4">Kontakt</h3>
              <div className="space-y-3">
                <a
                  href="https://instagram.com/stroibat_channel"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-3 text-gray-600 hover:text-pink-500 transition-colors"
                >
                  <Instagram className="w-5 h-5" />
                  <span>@stroibat_channel</span>
                </a>
                <a
                  href="https://t.me/stroibat_channel"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-3 text-gray-600 hover:text-blue-500 transition-colors"
                >
                  <Send className="w-5 h-5" />
                  <span>@stroibat_channel</span>
                </a>
                <a
                  href="https://wa.me/48507771305"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-3 text-gray-600 hover:text-green-500 transition-colors"
                >
                  <Phone className="w-5 h-5" />
                  <span>+48 507 771 305</span>
                </a>
              </div>
            </div>

            {/* Payment */}
            <div>
              <h3 className="font-bold font-[Fredoka] mb-4">Płatności</h3>
              <p className="text-gray-600 text-sm">
                Akceptujemy płatności przez Revolut.
              </p>
              <p className="text-gray-500 text-xs mt-2">
                Link do płatności dostępny po rejestracji.
              </p>
            </div>
          </div>

          <div className="border-t border-gray-200 mt-8 pt-4 text-center text-sm text-gray-500">
            © {new Date().getFullYear()} TaskPay. Wszystkie prawa zastrzeżone.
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
    nickname: ""
  });
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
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
            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-[hsl(var(--secondary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
              data-testid="register-submit"
            >
              {loading ? t("common.loading") : t("auth.register")}
            </button>
          </form>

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
            {t("dashboard.welcome")}, {user?.name}! 👋
          </h1>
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
                Zobacz wszystkie zadania →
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

  useEffect(() => {
    axios.get(`${API}/tasks`)
      .then(res => setTasks(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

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

  const filteredTasks = filter === "all" ? tasks : tasks.filter(t => t.platform === filter);

  if (loading) {
    return <PageLoader />;
  }

  return (
    <AppShell>
      <main className="max-w-7xl mx-auto px-4 py-8" data-testid="tasks-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("nav.tasks")}</h1>

        {/* Filters */}
        <div className="flex flex-wrap gap-2 mb-8">
          {["all", "youtube", "tiktok", "instagram", "telegram", "google_maps"].map(platform => (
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
              {platform === "all" ? "Wszystkie" : t(`tasks.platforms.${platform}`)}
            </button>
          ))}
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
              <Link
                to={`/tasks/${task.task_id}`}
                className="card-kawaii p-6 bg-white block hover:translate-y-[-4px] transition-transform"
                data-testid={`task-card-${task.task_id}`}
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
              <p className="text-gray-500">{t(`tasks.platforms.${task.platform}`)}</p>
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
                      <p className="text-gray-500">Kliknij aby wybrać plik</p>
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
    
    if (!user?.payout_method || !user?.payout_details) {
      toast.error(t("withdrawals.setPayoutFirst"));
      return;
    }

    if (!amount || parseInt(amount) < 20) {
      toast.error("Minimalna kwota wypłaty to 20 PLN");
      return;
    }

    if (parseInt(amount) > user.points) {
      toast.error(t("withdrawals.insufficientBalance"));
      return;
    }

    setSubmitting(true);
    try {
      await axios.post(`${API}/withdrawals`, { amount: parseInt(amount) });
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
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("withdrawals.title")}</h1>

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
                Przejdź do profilu →
              </Link>
            </div>
          )}

          <form onSubmit={handleWithdraw}>
            <div className="mb-4">
              <label className="block text-sm font-medium mb-2">{t("withdrawals.amount")} (PLN)</label>
              <input
                type="number"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                min="20"
                max={user?.points || 0}
                className="w-full input-kawaii"
                placeholder="Min. 20 PLN"
                data-testid="withdrawal-amount"
              />
              <p className="text-sm text-gray-500 mt-1">{t("withdrawals.minAmount")}</p>
            </div>

            {user?.payout_method && (
              <div className="p-4 bg-gray-50 rounded-xl mb-4">
                <p className="text-sm text-gray-600">Metoda wypłaty:</p>
                <p className="font-semibold">{t(`profile.methods.${user.payout_method}`)} - {user.payout_details}</p>
              </div>
            )}

            {/* Commission Info */}
            <div className="p-4 bg-orange-50 border-2 border-orange-200 rounded-xl mb-4">
              <p className="text-sm text-orange-700">
                <strong>Uwaga:</strong> Od każdej wypłaty pobieramy prowizję w wysokości <strong>1 PLN</strong>.
                {amount && parseInt(amount) >= 20 && (
                  <span className="block mt-1">
                    Do wypłaty: {parseInt(amount)} PLN → Otrzymasz: <strong>{parseInt(amount) - 1} PLN</strong>
                  </span>
                )}
              </p>
            </div>

            {/* Terms and Conditions */}
            <div className="p-4 bg-gray-50 border-2 border-gray-200 rounded-xl mb-4">
              <h3 className="font-bold text-sm mb-2">Regulamin wypłat:</h3>
              <ul className="text-xs text-gray-600 space-y-1 list-disc list-inside">
                <li>Minimalna kwota wypłaty to 20 PLN</li>
                <li>Od każdej wypłaty pobierana jest prowizja 1 PLN</li>
                <li>Wypłaty realizowane są w ciągu 1-3 dni roboczych</li>
                <li>Dane do wypłaty muszą być prawidłowe - błędne dane mogą opóźnić wypłatę</li>
                <li>Punkty zdobyte nieuczciwymi metodami mogą zostać anulowane</li>
                <li>Administrator ma prawo odmówić wypłaty w przypadku podejrzenia oszustwa</li>
                <li>Składając wniosek o wypłatę, akceptujesz niniejszy regulamin</li>
              </ul>
            </div>

            <button
              type="submit"
              disabled={submitting || !user?.payout_method || parseInt(amount) < 20 || parseInt(amount) > user?.points}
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
  const [formData, setFormData] = useState({
    name: user?.name || "",
    nickname: user?.nickname || "",
    payout_method: user?.payout_method || "",
    payout_details: user?.payout_details || ""
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setFormData({
        name: user.name || "",
        nickname: user.nickname || "",
        payout_method: user.payout_method || "",
        payout_details: user.payout_details || ""
      });
    }
  }, [user]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);

    try {
      const response = await axios.put(`${API}/auth/profile`, formData);
      setUser(response.data);
      toast.success(t("common.success"));
    } catch (error) {
      const errorDetail = error.response?.data?.detail;
      const errorMsg = typeof errorDetail === 'string' ? errorDetail : t("common.error");
      toast.error(errorMsg);
    } finally {
      setSaving(false);
    }
  };

  const getPlaceholder = () => {
    switch (formData.payout_method) {
      case "blik": return t("profile.placeholders.blik");
      case "paypal": return t("profile.placeholders.paypal");
      case "revolut": return t("profile.placeholders.revolut");
      default: return "";
    }
  };

  return (
    <AppShell>
      <main className="max-w-2xl mx-auto px-4 py-8" data-testid="profile-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("profile.title")}</h1>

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

            <div className="border-t-2 border-gray-200 pt-6">
              <h2 className="text-lg font-bold font-[Fredoka] mb-4">{t("profile.payoutMethod")}</h2>
              
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-4">
                {["blik", "paypal", "revolut"].map(method => (
                  <button
                    key={method}
                    type="button"
                    onClick={() => setFormData({ ...formData, payout_method: method })}
                    className={`py-3 px-4 rounded-xl border-2 border-black font-semibold transition-colors ${
                      formData.payout_method === method
                        ? "bg-[hsl(var(--primary))]"
                        : "bg-white hover:bg-gray-50"
                    }`}
                    data-testid={`payout-${method}`}
                  >
                    {t(`profile.methods.${method}`)}
                  </button>
                ))}
              </div>

              {formData.payout_method && (
                <div>
                  <label className="block text-sm font-medium mb-2">{t("profile.payoutDetails")}</label>
                  <input
                    type="text"
                    value={formData.payout_details}
                    onChange={(e) => setFormData({ ...formData, payout_details: e.target.value })}
                    className="w-full input-kawaii"
                    placeholder={getPlaceholder()}
                    data-testid="payout-details"
                  />
                </div>
              )}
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
        </motion.div>
      </main>
    </AppShell>
  );
};

// ==================== ADD TASK PAGE (User submits task request) ====================
const AddTaskPage = () => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    platform: "youtube",
    reward_points: 5,
    task_link: "",
    payment_amount: 10
  });
  const [myRequests, setMyRequests] = useState([]);
  const [myTasks, setMyTasks] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("tasks"); // "tasks" or "requests"

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      const [requestsRes, tasksRes] = await Promise.all([
        axios.get(`${API}/task-requests/my`),
        axios.get(`${API}/my-tasks`)
      ]);
      setMyRequests(requestsRes.data);
      setMyTasks(tasksRes.data);
    } catch (error) {
      console.error(error);
    } finally {
      setLoading(false);
    }
  };

  const handlePauseTask = async (taskId) => {
    try {
      await axios.put(`${API}/my-tasks/${taskId}/pause`);
      toast.success("Status zadania zmieniony");
      fetchData();
    } catch (error) {
      toast.error("Wystąpił błąd");
    }
  };

  const handleDeleteTask = async (taskId) => {
    if (!window.confirm("Czy na pewno chcesz usunąć to zadanie?")) return;
    try {
      await axios.delete(`${API}/my-tasks/${taskId}`);
      toast.success("Zadanie usunięte");
      fetchData();
    } catch (error) {
      toast.error("Wystąpił błąd");
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (formData.payment_amount < 10) {
      toast.error("Minimalna kwota to 10 PLN");
      return;
    }

    setSubmitting(true);
    try {
      await axios.post(`${API}/task-requests`, formData);
      toast.success("Zgłoszenie wysłane! Pamiętaj o płatności przez Revolut.");
      setFormData({
        title: "",
        description: "",
        platform: "youtube",
        reward_points: 5,
        task_link: "",
        payment_amount: 10
      });
      // Refresh requests
      const res = await axios.get(`${API}/task-requests/my`);
      setMyRequests(res.data);
    } catch (error) {
      const errorDetail = error.response?.data?.detail;
      const errorMsg = typeof errorDetail === 'string' ? errorDetail : "Wystąpił błąd";
      toast.error(errorMsg);
    } finally {
      setSubmitting(false);
    }
  };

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
      <main className="max-w-4xl mx-auto px-4 py-8 w-full" data-testid="add-task-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-2">{t("addTask.title")}</h1>
        <p className="text-gray-600 mb-8">{t("addTask.subtitle")}</p>

        <div className="grid lg:grid-cols-2 gap-8">
          {/* Form */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="card-kawaii p-6 bg-white"
          >
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-2">Tytuł zadania</label>
                <input
                  type="text"
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                  className="w-full input-kawaii"
                  placeholder="np. Polub mój film na YouTube"
                  required
                  data-testid="add-task-title"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-2">Opis</label>
                <textarea
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  className="w-full input-kawaii min-h-[100px] py-3"
                  placeholder="Opisz dokładnie co użytkownik ma zrobić..."
                  required
                  data-testid="add-task-description"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-2">Platforma</label>
                <select
                  value={formData.platform}
                  onChange={(e) => setFormData({ ...formData, platform: e.target.value })}
                  className="w-full input-kawaii"
                  data-testid="add-task-platform"
                >
                  <option value="youtube">YouTube</option>
                  <option value="tiktok">TikTok</option>
                  <option value="instagram">Instagram</option>
                  <option value="telegram">Telegram</option>
                  <option value="google_maps">Google Maps</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-2">Link do zadania</label>
                <input
                  type="url"
                  value={formData.task_link}
                  onChange={(e) => setFormData({ ...formData, task_link: e.target.value })}
                  className="w-full input-kawaii"
                  placeholder="https://..."
                  required
                  data-testid="add-task-link"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium mb-2">Nagroda za wykonanie (pkt)</label>
                  <input
                    type="number"
                    value={formData.reward_points}
                    onChange={(e) => setFormData({ ...formData, reward_points: parseInt(e.target.value) || 1 })}
                    className="w-full input-kawaii"
                    min="1"
                    required
                    data-testid="add-task-reward"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-2">Twoja płatność (PLN)</label>
                  <input
                    type="number"
                    value={formData.payment_amount}
                    onChange={(e) => setFormData({ ...formData, payment_amount: parseInt(e.target.value) || 10 })}
                    className="w-full input-kawaii"
                    min="10"
                    required
                    data-testid="add-task-payment"
                  />
                </div>
              </div>

              {/* Payment Instructions */}
              <div className="p-4 bg-[hsl(var(--secondary)/0.3)] border-2 border-[hsl(var(--secondary))] rounded-xl">
                <h3 className="font-bold mb-3">Instrukcja płatności:</h3>

                <div className="mb-3 p-3 bg-white rounded-lg border-2 border-gray-200">
                  <p className="text-sm mb-2">
                    <span className="text-lg font-bold text-gray-400 mr-2">1.</span>
                    Skopiuj swój nick:
                  </p>
                  <div className="flex items-center gap-2">
                    <span className="flex-1 min-w-0 font-mono bg-gray-100 px-3 py-2 rounded border text-center font-bold whitespace-nowrap overflow-hidden text-ellipsis">
                      @{user?.nickname || "twoj_nick"}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard.writeText(`@${user?.nickname || "twoj_nick"}`);
                        toast.success("Nick skopiowany!");
                      }}
                      className="shrink-0 px-4 py-2 bg-green-500 text-white rounded-lg font-semibold hover:bg-green-600 flex items-center justify-center gap-1"
                      data-testid="copy-nick-btn"
                    >
                      <Check className="w-4 h-4" />
                      Kopiuj
                    </button>
                  </div>
                </div>

                {/* Step 2 - Pay */}
                <div className="flex items-center gap-2 mb-3">
                  <span className="text-2xl font-bold text-gray-400">2.</span>
                  <span className="text-sm flex-1">Kliknij "Wpłać" i wklej nick w komentarzu:</span>
                </div>
                
                {/* Pay Now Button */}
                <a
                  href="https://revolut.me/valent59m2"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="w-full py-4 bg-blue-500 text-white border-2 border-black rounded-xl font-bold btn-kawaii flex items-center justify-center gap-2 hover:bg-blue-600 text-lg mb-3"
                  data-testid="pay-now-btn"
                >
                  <Wallet className="w-6 h-6" />
                  Wpłać {formData.payment_amount} PLN - Revolut
                </a>

                {/* Step 3 */}
                <div className="flex items-center gap-2 text-sm text-gray-600">
                  <span className="text-2xl font-bold text-gray-400">3.</span>
                  <span>Po wpłacie kliknij "Wyślij zgłoszenie" - administrator zatwierdzi po weryfikacji</span>
                </div>
              </div>

              {/* Commission Info */}
              <div className="p-4 bg-orange-50 border-2 border-orange-200 rounded-xl">
                <p className="text-sm text-orange-700">
                  <strong>Prowizja:</strong> Od każdej płatności pobieramy prowizję w wysokości <strong>1 PLN</strong>.
                  {formData.payment_amount >= 10 && (
                    <span className="block mt-2 text-base">
                      Wpłacasz: <strong>{formData.payment_amount} PLN</strong> → 
                      Do zadania trafi: <strong className="text-green-700">{formData.payment_amount - 1} PLN</strong>
                    </span>
                  )}
                </p>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50 flex items-center justify-center gap-2"
                data-testid="add-task-submit"
              >
                <Plus className="w-5 h-5" />
                {submitting ? "Wysyłanie..." : "Wyślij zgłoszenie"}
              </button>
            </form>
          </motion.div>

          {/* My Tasks & Requests */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
          >
            {/* Tabs */}
            <div className="flex flex-wrap gap-2 mb-4">
              <button
                onClick={() => setActiveTab("tasks")}
                className={`px-4 py-2 rounded-xl border-2 border-black font-semibold ${
                  activeTab === "tasks" ? "bg-[hsl(var(--primary))]" : "bg-white"
                }`}
              >
                Moje zadania ({myTasks.length})
              </button>
              <button
                onClick={() => setActiveTab("requests")}
                className={`px-4 py-2 rounded-xl border-2 border-black font-semibold ${
                  activeTab === "requests" ? "bg-[hsl(var(--primary))]" : "bg-white"
                }`}
              >
                Zgłoszenia ({myRequests.length})
              </button>
            </div>

            {/* My Active Tasks */}
            {activeTab === "tasks" && (
              <div>
                {myTasks.length === 0 ? (
                  <p className="text-gray-500">Nie masz jeszcze żadnych aktywnych zadań. Dodaj zadanie i poczekaj na akceptację admina.</p>
                ) : (
                  <div className="space-y-4">
                    {myTasks.map(task => (
                      <div key={task.task_id} className="card-kawaii p-4 bg-white" data-testid={`my-task-${task.task_id}`}>
                        <div className="flex items-start gap-3">
                          <div className={`w-12 h-12 rounded-lg border-2 border-black flex items-center justify-center platform-${task.platform}`}>
                            {getPlatformIcon(task.platform)}
                          </div>
                          <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                              <h3 className="font-semibold">{task.title}</h3>
                              {!task.is_active && (
                                <span className="px-2 py-0.5 bg-yellow-100 text-yellow-700 rounded text-xs font-semibold">
                                  PAUZA
                                </span>
                              )}
                            </div>
                            <p className="text-sm text-gray-500 mb-2">{task.reward_points} pkt nagrody</p>
                            
                            {/* Stats */}
                            <div className="flex gap-4 text-sm">
                              <div className="flex items-center gap-1">
                                <Check className="w-4 h-4 text-green-500" />
                                <span><strong>{task.completions || 0}</strong> wykonanych</span>
                              </div>
                              <div className="flex items-center gap-1">
                                <Upload className="w-4 h-4 text-yellow-500" />
                                <span><strong>{task.pending_submissions || 0}</strong> oczekuje</span>
                              </div>
                            </div>
                          </div>
                          
                          {/* Actions */}
                          <div className="flex flex-col sm:flex-row gap-2">
                            <button
                              onClick={() => handlePauseTask(task.task_id)}
                              className={`px-3 py-2 rounded-lg font-semibold text-sm border-2 border-black ${
                                task.is_active 
                                  ? "bg-yellow-100 text-yellow-700 hover:bg-yellow-200" 
                                  : "bg-green-100 text-green-700 hover:bg-green-200"
                              }`}
                              data-testid={`pause-task-${task.task_id}`}
                            >
                              {task.is_active ? "Pauza" : "Wznów"}
                            </button>
                            <button
                              onClick={() => handleDeleteTask(task.task_id)}
                              className="px-3 py-2 bg-red-100 text-red-600 rounded-lg font-semibold text-sm border-2 border-black hover:bg-red-200"
                              data-testid={`delete-task-${task.task_id}`}
                            >
                              Usuń
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* My Requests (pending approval) */}
            {activeTab === "requests" && (
              <div>
                {myRequests.length === 0 ? (
                  <p className="text-gray-500">Nie masz jeszcze żadnych zgłoszeń</p>
                ) : (
                  <div className="space-y-4">
                    {myRequests.map(req => (
                      <div key={req.request_id} className="card-kawaii p-4 bg-white" data-testid={`my-request-${req.request_id}`}>
                        <div className="flex items-start gap-3">
                          <div className={`w-10 h-10 rounded-lg border-2 border-black flex items-center justify-center platform-${req.platform}`}>
                            {getPlatformIcon(req.platform)}
                          </div>
                          <div className="flex-1">
                            <h3 className="font-semibold">{req.title}</h3>
                            <p className="text-sm text-gray-500">
                              Wpłata: {req.payment_amount} PLN → Netto: {req.net_amount || (req.payment_amount - 1)} PLN • {req.reward_points} pkt nagrody
                            </p>
                          </div>
                          <span className={`px-3 py-1 border-2 rounded-full text-sm font-semibold status-${req.status}`}>
                            {req.status === "pending" ? "Oczekuje" : req.status === "approved" ? "Zaakceptowane" : "Odrzucone"}
                          </span>
                        </div>
                        {req.admin_note && (
                          <p className="text-sm text-gray-600 mt-2 pl-13">Uwaga admina: {req.admin_note}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </motion.div>
        </div>
      </main>
    </AppShell>
  );
};

const NotFoundPage = () => {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen bg-[hsl(var(--background))] flex items-center justify-center p-4">
      <div className="card-kawaii p-8 bg-white text-center max-w-md w-full">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-3">404</h1>
        <p className="text-gray-600 mb-6">Ta strona nie istnieje.</p>
        <button
          onClick={() => navigate("/")}
          className="px-6 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii"
        >
          Wróć na stronę główną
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
      <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/tasks" element={<ProtectedRoute><TasksPage /></ProtectedRoute>} />
      <Route path="/tasks/:taskId" element={<ProtectedRoute><TaskDetailPage /></ProtectedRoute>} />
      <Route path="/add-task" element={<ProtectedRoute><AddTaskPage /></ProtectedRoute>} />
      <Route path="/withdrawals" element={<ProtectedRoute><WithdrawalsPage /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
      <Route path="/admin/*" element={<ProtectedRoute><AdminRoute><AdminDashboard /></AdminRoute></ProtectedRoute>} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

function App() {
  return (
    <div>
      <Toaster position="top-right" richColors toastOptions={{ style: { fontFamily: "Nunito, sans-serif" } }} />
      <BrowserRouter>
        <AuthProvider>
          <AppRouter />
        </AuthProvider>
      </BrowserRouter>
    </div>
  );
}

export default App;
