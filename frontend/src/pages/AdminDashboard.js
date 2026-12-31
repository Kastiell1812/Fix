import { useState, useEffect, useCallback } from "react";
import { Routes, Route, Link, useNavigate, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import axios from "axios";
import { motion } from "framer-motion";
import { toast } from "sonner";
import {
  Users, ListTodo, Upload, Wallet, LayoutDashboard,
  Plus, Edit, Trash2, Check, X, ChevronLeft,
  Youtube, Music2, Instagram, Send, MapPin, Sparkles,
  FileText, Coins, Settings, Mail
} from "lucide-react";
import { useAuth } from "../auth";
import { isManagerRole, canReviewSubmissions, PLATFORMS, PLATFORM_LABELS, PLATFORM_ACTIONS } from "../catalog";
import ThemeToggle from "../components/ThemeToggle";
import LanguageSelector from "../components/LanguageSelector";
import DisplayName from "../components/DisplayName";

const BACKEND_URL = (process.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");
const API = `${BACKEND_URL}/api`;

// Admin Navigation
const AdminNav = () => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const manager = isManagerRole(user?.role);

  const navItems = manager
    ? [
        { to: "/admin", icon: LayoutDashboard, label: t("admin.dashboard"), exact: true },
        { to: "/admin/blik-payments", icon: FileText, label: t("admin.blikPayments") },
        { to: "/admin/tasks", icon: ListTodo, label: t("admin.tasks") },
        { to: "/admin/submissions", icon: Upload, label: t("admin.submissions") },
        { to: "/admin/users", icon: Users, label: t("admin.users") },
        { to: "/admin/withdrawals", icon: Wallet, label: t("admin.withdrawals") },
        { to: "/admin/settings", icon: Settings, label: t("admin.settings") },
        { to: "/admin/reports", icon: FileText, label: t("admin.reports") },
        { to: "/admin/support", icon: Users, label: t("admin.support") },
        { to: "/admin/transactions", icon: Coins, label: t("admin.transactions") },
        { to: "/admin/promos", icon: FileText, label: t("admin.promos") },
        { to: "/admin/blacklist", icon: FileText, label: t("admin.blacklist") },
        ...(user?.role === "owner" ? [{ to: "/admin/audit", icon: FileText, label: t("admin.audit") }] : []),
      ]
    : [
        { to: "/admin/submissions", icon: Upload, label: t("admin.submissions") },
      ];

  const isActive = (path, exact) => {
    if (exact) return location.pathname === path;
    return location.pathname.startsWith(path);
  };

  return (
    <nav className="bg-white border-b-2 border-black sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4">
        <div className="flex items-center justify-between h-16 gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <Link to="/dashboard" className="flex items-center gap-2 text-gray-600 hover:text-black shrink-0">
              <ChevronLeft className="w-5 h-5" />
              <span className="hidden sm:inline whitespace-nowrap">{t("admin.userPanel")}</span>
            </Link>
            <div className="h-6 w-px bg-gray-300 hidden sm:block"></div>
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-8 h-8 bg-red-100 rounded-lg border-2 border-black flex items-center justify-center shrink-0">
                <Sparkles className="w-5 h-5 text-red-500" />
              </div>
              <span className="font-bold font-[Fredoka] truncate">{t("nav.admin")}</span>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <ThemeToggle />
            <LanguageSelector />
            <button
              onClick={() => navigate("/dashboard")}
              className="px-3 sm:px-4 py-2 bg-gray-100 border-2 border-black rounded-lg font-medium hover:bg-gray-200 transition-colors shrink-0 whitespace-nowrap"
            >
              {t("admin.exit")}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:flex lg:flex-wrap gap-2 pb-3">
          {navItems.map(item => (
            <Link
              key={item.to}
              to={item.to}
              title={item.label}
              className={`flex items-center justify-center lg:justify-start gap-2 px-3 py-2.5 rounded-xl font-medium transition-colors text-center ${
                isActive(item.to, item.exact)
                  ? "bg-[hsl(var(--primary)/0.3)]"
                  : "bg-gray-100 hover:bg-gray-50"
              }`}
              data-testid={`admin-nav-${item.to.split("/").pop() || "dashboard"}`}
            >
              <item.icon className="w-4 h-4 shrink-0" />
              <span className="text-sm leading-tight">{item.label}</span>
            </Link>
          ))}
        </div>
      </div>
    </nav>
  );
};

// Admin Dashboard Overview
const AdminOverview = () => {
  const { t } = useTranslation();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    axios.get(`${API}/admin/stats`)
      .then(res => setStats(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  const statCards = [
    { label: t("admin.stats.totalUsers"), value: stats?.total_users || 0, color: "primary", icon: Users },
    { label: t("admin.stats.activeTasks"), value: stats?.total_tasks || 0, color: "secondary", icon: ListTodo },
    { label: t("admin.stats.pendingSubmissions"), value: stats?.pending_submissions || 0, color: "accent", icon: Upload },
    { label: t("admin.stats.pendingWithdrawals"), value: stats?.pending_withdrawals || 0, color: "destructive", icon: Wallet },
    { label: t("admin.stats.pendingTaskRequests"), value: stats?.pending_task_requests || 0, color: "secondary", icon: FileText },
    { label: t("admin.stats.pendingBlik"), value: stats?.pending_blik || 0, color: "accent", icon: Wallet },
  ];

  return (
    <div data-testid="admin-overview">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.dashboard")}</h1>
      
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {statCards.map((stat, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.1 }}
            className="card-kawaii p-6 bg-white"
            data-testid={`stat-${stat.label.toLowerCase().replace(/\s/g, "-")}`}
          >
            <div className={`w-12 h-12 rounded-xl border-2 border-black flex items-center justify-center mb-4 bg-[hsl(var(--${stat.color})/0.3)]`}>
              <stat.icon className="w-6 h-6" />
            </div>
            <p className="text-3xl font-bold font-[Fredoka]">{stat.value}</p>
            <p className="text-gray-600 text-sm">{stat.label}</p>
          </motion.div>
        ))}
      </div>
    </div>
  );
};

// Admin Tasks Management
const AdminTasks = () => {
  const { t } = useTranslation();
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editingTask, setEditingTask] = useState(null);
  const [formData, setFormData] = useState({
    title: "",
    description: "",
    platform: "youtube",
    action_type: "like",
    reward_points: "5",
    quantity: "10",
    task_link: ""
  });
  const [enabledPlatforms, setEnabledPlatforms] = useState(PLATFORMS);
  const [notifyTask, setNotifyTask] = useState(null);
  const [notifyForce, setNotifyForce] = useState(false);
  const [notifySending, setNotifySending] = useState(false);
  const [notifyResult, setNotifyResult] = useState(null);

  useEffect(() => {
    fetchTasks();
    axios.get(`${API}/settings`).then((res) => {
      const next = res.data.enabled_platforms?.length ? res.data.enabled_platforms : PLATFORMS;
      setEnabledPlatforms(next);
      setFormData((current) => ({
        ...current,
        platform: next.includes(current.platform) ? current.platform : next[0],
        action_type: (PLATFORM_ACTIONS[next.includes(current.platform) ? current.platform : next[0]] || ["like"])[0],
      }));
    }).catch(() => {});
  }, []);

  const fetchTasks = () => {
    axios.get(`${API}/admin/tasks`)
      .then(res => setTasks(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...formData,
        reward_points: parseInt(formData.reward_points, 10) || 1,
        quantity: parseInt(formData.quantity, 10) || 1,
      };
      if (editingTask) {
        await axios.put(`${API}/admin/tasks/${editingTask.task_id}`, payload);
        toast.success(t("common.success"));
      } else {
        const created = await axios.post(`${API}/admin/tasks`, payload);
        toast.success(t("common.success"));
        setShowModal(false);
        setEditingTask(null);
        setFormData({ title: "", description: "", platform: "youtube", action_type: "like", reward_points: "5", quantity: "10", task_link: "" });
        fetchTasks();
        if (created.data?.notification) {
          setNotifyTask(created.data);
          setNotifyResult(created.data.notification);
          setNotifyForce(false);
        } else if (created.data?.task_id) {
          setNotifyTask(created.data);
          setNotifyResult(null);
          setNotifyForce(false);
        }
        return;
      }
      setShowModal(false);
      setEditingTask(null);
      setFormData({ title: "", description: "", platform: "youtube", action_type: "like", reward_points: "5", quantity: "10", task_link: "" });
      fetchTasks();
    } catch (error) {
      const detail = error.response?.data?.detail;
      toast.error(typeof detail === "string" && detail ? detail : t("common.error"));
    }
  };

  const handleDelete = async (taskId) => {
    if (!window.confirm(t("admin.confirmDeleteTask"))) return;
    try {
      await axios.delete(`${API}/admin/tasks/${taskId}`);
      toast.success(t("common.success"));
      fetchTasks();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  const openNotifyDialog = (task) => {
    setNotifyTask(task);
    setNotifyResult(null);
    setNotifyForce(Boolean(task.notified_at));
  };

  const sendTaskNotification = async () => {
    if (!notifyTask?.task_id) return;
    setNotifySending(true);
    try {
      const response = await axios.post(`${API}/admin/tasks/${notifyTask.task_id}/notify`, {
        force: Boolean(notifyForce || notifyTask.notified_at),
      });
      setNotifyResult(response.data);
      toast.success(t("admin.notifyResult", {
        sent: response.data.sent ?? 0,
        failed: response.data.failed ?? 0,
      }));
      fetchTasks();
    } catch (error) {
      const detail = error.response?.data?.detail;
      if (error.response?.status === 409) {
        setNotifyForce(true);
        toast.error(t("admin.notifyAlreadySent"));
      } else if (typeof detail === "string" && detail) {
        toast.error(detail);
      } else if (detail?.message) {
        toast.error(detail.message);
      } else {
        toast.error(t("common.error"));
      }
    } finally {
      setNotifySending(false);
    }
  };

  const openEditModal = (task) => {
    setEditingTask(task);
    setFormData({
      title: task.title,
      description: task.description,
      platform: task.platform,
      action_type: task.action_type || "like",
      reward_points: String(task.reward_points ?? ""),
      quantity: String(task.quantity ?? ""),
      task_link: task.task_link
    });
    setShowModal(true);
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
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div data-testid="admin-tasks">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <h1 className="text-3xl font-bold font-[Fredoka]">{t("admin.tasks")}</h1>
        <button
          onClick={() => {
            setEditingTask(null);
            setFormData({ title: "", description: "", platform: "youtube", action_type: "like", reward_points: "5", quantity: "10", task_link: "" });
            setShowModal(true);
          }}
          className="flex items-center gap-2 px-4 py-2 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii"
          data-testid="create-task-btn"
        >
          <Plus className="w-5 h-5" />
          {t("admin.createTask")}
        </button>
      </div>

      <div className="space-y-4">
        {tasks.map(task => (
          <div key={task.task_id} className="card-kawaii p-4 bg-white" data-testid={`admin-task-${task.task_id}`}>
            <div className="flex flex-col sm:flex-row sm:items-center gap-4">
              <div className={`w-12 h-12 rounded-xl border-2 border-black flex items-center justify-center platform-${task.platform} shrink-0`}>
                {getPlatformIcon(task.platform)}
              </div>
              <div className="flex-1 min-w-0">
                <h3 className="font-bold">{task.title}</h3>
                <p className="text-sm text-gray-500">{task.platform} • {task.reward_points} pkt</p>
                {task.notified_at && (
                  <p className="text-xs text-gray-500 mt-1">{t("admin.notifiedAt", { date: new Date(task.notified_at).toLocaleString() })}</p>
                )}
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className={`px-3 py-1 rounded-full text-sm ${task.is_active ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-500"}`}>
                  {task.is_active ? t("admin.active") : t("admin.inactive")}
                </span>
                <button
                  onClick={() => openNotifyDialog(task)}
                  className="flex items-center gap-1 px-3 py-2 border-2 border-black rounded-lg text-sm font-semibold hover:bg-gray-50"
                  data-testid={`notify-task-${task.task_id}`}
                >
                  <Mail className="w-4 h-4" />
                  {t("admin.notifyUsers")}
                </button>
                <button
                  onClick={() => openEditModal(task)}
                  className="p-2 hover:bg-gray-100 rounded-lg"
                  data-testid={`edit-task-${task.task_id}`}
                >
                  <Edit className="w-5 h-5" />
                </button>
                <button
                  onClick={() => handleDelete(task.task_id)}
                  className="p-2 hover:bg-red-100 text-red-500 rounded-lg"
                  data-testid={`delete-task-${task.task_id}`}
                >
                  <Trash2 className="w-5 h-5" />
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            className="card-kawaii p-6 bg-white w-full max-w-lg max-h-[90vh] overflow-y-auto"
          >
            <h2 className="text-xl font-bold font-[Fredoka] mb-4">
              {editingTask ? t("admin.editTask") : t("admin.createTask")}
            </h2>
            
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-2">{t("admin.title")}</label>
                <input
                  type="text"
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                  className="w-full input-kawaii"
                  required
                  data-testid="task-title-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">{t("admin.description")}</label>
                <textarea
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  className="w-full input-kawaii min-h-[100px] py-3"
                  required
                  data-testid="task-description-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">{t("admin.platform")}</label>
                <select
                  value={formData.platform}
                  onChange={(e) => {
                    const platform = e.target.value;
                    setFormData({ ...formData, platform, action_type: (PLATFORM_ACTIONS[platform] || ["like"])[0] });
                  }}
                  className="w-full input-kawaii"
                  data-testid="task-platform-select"
                >
                  {enabledPlatforms.map((platform) => (
                    <option key={platform} value={platform}>{PLATFORM_LABELS[platform] || platform}</option>
                  ))}
                </select>
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">{t("admin.rewardPoints")}</label>
                <input
                  type="text"
                  inputMode="numeric"
                  value={formData.reward_points}
                  onChange={(e) => setFormData({ ...formData, reward_points: e.target.value.replace(/[^\d]/g, "") })}
                  className="w-full input-kawaii"
                  required
                  data-testid="task-reward-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">{t("admin.taskLink")}</label>
                <input
                  type="url"
                  value={formData.task_link}
                  onChange={(e) => setFormData({ ...formData, task_link: e.target.value })}
                  className="w-full input-kawaii"
                  placeholder="https://..."
                  required
                  data-testid="task-link-input"
                />
              </div>
              
              <div className="flex gap-3 pt-4">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="flex-1 py-3 bg-gray-100 rounded-xl font-bold"
                >
                  {t("common.cancel")}
                </button>
                <button
                  type="submit"
                  className="flex-1 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii"
                  data-testid="task-submit-btn"
                >
                  {t("common.save")}
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}

      {notifyTask && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4" data-testid="notify-dialog">
          <div className="card-kawaii p-6 bg-white w-full max-w-lg">
            <h2 className="text-xl font-bold font-[Fredoka] mb-3">{t("admin.notifyUsers")}</h2>
            <p className="text-sm text-gray-600 mb-3">{notifyTask.title}</p>
            {notifyTask.notified_at && !notifyResult && (
              <p className="text-sm text-amber-700 mb-3" data-testid="notify-already-sent">
                {t("admin.notifyAlreadySentWarn", { date: new Date(notifyTask.notified_at).toLocaleString() })}
              </p>
            )}
            {!notifyResult && (
              <p className="text-sm mb-4">{t("admin.notifyConfirm")}</p>
            )}
            {notifyResult && (
              <div className="text-sm space-y-1 mb-4" data-testid="notify-result">
                {notifyResult.error && <p className="text-red-600">{notifyResult.error}</p>}
                <p>{t("admin.notifyResult", { sent: notifyResult.sent ?? 0, failed: notifyResult.failed ?? 0 })}</p>
                {notifyResult.skipped ? <p>{t("admin.notifySkipped", { count: notifyResult.skipped })}</p> : null}
                {notifyResult.limit_hit ? <p className="text-amber-700">{t("admin.notifyLimitHit")}</p> : null}
              </div>
            )}
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => { setNotifyTask(null); setNotifyResult(null); setNotifyForce(false); }}
                className="flex-1 py-3 bg-gray-100 rounded-xl font-bold"
              >
                {notifyResult ? t("common.close") : t("common.cancel")}
              </button>
              {!notifyResult && (
                <button
                  type="button"
                  onClick={sendTaskNotification}
                  disabled={notifySending}
                  className="flex-1 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii disabled:opacity-50"
                  data-testid="notify-confirm-btn"
                >
                  {notifySending ? t("common.loading") : (notifyForce ? t("admin.notifyAgain") : t("admin.notifyUsers"))}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// Admin Submissions Review
const AdminSubmissions = () => {
  const { t } = useTranslation();
  const [submissions, setSubmissions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("pending");
  const [viewingImage, setViewingImage] = useState(null);

  const fetchSubmissions = useCallback(() => {
    setLoading(true);
    axios.get(`${API}/admin/submissions${filter ? `?status=${filter}` : ""}`)
      .then(res => setSubmissions(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [filter]);

  useEffect(() => {
    fetchSubmissions();
  }, [fetchSubmissions]);

  const { user } = useAuth();
  const canReview = canReviewSubmissions(user?.role);

  const handleReview = async (submissionId, status) => {
    let admin_note = null;
    if (status === "rejected") {
      admin_note = window.prompt(t("admin.rejectionReason"));
      if (!admin_note) return;
    }
    try {
      await axios.put(`${API}/admin/submissions/${submissionId}`, { status, admin_note });
      toast.success(t("common.success"));
      fetchSubmissions();
    } catch (error) {
      const detail = error.response?.data?.detail;
      toast.error(typeof detail === "string" ? detail : t("common.error"));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div data-testid="admin-submissions">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.submissions")}</h1>

      {/* Filters */}
      <div className="flex flex-wrap gap-2 mb-6">
        {["pending", "approved", "rejected", ""].map(status => (
          <button
            key={status}
            onClick={() => setFilter(status)}
            className={`px-4 py-2 rounded-xl border-2 border-black font-medium ${
              filter === status ? "bg-[hsl(var(--primary))]" : "bg-white"
            }`}
            data-testid={`filter-${status || "all"}`}
          >
            {status === "" ? t("admin.all") : t(`tasks.status.${status}`)}
          </button>
        ))}
      </div>

      {submissions.length === 0 ? (
        <p className="text-gray-500">{t("admin.noSubmissions")}</p>
      ) : (
        <div className="space-y-4">
          {submissions.map(sub => (
            <div key={sub.submission_id} className="card-kawaii p-4 bg-white" data-testid={`admin-submission-${sub.submission_id}`}>
              <div className="flex flex-col sm:flex-row items-start gap-4">
                <img
                  src={`${BACKEND_URL}${sub.screenshot_url}`}
                  alt="Screenshot"
                  className="w-24 h-24 object-cover rounded-xl border-2 border-black cursor-pointer"
                  onClick={() => setViewingImage(`${BACKEND_URL}${sub.screenshot_url}`)}
                />
                <div className="flex-1 min-w-0">
                  <h3 className="font-bold">{sub.task_title}</h3>
                  <p className="text-sm text-gray-500">
                    @{sub.user_nickname} • {new Date(sub.created_at).toLocaleString()}
                  </p>
                  <span className={`inline-block mt-2 px-3 py-1 border-2 rounded-full text-sm font-semibold status-${sub.status}`}>
                    {t(`tasks.status.${sub.status}`)}
                  </span>
                  {sub.admin_note && (
                    <p className="text-sm text-gray-600 mt-2">{t("admin.rejectionReason")}: {sub.admin_note}</p>
                  )}
                  {sub.eligible_for_review_at && (
                    <p className="text-xs text-amber-700 mt-2">
                      {t("tasks.mapsHold")} {new Date(sub.eligible_for_review_at).toLocaleString()}
                    </p>
                  )}
                </div>
                {sub.status === "pending" && canReview && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleReview(sub.submission_id, "approved")}
                      className="p-3 bg-green-100 text-green-600 rounded-xl hover:bg-green-200"
                      data-testid={`approve-${sub.submission_id}`}
                    >
                      <Check className="w-5 h-5" />
                    </button>
                    <button
                      onClick={() => handleReview(sub.submission_id, "rejected")}
                      className="p-3 bg-red-100 text-red-600 rounded-xl hover:bg-red-200"
                      data-testid={`reject-${sub.submission_id}`}
                    >
                      <X className="w-5 h-5" />
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Image Modal */}
      {viewingImage && (
        <div
          className="fixed inset-0 bg-black/80 flex items-center justify-center z-50 p-4"
          onClick={() => setViewingImage(null)}
        >
          <img
            src={viewingImage}
            alt="Screenshot"
            className="max-w-full max-h-full rounded-xl"
          />
        </div>
      )}
    </div>
  );
};

// Admin Users List
const AdminUsers = () => {
  const { t } = useTranslation();
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedUser, setSelectedUser] = useState(null);
  const [pointsAmount, setPointsAmount] = useState("");
  const [pointsNote, setPointsNote] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [duplicatesOnly, setDuplicatesOnly] = useState(false);
  const [userQuery, setUserQuery] = useState("");
  const [tempPassword, setTempPassword] = useState("");

  const fetchUsers = useCallback(() => {
    axios.get(`${API}/admin/users${duplicatesOnly ? "?duplicates_only=true" : ""}`)
      .then(res => setUsers(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [duplicatesOnly]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const isSelf = (target) => Boolean(currentUser && target.user_id === currentUser.user_id);

  const canManage = (target) => {
    if (!currentUser || isSelf(target)) return false;
    if (currentUser.role === "owner") return true;
    if (currentUser.role !== "admin") return false;
    return ["user", "tester", "influencer"].includes(target.role);
  };

  const canSetRank = (target) => {
    if (!currentUser) return false;
    if (currentUser.role === "owner") return true;
    if (currentUser.role !== "admin" || isSelf(target)) return false;
    return ["user", "tester", "influencer"].includes(target.role);
  };

  const saveRankStyle = async (target, payload) => {
    try {
      await axios.put(`${API}/admin/users/${target.user_id}/rank-style`, payload);
      toast.success(t("common.success"));
      fetchUsers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail;
      toast.error(typeof errorMsg === "string" ? errorMsg : t("common.error"));
    }
  };

  const RankControls = ({ target, compact = false }) => {
    if (!canSetRank(target)) return null;
    return (
      <div className={`flex ${compact ? "flex-col" : "flex-wrap"} gap-2`} data-testid={`rank-controls-${target.user_id}`}>
        <select
          className="px-2 py-2 border-2 border-black rounded-lg text-sm bg-white"
          value={target.custom_nick_style || "auto"}
          onChange={(e) => saveRankStyle(target, { custom_nick_style: e.target.value })}
          data-testid={`rank-style-${target.user_id}`}
          aria-label={t("rank.style")}
        >
          <option value="auto">{t("rank.auto")}</option>
          <option value="none">{t("rank.none")}</option>
          <option value="gold">{t("rank.gold")}</option>
          <option value="legend">{t("rank.legend")}</option>
          <option value="diamond">{t("rank.diamond")}</option>
          <option value="crown_diamond">{t("rank.crownDiamond")}</option>
        </select>
        <select
          className="px-2 py-2 border-2 border-black rounded-lg text-sm bg-white"
          value={target.leaderboard_hidden ? "hide" : (target.leaderboard_pin_rank || "")}
          onChange={(e) => {
            const value = e.target.value;
            if (value === "hide") {
              saveRankStyle(target, { leaderboard_hidden: true, leaderboard_pin_rank: null });
            } else if (value === "") {
              saveRankStyle(target, { leaderboard_hidden: false, leaderboard_pin_rank: null });
            } else {
              saveRankStyle(target, { leaderboard_hidden: false, leaderboard_pin_rank: Number(value) });
            }
          }}
          data-testid={`rank-pin-${target.user_id}`}
          aria-label={t("rank.pin")}
        >
          <option value="">{t("rank.pinAuto")}</option>
          {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((n) => (
            <option key={n} value={n}>#{n}</option>
          ))}
          <option value="hide">{t("rank.hide")}</option>
        </select>
      </div>
    );
  };

  const handleRoleChange = async (userId, role) => {
    if (currentUser && userId === currentUser.user_id) return;
    try {
      await axios.put(`${API}/admin/users/${userId}/role`, { role });
      toast.success(t("common.success"));
      fetchUsers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail;
      toast.error(typeof errorMsg === "string" ? errorMsg : t("common.error"));
    }
  };

  const handleDeleteUser = async (userId) => {
    if (currentUser && userId === currentUser.user_id) return;
    if (!window.confirm(t("admin.deleteUser"))) return;
    try {
      await axios.delete(`${API}/admin/users/${userId}`);
      toast.success(t("common.success"));
      fetchUsers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail;
      toast.error(typeof errorMsg === "string" ? errorMsg : t("common.error"));
    }
  };

  const openPointsModal = (user) => {
    setSelectedUser(user);
    setPointsAmount("");
    setPointsNote("");
    setShowModal(true);
  };

  const handleBlockUser = async (userId) => {
    if (currentUser && userId === currentUser.user_id) return;
    try {
      await axios.put(`${API}/admin/users/${userId}/block`);
      toast.success(t("admin.userStatusChanged"));
      fetchUsers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail;
      toast.error(typeof errorMsg === 'string' ? errorMsg : t("common.error"));
    }
  };

  const handleAddPoints = async (e) => {
    e.preventDefault();
    if (!selectedUser || !pointsAmount) return;

    try {
      await axios.put(`${API}/admin/users/${selectedUser.user_id}/points`, {
        points: parseInt(pointsAmount),
        note: pointsNote
      });
      toast.success(t("admin.pointsUpdated"));
      setShowModal(false);
      fetchUsers();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div data-testid="admin-users">
      <div className="flex flex-col sm:flex-row sm:flex-wrap sm:items-center justify-between gap-3 mb-6">
        <h1 className="text-3xl font-bold font-[Fredoka]">{t("admin.users")}</h1>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="px-3 py-2 border-2 border-black rounded-xl"
            onClick={async () => {
              const res = await axios.get(`${API}/admin/export-users`);
              const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: "application/json" });
              const url = URL.createObjectURL(blob);
              const link = document.createElement("a");
              link.href = url;
              link.download = "taskpay-users.json";
              link.click();
            }}
          >
            {t("admin.exportJson")}
          </button>
          <label className="px-3 py-2 border-2 border-black rounded-xl cursor-pointer">
            {t("admin.importJson")}
            <input
              type="file"
              accept="application/json"
              className="hidden"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                const parsed = JSON.parse(await file.text());
                const users = Array.isArray(parsed) ? parsed : parsed.users;
                const res = await axios.post(`${API}/admin/import-users`, { users });
                toast.success(t("admin.importResult", { created: res.data.created, updated: res.data.updated, skipped: res.data.skipped }));
                fetchUsers();
              }}
            />
          </label>
        </div>
        <label className="flex items-center gap-2 font-medium">
          <input type="checkbox" checked={duplicatesOnly} onChange={(e) => setDuplicatesOnly(e.target.checked)} data-testid="duplicates-only" />
          {t("admin.duplicatesOnly")}
        </label>
        <input value={userQuery} onChange={(e) => setUserQuery(e.target.value)} className="input-kawaii w-full sm:w-auto" placeholder={t("admin.searchUsers")} data-testid="admin-user-search" />
      </div>

      <div className="hidden md:block card-kawaii overflow-hidden bg-white">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-gray-50 border-b-2 border-black">
              <tr>
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">{t("admin.email")}</th>
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">{t("admin.changeRole")}</th>
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">{t("dashboard.balance")}</th>
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">{t("admin.registrationIp")}</th>
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">{t("admin.lastIp")}</th>
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">{t("admin.status")}</th>
                <th className="px-4 py-3 text-left font-semibold whitespace-nowrap">{t("admin.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {users.filter((user) => {
                const hay = `${user.email} ${user.name} ${user.nickname} ${user.registration_ip || ""} ${user.last_ip || ""}`.toLowerCase();
                return hay.includes(userQuery.toLowerCase());
              }).map(user => (
                <tr key={user.user_id} className={`border-b border-gray-200 ${user.is_blocked ? 'bg-red-50' : ''}`} data-testid={`admin-user-${user.user_id}`}>
                  <td className="px-4 py-3">
                    <div className="font-medium">{user.email}</div>
                    <div className="text-xs text-gray-500">
                      <DisplayName user={user} name={`@${user.nickname}`} />
                    </div>
                    {user.duplicate_ip && (
                      <span className="inline-block mt-1 px-2 py-0.5 bg-orange-100 text-orange-700 rounded text-xs font-semibold">
                        {t("admin.duplicateIp")}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-sm font-semibold">{t(`roles.${user.role || "user"}`)}</td>
                  <td className="px-4 py-3">
                    <span className="inline-flex whitespace-nowrap px-3 py-1 bg-[hsl(var(--accent))] rounded-full font-bold">
                      {user.points} pkt
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs font-mono text-gray-500">{user.registration_ip || user.ip_address || "-"}</td>
                  <td className="px-4 py-3 text-xs font-mono text-gray-500">{user.last_ip || "-"}</td>
                  <td className="px-4 py-3">
                    {user.is_blocked ? (
                      <span className="px-2 py-1 bg-red-100 text-red-700 rounded text-xs font-semibold">
                        {t("admin.blocked")}
                      </span>
                    ) : (
                      <span className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs font-semibold">
                        {t(`roles.${user.role || "user"}`)}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-2">
                      {isSelf(user) && (
                        <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-[hsl(var(--secondary))] text-xs font-bold" data-testid={`self-badge-${user.user_id}`}>
                          {t("admin.thatsYou")}
                        </span>
                      )}
                      <button
                        onClick={() => openPointsModal(user)}
                        className="inline-flex items-center gap-2 px-3 py-2 bg-gray-100 border-2 border-black rounded-lg font-semibold text-sm hover:bg-gray-200 whitespace-nowrap"
                        data-testid={`actions-${user.user_id}`}
                      >
                        <Coins className="w-4 h-4" />
                        {t("admin.points")}
                      </button>
                      <RankControls target={user} />
                      {canManage(user) && (
                        <select
                          value={user.role}
                          onChange={(e) => handleRoleChange(user.user_id, e.target.value)}
                          className="px-2 py-2 border-2 border-black rounded-lg text-sm bg-white"
                          data-testid={`role-${user.user_id}`}
                        >
                          {(currentUser?.role === "owner"
                            ? ["user", "tester", "influencer", "admin", "owner"]
                            : ["user", "tester", "influencer", "admin"]
                          ).map((role) => (
                            <option key={role} value={role}>{t(`roles.${role}`)}</option>
                          ))}
                        </select>
                      )}
                      {canManage(user) && (
                        <button
                          onClick={() => handleBlockUser(user.user_id)}
                          className={`inline-flex items-center gap-2 px-3 py-2 border-2 border-black rounded-lg font-semibold text-sm whitespace-nowrap ${
                            user.is_blocked
                              ? "bg-green-100 text-green-700 hover:bg-green-200"
                              : "bg-red-100 text-red-700 hover:bg-red-200"
                          }`}
                        >
                          {user.is_blocked ? (
                            <>
                              <Check className="w-4 h-4" />
                              {t("admin.unblock")}
                            </>
                          ) : (
                            <>
                              <X className="w-4 h-4" />
                              {t("admin.block")}
                            </>
                          )}
                        </button>
                      )}
                      {canManage(user) && (
                        <button
                          onClick={async () => {
                            try {
                              const res = await axios.post(`${API}/admin/users/${user.user_id}/reset-password`);
                              setTempPassword(res.data.temporary_password);
                            } catch (error) {
                              toast.error(error.response?.data?.detail || t("common.error"));
                            }
                          }}
                          className="px-3 py-2 border-2 border-black rounded-lg text-sm font-semibold"
                        >
                          {t("admin.resetPassword")}
                        </button>
                      )}
                      {canManage(user) && (
                        <button
                          onClick={() => handleDeleteUser(user.user_id)}
                          className="inline-flex items-center gap-2 px-3 py-2 bg-red-100 text-red-700 border-2 border-black rounded-lg font-semibold text-sm"
                        >
                          {t("admin.deleteUser")}
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="md:hidden space-y-3">
        {users.filter((user) => {
          const hay = `${user.email} ${user.name} ${user.nickname} ${user.registration_ip || ""} ${user.last_ip || ""}`.toLowerCase();
          return hay.includes(userQuery.toLowerCase());
        }).map((user) => (
          <div key={user.user_id} className={`card-kawaii p-4 bg-white ${user.is_blocked ? "bg-red-50" : ""}`} data-testid={`admin-user-card-${user.user_id}`}>
            <div className="flex items-start justify-between gap-3 mb-3">
              <div className="min-w-0">
                <p className="font-semibold break-all">{user.email}</p>
                <p className="text-xs text-gray-500"><DisplayName user={user} name={`@${user.nickname}`} /></p>
              </div>
              <span className="inline-flex whitespace-nowrap px-3 py-1 bg-[hsl(var(--accent))] rounded-full font-bold text-sm">
                {user.points} pkt
              </span>
            </div>
            <div className="flex flex-wrap gap-2 mb-3">
              {isSelf(user) && (
                <span className="px-2 py-1 rounded-full bg-[hsl(var(--secondary))] text-xs font-bold" data-testid={`self-badge-card-${user.user_id}`}>
                  {t("admin.thatsYou")}
                </span>
              )}
              {user.is_blocked ? (
                <span className="px-2 py-1 bg-red-100 text-red-700 rounded text-xs font-semibold">{t("admin.blocked")}</span>
              ) : (
                <span className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs font-semibold">{t(`roles.${user.role || "user"}`)}</span>
              )}
              {user.duplicate_ip && (
                <span className="px-2 py-0.5 bg-orange-100 text-orange-700 rounded text-xs font-semibold">{t("admin.duplicateIp")}</span>
              )}
            </div>
            <p className="text-xs font-mono text-gray-500 mb-1">{t("admin.registrationIp")}: {user.registration_ip || user.ip_address || "-"}</p>
            <p className="text-xs font-mono text-gray-500 mb-3">{t("admin.lastIp")}: {user.last_ip || "-"}</p>
            <div className="grid grid-cols-1 gap-2">
              <button
                onClick={() => openPointsModal(user)}
                className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 bg-gray-100 border-2 border-black rounded-lg font-semibold text-sm"
              >
                <Coins className="w-4 h-4" />
                {t("admin.points")}
              </button>
              <RankControls target={user} compact />
              {canManage(user) && (
                <select
                  value={user.role}
                  onChange={(e) => handleRoleChange(user.user_id, e.target.value)}
                  className="w-full px-2 py-2 border-2 border-black rounded-lg text-sm bg-white"
                >
                  {(currentUser?.role === "owner"
                    ? ["user", "tester", "influencer", "admin", "owner"]
                    : ["user", "tester", "influencer", "admin"]
                  ).map((role) => (
                    <option key={role} value={role}>{t(`roles.${role}`)}</option>
                  ))}
                </select>
              )}
              {canManage(user) && (
                <button
                  onClick={() => handleBlockUser(user.user_id)}
                  className={`w-full inline-flex items-center justify-center gap-2 px-3 py-2 border-2 border-black rounded-lg font-semibold text-sm ${
                    user.is_blocked ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"
                  }`}
                >
                  {user.is_blocked ? t("admin.unblock") : t("admin.block")}
                </button>
              )}
              {canManage(user) && (
                <button
                  onClick={async () => {
                    try {
                      const res = await axios.post(`${API}/admin/users/${user.user_id}/reset-password`);
                      setTempPassword(res.data.temporary_password);
                    } catch (error) {
                      toast.error(error.response?.data?.detail || t("common.error"));
                    }
                  }}
                  className="w-full px-3 py-2 border-2 border-black rounded-lg text-sm font-semibold"
                >
                  {t("admin.resetPassword")}
                </button>
              )}
              {canManage(user) && (
                <button
                  onClick={() => handleDeleteUser(user.user_id)}
                  className="w-full px-3 py-2 bg-red-100 text-red-700 border-2 border-black rounded-lg font-semibold text-sm"
                >
                  {t("admin.deleteUser")}
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      {tempPassword && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="card-kawaii p-6 bg-white max-w-md w-full">
            <p className="font-bold mb-2">{t("admin.temporaryPassword")}</p>
            <p className="font-mono mb-4">{tempPassword}</p>
            <button className="px-4 py-2 border-2 border-black rounded-xl" onClick={() => setTempPassword("")}>{t("common.close")}</button>
          </div>
        </div>
      )}

      {/* Points Modal */}
      {showModal && selectedUser && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            className="card-kawaii p-6 bg-white w-full max-w-md"
          >
            <h2 className="text-xl font-bold font-[Fredoka] mb-4">
              {t("admin.managePoints")} - @{selectedUser.nickname}
            </h2>
            <p className="text-gray-600 mb-4">
              {t("admin.currentBalance")}: <span className="font-bold">{selectedUser.points} pkt</span>
            </p>
            
            <form onSubmit={handleAddPoints} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-2">
                  {t("admin.pointsAmount")}
                </label>
                <input
                  type="number"
                  value={pointsAmount}
                  onChange={(e) => setPointsAmount(e.target.value)}
                  className="w-full input-kawaii"
                  placeholder={t("admin.pointsPlaceholder")}
                  required
                  data-testid="points-amount-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">{t("admin.noteOptional")}</label>
                <input
                  type="text"
                  value={pointsNote}
                  onChange={(e) => setPointsNote(e.target.value)}
                  className="w-full input-kawaii"
                  placeholder={t("admin.notePlaceholder")}
                  data-testid="points-note-input"
                />
              </div>
              
              <div className="flex gap-3 pt-4">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="flex-1 py-3 bg-gray-100 rounded-xl font-bold"
                >
                  {t("common.cancel")}
                </button>
                <button
                  type="submit"
                  className="flex-1 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii"
                  data-testid="points-submit-btn"
                >
                  {t("common.save")}
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </div>
  );
};

// Admin BLIK payments
const AdminBlikPayments = () => {
  const { t } = useTranslation();
  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchPayments = useCallback(() => {
    setLoading(true);
    axios.get(`${API}/admin/blik-payments`)
      .then(res => setPayments(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    fetchPayments();
  }, [fetchPayments]);

  const handleConfirm = async (taskId) => {
    try {
      await axios.put(`${API}/admin/blik-payments/${taskId}/confirm`);
      toast.success(t("common.success"));
      fetchPayments();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  const handleReject = async (taskId) => {
    try {
      await axios.put(`${API}/admin/blik-payments/${taskId}/reject`);
      toast.success(t("common.success"));
      fetchPayments();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div data-testid="admin-blik-payments">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.blikPayments")}</h1>
      {payments.length === 0 ? (
        <p className="text-gray-500">{t("admin.noPayments")}</p>
      ) : (
        <div className="space-y-4">
          {payments.map((task) => (
            <div key={task.task_id} className="card-kawaii p-4 bg-white">
              <div className="flex flex-col sm:flex-row sm:items-center gap-4">
                <div className="flex-1">
                  <h3 className="font-bold">{task.title}</h3>
                  <p className="text-sm text-gray-600">{t("admin.paymentSummary", { email: task.created_by_email, budget: task.budget ?? task.total_cost, fee: task.fee ?? 2, total: task.total_payable ?? ((task.total_cost || 0) + 2) })}</p>
                  <p className="font-mono font-bold mt-1">{task.payment_comment}</p>
                  <p className="text-xs text-gray-400">{new Date(task.created_at).toLocaleString()}</p>
                </div>
                <div className="flex flex-col sm:flex-row flex-wrap gap-2 w-full sm:w-auto">
                  <button onClick={() => handleConfirm(task.task_id)} className="w-full sm:w-auto px-4 py-2 bg-green-100 text-green-700 rounded-xl font-semibold border-2 border-black">
                    {t("admin.confirmPayment")}
                  </button>
                  <button onClick={() => handleReject(task.task_id)} className="w-full sm:w-auto px-4 py-2 bg-red-100 text-red-700 rounded-xl font-semibold border-2 border-black">
                    {t("admin.cancelPayment")}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

const AdminSettings = () => {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [blikPhone, setBlikPhone] = useState("");
  const [blikInstructions, setBlikInstructions] = useState("");
  const [announcementEnabled, setAnnouncementEnabled] = useState(false);
  const [announcementText, setAnnouncementText] = useState("");
  const [maintenanceMode, setMaintenanceMode] = useState(false);
  const [maintenanceMessage, setMaintenanceMessage] = useState("");
  const [enabledPlatforms, setEnabledPlatforms] = useState(PLATFORMS);
  const [showMascot, setShowMascot] = useState(true);
  const [showHeroArt, setShowHeroArt] = useState(true);
  const [socialLinks, setSocialLinks] = useState([]);
  const [showSocialsFooter, setShowSocialsFooter] = useState(true);
  const [showSocialsProfile, setShowSocialsProfile] = useState(true);
  const [autoNotifyNewTasks, setAutoNotifyNewTasks] = useState(false);
  const [newSocial, setNewSocial] = useState({ platform: "telegram", label: "", url: "" });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    axios.get(`${API}/settings`)
      .then((res) => {
        setBlikPhone(res.data.blik_phone || "");
        setBlikInstructions(res.data.blik_instructions || "");
        setAnnouncementEnabled(!!res.data.announcement_enabled);
        setAnnouncementText(res.data.announcement_text || "");
        setMaintenanceMode(!!res.data.maintenance_mode);
        setMaintenanceMessage(res.data.maintenance_message || "");
        setEnabledPlatforms(res.data.enabled_platforms?.length ? res.data.enabled_platforms : PLATFORMS);
        setShowMascot(res.data.show_mascot !== false);
        setShowHeroArt(res.data.show_hero_art !== false);
        setSocialLinks(res.data.social_links || []);
        setShowSocialsFooter(res.data.show_socials_in_footer !== false);
        setShowSocialsProfile(res.data.show_socials_in_profile_header !== false);
        setAutoNotifyNewTasks(Boolean(res.data.auto_notify_new_tasks));
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    try {
      if (!enabledPlatforms.length) {
        toast.error(t("visibility.needOne"));
        return;
      }
      await axios.put(`${API}/admin/settings`, {
        blik_phone: blikPhone,
        blik_instructions: blikInstructions,
        announcement_enabled: announcementEnabled,
        announcement_text: announcementText,
        enabled_platforms: enabledPlatforms,
        show_mascot: showMascot,
        show_hero_art: showHeroArt,
        social_links: socialLinks,
        show_socials_in_footer: showSocialsFooter,
        show_socials_in_profile_header: showSocialsProfile,
        auto_notify_new_tasks: autoNotifyNewTasks,
      });
      if (user?.role === "owner") {
        await axios.put(`${API}/admin/maintenance`, {
          maintenance_mode: maintenanceMode,
          maintenance_message: maintenanceMessage,
        });
      }
      toast.success(t("common.success"));
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div data-testid="admin-settings">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.settings")}</h1>
      <form onSubmit={handleSave} className="card-kawaii p-6 bg-white space-y-4 max-w-xl">
        <div>
          <label className="block text-sm font-medium mb-2">{t("admin.blikPhone")}</label>
          <input value={blikPhone} onChange={(e) => setBlikPhone(e.target.value)} className="w-full input-kawaii" data-testid="blik-phone-input" />
        </div>
        <div>
          <label className="block text-sm font-medium mb-2">{t("admin.blikInstructions")}</label>
          <textarea value={blikInstructions} onChange={(e) => setBlikInstructions(e.target.value)} className="w-full input-kawaii min-h-[100px] py-3" />
        </div>
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={announcementEnabled} onChange={(e) => setAnnouncementEnabled(e.target.checked)} />
          {t("admin.announcementEnabled")}
        </label>
        <textarea value={announcementText} onChange={(e) => setAnnouncementText(e.target.value)} className="w-full input-kawaii min-h-[80px] py-3" placeholder={t("admin.announcementText")} />
        <label className="flex items-start gap-2" data-testid="auto-notify-toggle">
          <input
            type="checkbox"
            className="mt-1"
            checked={autoNotifyNewTasks}
            onChange={(e) => setAutoNotifyNewTasks(e.target.checked)}
          />
          <span>
            <span className="font-medium">{t("admin.autoNotifyNewTasks")}</span>
            <span className="block text-sm text-gray-500">{t("admin.autoNotifyNewTasksHint")}</span>
          </span>
        </label>
        <div className="border-t-2 border-black pt-4 space-y-3" data-testid="site-visibility">
          <h2 className="font-bold font-[Fredoka]">{t("visibility.title")}</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {PLATFORMS.map((platform) => (
              <label key={platform} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={enabledPlatforms.includes(platform)}
                  onChange={(e) => {
                    setEnabledPlatforms((current) => (
                      e.target.checked ? [...current, platform] : current.filter((item) => item !== platform)
                    ));
                  }}
                  data-testid={`visibility-${platform}`}
                />
                {t(`tasks.platforms.${platform}`)}
              </label>
            ))}
          </div>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={showMascot} onChange={(e) => setShowMascot(e.target.checked)} data-testid="visibility-mascot" />
            {t("visibility.mascot")}
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={showHeroArt} onChange={(e) => setShowHeroArt(e.target.checked)} data-testid="visibility-hero" />
            {t("visibility.hero")}
          </label>
        </div>
        {user?.role === "owner" && (
          <div className="border-t-2 border-black pt-4 space-y-3" data-testid="social-links-manager">
            <h2 className="font-bold font-[Fredoka]">{t("socials.title")}</h2>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={showSocialsFooter} onChange={(e) => setShowSocialsFooter(e.target.checked)} />
              {t("socials.showFooter")}
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={showSocialsProfile} onChange={(e) => setShowSocialsProfile(e.target.checked)} />
              {t("socials.showProfile")}
            </label>
            {socialLinks.map((link, index) => (
              <div key={link.id || index} className="border-2 border-black rounded-xl p-3 space-y-2">
                <div className="grid sm:grid-cols-3 gap-2">
                  <select
                    className="input-kawaii"
                    value={link.platform}
                    onChange={(e) => setSocialLinks((rows) => rows.map((row, i) => i === index ? { ...row, platform: e.target.value } : row))}
                  >
                    {["telegram", "instagram", "tiktok", "youtube", "facebook", "x", "website"].map((platform) => (
                      <option key={platform} value={platform}>{t(`socials.platforms.${platform}`)}</option>
                    ))}
                  </select>
                  <input className="input-kawaii" value={link.label || ""} placeholder={t("socials.label")} onChange={(e) => setSocialLinks((rows) => rows.map((row, i) => i === index ? { ...row, label: e.target.value } : row))} />
                  <input className="input-kawaii" value={link.url || ""} placeholder="https://" onChange={(e) => setSocialLinks((rows) => rows.map((row, i) => i === index ? { ...row, url: e.target.value } : row))} />
                </div>
                <div className="flex flex-wrap gap-3 text-sm">
                  <label className="flex items-center gap-1"><input type="checkbox" checked={link.enabled !== false} onChange={(e) => setSocialLinks((rows) => rows.map((row, i) => i === index ? { ...row, enabled: e.target.checked } : row))} />{t("socials.active")}</label>
                  <label className="flex items-center gap-1"><input type="checkbox" checked={link.show_in_footer !== false} onChange={(e) => setSocialLinks((rows) => rows.map((row, i) => i === index ? { ...row, show_in_footer: e.target.checked } : row))} />{t("socials.footer")}</label>
                  <label className="flex items-center gap-1"><input type="checkbox" checked={link.show_in_profile_header !== false} onChange={(e) => setSocialLinks((rows) => rows.map((row, i) => i === index ? { ...row, show_in_profile_header: e.target.checked } : row))} />{t("socials.profile")}</label>
                  <button type="button" className="text-red-600 font-semibold" onClick={() => setSocialLinks((rows) => rows.filter((_, i) => i !== index))}>{t("socials.delete")}</button>
                </div>
              </div>
            ))}
            <div className="grid sm:grid-cols-3 gap-2">
              <select className="input-kawaii" value={newSocial.platform} onChange={(e) => setNewSocial({ ...newSocial, platform: e.target.value })} data-testid="social-new-platform">
                {["telegram", "instagram", "tiktok", "youtube", "facebook", "x", "website"].map((platform) => (
                  <option key={platform} value={platform}>{t(`socials.platforms.${platform}`)}</option>
                ))}
              </select>
              <input className="input-kawaii" value={newSocial.label} placeholder={t("socials.label")} onChange={(e) => setNewSocial({ ...newSocial, label: e.target.value })} />
              <input className="input-kawaii" value={newSocial.url} placeholder="https://" onChange={(e) => setNewSocial({ ...newSocial, url: e.target.value })} data-testid="social-new-url" />
            </div>
            <button
              type="button"
              className="px-4 py-2 border-2 border-black rounded-xl font-semibold"
              data-testid="social-add"
              onClick={() => {
                if (!/^https?:\/\//.test(newSocial.url.trim())) {
                  toast.error(t("socials.invalidUrl"));
                  return;
                }
                setSocialLinks((rows) => [...rows, {
                  id: `soc_${Date.now()}`,
                  platform: newSocial.platform,
                  label: newSocial.label.trim() || t(`socials.platforms.${newSocial.platform}`),
                  url: newSocial.url.trim(),
                  enabled: true,
                  show_in_footer: true,
                  show_in_profile_header: true,
                }]);
                setNewSocial({ platform: "telegram", label: "", url: "" });
              }}
            >
              {t("socials.add")}
            </button>
          </div>
        )}
        {user?.role === "owner" && (
          <>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={maintenanceMode} onChange={(e) => setMaintenanceMode(e.target.checked)} />
              {t("admin.maintenanceMode")}
            </label>
            <input value={maintenanceMessage} onChange={(e) => setMaintenanceMessage(e.target.value)} className="w-full input-kawaii" placeholder={t("admin.maintenanceMessage")} />
          </>
        )}
        <button type="submit" className="px-6 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold">
          {t("admin.saveSettings")}
        </button>
      </form>
    </div>
  );
};

// Admin Withdrawals Management
const AdminWithdrawals = () => {
  const { t } = useTranslation();
  const [withdrawals, setWithdrawals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("pending");

  const fetchWithdrawals = useCallback(() => {
    setLoading(true);
    axios.get(`${API}/admin/withdrawals${filter ? `?status=${filter}` : ""}`)
      .then(res => setWithdrawals(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [filter]);

  useEffect(() => {
    fetchWithdrawals();
  }, [fetchWithdrawals]);

  const handleUpdate = async (withdrawalId, status) => {
    try {
      await axios.put(`${API}/admin/withdrawals/${withdrawalId}`, { status });
      toast.success(t("common.success"));
      fetchWithdrawals();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div data-testid="admin-withdrawals">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.withdrawals")}</h1>

      {/* Filters */}
      <div className="flex flex-wrap gap-2 mb-6">
        {["pending", "completed", "rejected", ""].map(status => (
          <button
            key={status}
            onClick={() => setFilter(status)}
            className={`px-4 py-2 rounded-xl border-2 border-black font-medium ${
              filter === status ? "bg-[hsl(var(--primary))]" : "bg-white"
            }`}
            data-testid={`filter-wd-${status || "all"}`}
          >
            {status === "" ? t("admin.all") : t(`withdrawals.status.${status}`)}
          </button>
        ))}
      </div>

      {withdrawals.length === 0 ? (
        <p className="text-gray-500">{t("admin.noWithdrawals")}</p>
      ) : (
        <div className="space-y-4">
          {withdrawals.map(wd => (
            <div key={wd.withdrawal_id} className="card-kawaii p-4 bg-white" data-testid={`admin-withdrawal-${wd.withdrawal_id}`}>
              <div className="flex flex-col sm:flex-row sm:items-center gap-4">
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-3 mb-1">
                    <span className="text-2xl font-bold font-[Fredoka]">{wd.amount} zł</span>
                    <span className="text-sm text-gray-600">{t("admin.feeNet", { fee: wd.fee ?? 1, net: wd.net_amount ?? (wd.amount - 1) })}</span>
                    <span className={`px-3 py-1 border-2 rounded-full text-sm font-semibold status-${wd.status}`}>
                      {t(`withdrawals.status.${wd.status}`)}
                    </span>
                  </div>
                  <p className="text-gray-600 break-all">
                    @{wd.user_nickname} • {wd.payout_method}: {wd.payout_details}
                  </p>
                  <p className="text-sm text-gray-400">
                    {new Date(wd.created_at).toLocaleString()}
                  </p>
                </div>
                {wd.status === "pending" && (
                  <div className="flex flex-col sm:flex-row flex-wrap gap-2 w-full sm:w-auto">
                    <button
                      onClick={() => handleUpdate(wd.withdrawal_id, "completed")}
                      className="w-full sm:w-auto px-4 py-2 bg-green-100 text-green-600 rounded-xl font-semibold hover:bg-green-200"
                      data-testid={`complete-${wd.withdrawal_id}`}
                    >
                      {t("admin.markCompleted")}
                    </button>
                    <button
                      onClick={() => handleUpdate(wd.withdrawal_id, "rejected")}
                      className="w-full sm:w-auto px-4 py-2 bg-red-100 text-red-600 rounded-xl font-semibold hover:bg-red-200"
                      data-testid={`reject-wd-${wd.withdrawal_id}`}
                    >
                      {t("admin.reject")}
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

const AdminReports = () => {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);
  const load = () => axios.get(`${API}/admin/link-reports`).then((res) => setRows(res.data)).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  return (
    <div data-testid="admin-reports">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.reportsTitle")}</h1>
      <div className="space-y-3">
        {rows.map((row) => (
          <div key={row.task_id} className="card-kawaii p-4 bg-white">
            <p className="font-bold">{row.task_title} • {row.report_count}</p>
            <p className="text-sm text-gray-600">{(row.reasons || []).join("; ")}</p>
            <button
              className="mt-2 w-full sm:w-auto px-3 py-2 border-2 border-black rounded-xl"
              onClick={async () => { await axios.put(`${API}/admin/tasks/${row.task_id}/pause`); load(); }}
            >
              {row.is_active ? t("admin.pause") : t("admin.resume")}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};

const AdminSupport = () => {
  const { t } = useTranslation();
  const [tickets, setTickets] = useState([]);
  const [reply, setReply] = useState({});
  const load = () => axios.get(`${API}/admin/support/tickets`).then((res) => setTickets(res.data)).catch(() => setTickets([]));
  useEffect(() => { load(); }, []);
  const markAnswered = async (ticketId) => {
    try {
      await axios.put(`${API}/admin/support/tickets/${ticketId}`, { status: "answered" });
      load();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };
  return (
    <div data-testid="admin-support">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.supportTitle")}</h1>
      {tickets.length === 0 ? (
        <p className="text-gray-500">{t("admin.noSupportTickets")}</p>
      ) : tickets.map((ticket) => (
        <div key={ticket.ticket_id} className="card-kawaii p-4 bg-white mb-3" data-testid={`admin-ticket-${ticket.ticket_id}`}>
          <p className="font-bold break-all">{ticket.subject} • {ticket.user_nickname ? `@${ticket.user_nickname} • ` : ""}{ticket.user_email}</p>
          <p className="text-sm text-gray-600 mb-2">{t(`admin.supportStatus.${ticket.status === "answered" ? "answered" : "open"}`)}</p>
          {(ticket.messages || []).map((msg, i) => <p key={i} className="text-sm">{msg.from}: {msg.text}</p>)}
          <div className="flex flex-col sm:flex-row gap-2 mt-2">
            <input className="flex-1 input-kawaii" value={reply[ticket.ticket_id] || ""} onChange={(e) => setReply({ ...reply, [ticket.ticket_id]: e.target.value })} />
            <button className="px-3 py-2 border-2 border-black rounded-xl" onClick={async () => { await axios.post(`${API}/support/tickets/${ticket.ticket_id}/reply`, { message: reply[ticket.ticket_id] || "" }); load(); }}>{t("admin.reply")}</button>
            {ticket.status !== "answered" && (
              <button
                className="px-3 py-2 border-2 border-black rounded-xl"
                onClick={() => markAnswered(ticket.ticket_id)}
                data-testid={`mark-answered-${ticket.ticket_id}`}
              >
                {t("admin.markAnswered")}
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  );
};

const AdminTransactions = () => {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);
  useEffect(() => { axios.get(`${API}/admin/transactions`).then((res) => setRows(res.data)).catch(() => setRows([])); }, []);
  return (
    <div data-testid="admin-transactions">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.transactionsTitle")}</h1>
      {rows.map((row) => (
        <div key={row.transaction_id} className="card-kawaii p-3 bg-white mb-2 text-sm">
          {row.user_id} • {row.type} • {row.amount} • {row.description}
        </div>
      ))}
    </div>
  );
};

const AdminPromos = () => {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState({ code: "", reward_amount: "2", max_uses: "100", expires_at: "" });
  const load = () => axios.get(`${API}/admin/promo-codes`).then((res) => setRows(res.data)).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  return (
    <div data-testid="admin-promos">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.promosTitle")}</h1>
      <form className="card-kawaii p-4 bg-white mb-4 grid sm:grid-cols-2 gap-2" onSubmit={async (e) => {
        e.preventDefault();
        await axios.post(`${API}/admin/promo-codes`, {
          code: form.code,
          reward_amount: parseFloat(form.reward_amount),
          max_uses: parseInt(form.max_uses, 10),
          expires_at: form.expires_at || null,
        });
        load();
      }}>
        <input className="input-kawaii" placeholder={t("admin.promoCode")} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
        <input className="input-kawaii" placeholder={t("admin.promoReward")} value={form.reward_amount} onChange={(e) => setForm({ ...form, reward_amount: e.target.value })} />
        <input className="input-kawaii" placeholder={t("admin.promoMaxUses")} value={form.max_uses} onChange={(e) => setForm({ ...form, max_uses: e.target.value })} />
        <input className="input-kawaii" placeholder={t("admin.promoExpiry")} value={form.expires_at} onChange={(e) => setForm({ ...form, expires_at: e.target.value })} />
        <button className="px-4 py-2 border-2 border-black rounded-xl font-bold" type="submit">{t("admin.create")}</button>
      </form>
      {rows.map((row) => (
        <div key={row.code} className="card-kawaii p-3 bg-white mb-2 flex flex-col sm:flex-row sm:justify-between gap-2">
          <span>{row.code} • +{row.reward_amount} zł • {row.uses}/{row.max_uses} • {row.active ? t("admin.promoActive") : t("admin.promoOff")}</span>
          <div className="flex flex-wrap gap-2">
            <button className="px-3 py-2 border-2 border-black rounded-xl" onClick={async () => { await axios.put(`${API}/admin/promo-codes/${row.code}`, { active: !row.active }); load(); }}>{t("admin.toggle")}</button>
            <button className="px-3 py-2 border-2 border-black rounded-xl" onClick={async () => { await axios.delete(`${API}/admin/promo-codes/${row.code}`); load(); }}>{t("common.delete")}</button>
          </div>
        </div>
      ))}
    </div>
  );
};

const AdminBlacklist = () => {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);
  const [pattern, setPattern] = useState("");
  const load = () => axios.get(`${API}/admin/blacklist`).then((res) => setRows(res.data)).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  return (
    <div data-testid="admin-blacklist">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.blacklistTitle")}</h1>
      <form className="flex flex-col sm:flex-row gap-2 mb-4" onSubmit={async (e) => { e.preventDefault(); await axios.post(`${API}/admin/blacklist`, { pattern }); setPattern(""); load(); }}>
        <input className="input-kawaii flex-1" value={pattern} onChange={(e) => setPattern(e.target.value)} placeholder={t("admin.blacklistPlaceholder")} />
        <button className="px-4 py-2 border-2 border-black rounded-xl" type="submit">{t("admin.add")}</button>
      </form>
      {rows.map((row) => (
        <div key={row.entry_id} className="card-kawaii p-3 bg-white mb-2 flex flex-col sm:flex-row sm:justify-between gap-2">
          <span className="break-all">{row.pattern}</span>
          <button className="px-3 py-2 border-2 border-black rounded-xl" onClick={async () => { await axios.delete(`${API}/admin/blacklist/${row.entry_id}`); load(); }}>{t("admin.remove")}</button>
        </div>
      ))}
    </div>
  );
};

const AUDIT_ACTIONS = [
  "submission_approved",
  "submission_rejected",
  "payout_completed",
  "payout_rejected",
  "settings_update",
  "blik_confirm",
  "blik_reject",
  "user_block",
  "user_role",
  "user_delete",
  "promo_create",
  "promo_update",
  "promo_delete",
  "blacklist_add",
  "blacklist_delete",
  "password_reset",
  "maintenance_update",
  "points_adjusted",
  "rank_updated",
];

const AdminAudit = () => {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const [actionFilter, setActionFilter] = useState("");
  useEffect(() => {
    axios.get(`${API}/admin/audit-logs`).then((res) => setRows(res.data)).catch(() => setError(t("admin.ownerOnly")));
  }, [t]);
  const visible = rows.filter((row) => !actionFilter || row.action === actionFilter);
  const actionLabel = (action) => {
    const key = `audit.actions.${action}`;
    const translated = t(key);
    return translated === key ? action : translated;
  };
  return (
    <div data-testid="admin-audit">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-2">{t("admin.auditTitle")}</h1>
      <p className="text-sm text-gray-600 mb-4">{t("audit.subtitle")}</p>
      <div className="flex flex-col sm:flex-row gap-2 mb-4">
        <label className="text-sm font-medium self-center">{t("audit.filter")}</label>
        <select
          className="input-kawaii sm:w-72"
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          data-testid="audit-filter"
        >
          <option value="">{t("audit.allActions")}</option>
          {AUDIT_ACTIONS.map((action) => (
            <option key={action} value={action}>{actionLabel(action)}</option>
          ))}
        </select>
      </div>
      {error && <p>{error}</p>}
      {!error && visible.length === 0 && <p data-testid="audit-empty">{t("audit.empty")}</p>}
      <div className="hidden md:block card-kawaii overflow-hidden bg-white">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 border-b-2 border-black">
            <tr>
              <th className="px-4 py-3 text-left">{t("audit.when")}</th>
              <th className="px-4 py-3 text-left">{t("audit.actor")}</th>
              <th className="px-4 py-3 text-left">{t("audit.action")}</th>
              <th className="px-4 py-3 text-left">{t("audit.details")}</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => (
              <tr key={row.audit_id} className="border-b border-gray-200">
                <td className="px-4 py-3 whitespace-nowrap">{row.created_at ? new Date(row.created_at).toLocaleString() : "-"}</td>
                <td className="px-4 py-3">{row.actor_email}</td>
                <td className="px-4 py-3 font-semibold">{actionLabel(row.action)}</td>
                <td className="px-4 py-3 break-all">{row.details ? JSON.stringify(row.details) : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="md:hidden space-y-2">
        {visible.map((row) => (
          <div key={row.audit_id} className="card-kawaii p-3 bg-white text-sm">
            <p className="font-semibold">{actionLabel(row.action)}</p>
            <p>{t("audit.actor")}: {row.actor_email}</p>
            <p>{t("audit.when")}: {row.created_at ? new Date(row.created_at).toLocaleString() : "-"}</p>
            <p className="break-all">{t("audit.details")}: {row.details ? JSON.stringify(row.details) : "-"}</p>
          </div>
        ))}
      </div>
    </div>
  );
};

// Main Admin Dashboard Component
export default function AdminDashboard() {
  const { user } = useAuth();
  const manager = isManagerRole(user?.role);
  return (
    <div className="min-h-screen bg-[hsl(var(--background))] overflow-x-hidden">
      <AdminNav />
      <main className="max-w-7xl mx-auto px-4 py-6 sm:py-8 pb-36">
        <Routes>
          <Route index element={manager ? <AdminOverview /> : <AdminSubmissions />} />
          <Route path="blik-payments" element={<AdminBlikPayments />} />
          <Route path="tasks" element={<AdminTasks />} />
          <Route path="submissions" element={<AdminSubmissions />} />
          <Route path="users" element={<AdminUsers />} />
          <Route path="withdrawals" element={<AdminWithdrawals />} />
          <Route path="settings" element={<AdminSettings />} />
          <Route path="reports" element={<AdminReports />} />
          <Route path="support" element={<AdminSupport />} />
          <Route path="transactions" element={<AdminTransactions />} />
          <Route path="promos" element={<AdminPromos />} />
          <Route path="blacklist" element={<AdminBlacklist />} />
          <Route path="audit" element={<AdminAudit />} />
        </Routes>
      </main>
    </div>
  );
}
