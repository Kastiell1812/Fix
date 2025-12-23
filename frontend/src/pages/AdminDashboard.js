import { useState, useEffect } from "react";
import { Routes, Route, Link, useNavigate, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import axios from "axios";
import { motion } from "framer-motion";
import { toast } from "sonner";
import { useAuth } from "../App";
import {
  Users, ListTodo, Upload, Wallet, LayoutDashboard,
  Plus, Edit, Trash2, Check, X, Eye, ChevronLeft,
  Youtube, Music2, Instagram, Send, MapPin, Sparkles, Globe,
  FileText, Coins
} from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Admin Navigation
const AdminNav = () => {
  const { t, i18n } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();

  const navItems = [
    { to: "/admin", icon: LayoutDashboard, label: t("admin.dashboard"), exact: true },
    { to: "/admin/task-requests", icon: FileText, label: t("admin.taskRequests") },
    { to: "/admin/tasks", icon: ListTodo, label: t("admin.tasks") },
    { to: "/admin/submissions", icon: Upload, label: t("admin.submissions") },
    { to: "/admin/users", icon: Users, label: t("admin.users") },
    { to: "/admin/withdrawals", icon: Wallet, label: t("admin.withdrawals") },
  ];

  const isActive = (path, exact) => {
    if (exact) return location.pathname === path;
    return location.pathname.startsWith(path);
  };

  return (
    <nav className="bg-white border-b-2 border-black sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4">
        <div className="flex items-center justify-between h-16">
          <div className="flex items-center gap-4">
            <Link to="/dashboard" className="flex items-center gap-2 text-gray-600 hover:text-black">
              <ChevronLeft className="w-5 h-5" />
              <span className="hidden sm:inline">Panel użytkownika</span>
            </Link>
            <div className="h-6 w-px bg-gray-300"></div>
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-red-100 rounded-lg border-2 border-black flex items-center justify-center">
                <Sparkles className="w-5 h-5 text-red-500" />
              </div>
              <span className="font-bold font-[Fredoka]">Admin</span>
            </div>
          </div>

          <div className="hidden md:flex items-center gap-1">
            {navItems.map(item => (
              <Link
                key={item.to}
                to={item.to}
                className={`flex items-center gap-2 px-3 py-2 rounded-lg font-medium transition-colors ${
                  isActive(item.to, item.exact)
                    ? "bg-[hsl(var(--primary)/0.3)]"
                    : "hover:bg-gray-100"
                }`}
                data-testid={`admin-nav-${item.to.split("/").pop() || "dashboard"}`}
              >
                <item.icon className="w-4 h-4" />
                <span className="text-sm">{item.label}</span>
              </Link>
            ))}
          </div>

          <button
            onClick={() => navigate("/dashboard")}
            className="px-4 py-2 bg-gray-100 rounded-lg font-medium hover:bg-gray-200 transition-colors"
          >
            Wyjdź
          </button>
        </div>

        {/* Mobile Nav */}
        <div className="md:hidden flex gap-1 pb-3 overflow-x-auto">
          {navItems.map(item => (
            <Link
              key={item.to}
              to={item.to}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg font-medium whitespace-nowrap ${
                isActive(item.to, item.exact)
                  ? "bg-[hsl(var(--primary)/0.3)]"
                  : "bg-gray-100"
              }`}
            >
              <item.icon className="w-4 h-4" />
              <span className="text-sm">{item.label}</span>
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
  ];

  return (
    <div data-testid="admin-overview">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.dashboard")}</h1>
      
      <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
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
    reward_points: 5,
    task_link: ""
  });

  useEffect(() => {
    fetchTasks();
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
      if (editingTask) {
        await axios.put(`${API}/admin/tasks/${editingTask.task_id}`, formData);
      } else {
        await axios.post(`${API}/admin/tasks`, formData);
      }
      toast.success(t("common.success"));
      setShowModal(false);
      setEditingTask(null);
      setFormData({ title: "", description: "", platform: "youtube", reward_points: 5, task_link: "" });
      fetchTasks();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  const handleDelete = async (taskId) => {
    if (!window.confirm("Czy na pewno chcesz usunąć to zadanie?")) return;
    try {
      await axios.delete(`${API}/admin/tasks/${taskId}`);
      toast.success(t("common.success"));
      fetchTasks();
    } catch (error) {
      toast.error(t("common.error"));
    }
  };

  const openEditModal = (task) => {
    setEditingTask(task);
    setFormData({
      title: task.title,
      description: task.description,
      platform: task.platform,
      reward_points: task.reward_points,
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
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-3xl font-bold font-[Fredoka]">{t("admin.tasks")}</h1>
        <button
          onClick={() => {
            setEditingTask(null);
            setFormData({ title: "", description: "", platform: "youtube", reward_points: 5, task_link: "" });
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
            <div className="flex items-center gap-4">
              <div className={`w-12 h-12 rounded-xl border-2 border-black flex items-center justify-center platform-${task.platform}`}>
                {getPlatformIcon(task.platform)}
              </div>
              <div className="flex-1">
                <h3 className="font-bold">{task.title}</h3>
                <p className="text-sm text-gray-500">{task.platform} • {task.reward_points} pkt</p>
              </div>
              <div className="flex items-center gap-2">
                <span className={`px-3 py-1 rounded-full text-sm ${task.is_active ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-500"}`}>
                  {task.is_active ? "Aktywne" : "Nieaktywne"}
                </span>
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
                <label className="block text-sm font-medium mb-2">Tytuł</label>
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
                <label className="block text-sm font-medium mb-2">Opis</label>
                <textarea
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  className="w-full input-kawaii min-h-[100px] py-3"
                  required
                  data-testid="task-description-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Platforma</label>
                <select
                  value={formData.platform}
                  onChange={(e) => setFormData({ ...formData, platform: e.target.value })}
                  className="w-full input-kawaii"
                  data-testid="task-platform-select"
                >
                  <option value="youtube">YouTube</option>
                  <option value="tiktok">TikTok</option>
                  <option value="instagram">Instagram</option>
                  <option value="telegram">Telegram</option>
                  <option value="google_maps">Google Maps</option>
                </select>
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Nagroda (punkty)</label>
                <input
                  type="number"
                  value={formData.reward_points}
                  onChange={(e) => setFormData({ ...formData, reward_points: parseInt(e.target.value) })}
                  className="w-full input-kawaii"
                  min="1"
                  required
                  data-testid="task-reward-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Link do zadania</label>
                <input
                  type="url"
                  value={formData.task_link}
                  onChange={(e) => setFormData({ ...formData, task_link: e.target.value })}
                  className="w-full input-kawaii"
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

  useEffect(() => {
    fetchSubmissions();
  }, [filter]);

  const fetchSubmissions = () => {
    setLoading(true);
    axios.get(`${API}/admin/submissions${filter ? `?status=${filter}` : ""}`)
      .then(res => setSubmissions(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  const handleReview = async (submissionId, status) => {
    try {
      await axios.put(`${API}/admin/submissions/${submissionId}`, { status });
      toast.success(t("common.success"));
      fetchSubmissions();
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
    <div data-testid="admin-submissions">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.submissions")}</h1>

      {/* Filters */}
      <div className="flex gap-2 mb-6">
        {["pending", "approved", "rejected", ""].map(status => (
          <button
            key={status}
            onClick={() => setFilter(status)}
            className={`px-4 py-2 rounded-xl border-2 border-black font-medium ${
              filter === status ? "bg-[hsl(var(--primary))]" : "bg-white"
            }`}
            data-testid={`filter-${status || "all"}`}
          >
            {status === "" ? "Wszystkie" : t(`tasks.status.${status}`)}
          </button>
        ))}
      </div>

      {submissions.length === 0 ? (
        <p className="text-gray-500">Brak zgłoszeń</p>
      ) : (
        <div className="space-y-4">
          {submissions.map(sub => (
            <div key={sub.submission_id} className="card-kawaii p-4 bg-white" data-testid={`admin-submission-${sub.submission_id}`}>
              <div className="flex items-start gap-4">
                <img
                  src={`${BACKEND_URL}${sub.screenshot_url}`}
                  alt="Screenshot"
                  className="w-24 h-24 object-cover rounded-xl border-2 border-black cursor-pointer"
                  onClick={() => setViewingImage(`${BACKEND_URL}${sub.screenshot_url}`)}
                />
                <div className="flex-1">
                  <h3 className="font-bold">{sub.task_title}</h3>
                  <p className="text-sm text-gray-500">
                    @{sub.user_nickname} • {new Date(sub.created_at).toLocaleString()}
                  </p>
                  <span className={`inline-block mt-2 px-3 py-1 border-2 rounded-full text-sm font-semibold status-${sub.status}`}>
                    {t(`tasks.status.${sub.status}`)}
                  </span>
                </div>
                {sub.status === "pending" && (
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
  const navigate = useNavigate();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedUser, setSelectedUser] = useState(null);
  const [pointsAmount, setPointsAmount] = useState("");
  const [pointsNote, setPointsNote] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [showActionsMenu, setShowActionsMenu] = useState(null);

  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = () => {
    axios.get(`${API}/admin/users`)
      .then(res => setUsers(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  const openPointsModal = (user) => {
    setSelectedUser(user);
    setPointsAmount("");
    setPointsNote("");
    setShowModal(true);
    setShowActionsMenu(null);
  };

  const handleBlockUser = async (userId) => {
    try {
      await axios.put(`${API}/admin/users/${userId}/block`);
      toast.success("Status użytkownika zmieniony");
      fetchUsers();
    } catch (error) {
      const errorMsg = error.response?.data?.detail;
      toast.error(typeof errorMsg === 'string' ? errorMsg : "Wystąpił błąd");
    }
    setShowActionsMenu(null);
  };

  const handleAddPoints = async (e) => {
    e.preventDefault();
    if (!selectedUser || !pointsAmount) return;

    try {
      await axios.put(`${API}/admin/users/${selectedUser.user_id}/points`, {
        points: parseInt(pointsAmount),
        note: pointsNote
      });
      toast.success("Punkty zaktualizowane!");
      setShowModal(false);
      fetchUsers();
    } catch (error) {
      toast.error("Wystąpił błąd");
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
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.users")}</h1>

      <div className="card-kawaii overflow-hidden bg-white">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-gray-50 border-b-2 border-black">
              <tr>
                <th className="px-4 py-3 text-left font-semibold">Nickname</th>
                <th className="px-4 py-3 text-left font-semibold">Email</th>
                <th className="px-4 py-3 text-left font-semibold">Punkty</th>
                <th className="px-4 py-3 text-left font-semibold">IP</th>
                <th className="px-4 py-3 text-left font-semibold">Status</th>
                <th className="px-4 py-3 text-left font-semibold">Akcje</th>
              </tr>
            </thead>
            <tbody>
              {users.map(user => (
                <tr key={user.user_id} className={`border-b border-gray-200 ${user.is_blocked ? 'bg-red-50' : ''}`} data-testid={`admin-user-${user.user_id}`}>
                  <td className="px-4 py-3">
                    <div className="font-medium">@{user.nickname}</div>
                    <div className="text-xs text-gray-500">{user.email}</div>
                  </td>
                  <td className="px-4 py-3 text-gray-600 text-sm">
                    {user.payout_method ? `${user.payout_method}: ${user.payout_details}` : "-"}
                  </td>
                  <td className="px-4 py-3">
                    <span className="px-3 py-1 bg-[hsl(var(--accent))] rounded-full font-bold">
                      {user.points} pkt
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="text-xs font-mono text-gray-500">
                      {user.last_ip || user.ip_address || "-"}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    {user.is_blocked ? (
                      <span className="px-2 py-1 bg-red-100 text-red-700 rounded text-xs font-semibold">
                        ZABLOKOWANY
                      </span>
                    ) : user.role === "admin" ? (
                      <span className="px-2 py-1 bg-purple-100 text-purple-700 rounded text-xs font-semibold">
                        ADMIN
                      </span>
                    ) : (
                      <span className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs font-semibold">
                        AKTYWNY
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="relative">
                      <button
                        onClick={() => setShowActionsMenu(showActionsMenu === user.user_id ? null : user.user_id)}
                        className="flex items-center gap-2 px-3 py-2 bg-gray-100 border-2 border-black rounded-lg font-semibold text-sm hover:bg-gray-200"
                        data-testid={`actions-${user.user_id}`}
                      >
                        Akcje ▼
                      </button>
                      
                      {showActionsMenu === user.user_id && (
                        <div className="absolute right-0 mt-2 w-48 bg-white border-2 border-black rounded-xl shadow-lg z-50">
                          <button
                            onClick={() => openPointsModal(user)}
                            className="w-full px-4 py-2 text-left hover:bg-gray-100 flex items-center gap-2"
                          >
                            <Coins className="w-4 h-4" />
                            Zarządzaj punktami
                          </button>
                          {user.role !== "admin" && (
                            <button
                              onClick={() => handleBlockUser(user.user_id)}
                              className={`w-full px-4 py-2 text-left flex items-center gap-2 ${
                                user.is_blocked 
                                  ? "hover:bg-green-100 text-green-700" 
                                  : "hover:bg-red-100 text-red-700"
                              }`}
                            >
                              {user.is_blocked ? (
                                <>
                                  <Check className="w-4 h-4" />
                                  Odblokuj
                                </>
                              ) : (
                                <>
                                  <X className="w-4 h-4" />
                                  Zablokuj
                                </>
                              )}
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Points Modal */}
      {showModal && selectedUser && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            className="card-kawaii p-6 bg-white w-full max-w-md"
          >
            <h2 className="text-xl font-bold font-[Fredoka] mb-4">
              Zarządzaj punktami - @{selectedUser.nickname}
            </h2>
            <p className="text-gray-600 mb-4">
              Aktualny balans: <span className="font-bold">{selectedUser.points} pkt</span>
            </p>
            
            <form onSubmit={handleAddPoints} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-2">
                  Ilość punktów (ujemna = odejmij)
                </label>
                <input
                  type="number"
                  value={pointsAmount}
                  onChange={(e) => setPointsAmount(e.target.value)}
                  className="w-full input-kawaii"
                  placeholder="np. 50 lub -20"
                  required
                  data-testid="points-amount-input"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium mb-2">Notatka (opcjonalnie)</label>
                <input
                  type="text"
                  value={pointsNote}
                  onChange={(e) => setPointsNote(e.target.value)}
                  className="w-full input-kawaii"
                  placeholder="np. Bonus za aktywność"
                  data-testid="points-note-input"
                />
              </div>
              
              <div className="flex gap-3 pt-4">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="flex-1 py-3 bg-gray-100 rounded-xl font-bold"
                >
                  Anuluj
                </button>
                <button
                  type="submit"
                  className="flex-1 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii"
                  data-testid="points-submit-btn"
                >
                  Zapisz
                </button>
              </div>
            </form>
          </motion.div>
        </div>
      )}
    </div>
  );
};

// Admin Task Requests (User submitted tasks)
const AdminTaskRequests = () => {
  const { t } = useTranslation();
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("pending");

  useEffect(() => {
    fetchRequests();
  }, [filter]);

  const fetchRequests = () => {
    setLoading(true);
    axios.get(`${API}/admin/task-requests${filter ? `?status=${filter}` : ""}`)
      .then(res => setRequests(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  const handleReview = async (requestId, status) => {
    try {
      await axios.put(`${API}/admin/task-requests/${requestId}`, { status });
      toast.success(status === "approved" ? "Zadanie zaakceptowane i dodane!" : "Zgłoszenie odrzucone");
      fetchRequests();
    } catch (error) {
      toast.error("Wystąpił błąd");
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
    return (
      <div className="flex items-center justify-center py-20">
        <div className="w-12 h-12 border-4 border-[hsl(var(--primary))] border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div data-testid="admin-task-requests">
      <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("admin.taskRequests")}</h1>

      {/* Info box */}
      <div className="p-4 bg-[hsl(var(--secondary)/0.3)] border-2 border-[hsl(var(--secondary))] rounded-xl mb-6">
        <p className="text-sm">
          <strong>Instrukcja:</strong> Sprawdź czy użytkownik zapłacił na Revolut ({" "}
          <a href="https://revolut.me/valent59m2" target="_blank" rel="noopener noreferrer" className="text-blue-600 hover:underline">
            revolut.me/valent59m2
          </a>
          {" "}) z komentarzem zawierającym jego nickname. Po weryfikacji płatności zatwierdź zgłoszenie.
        </p>
      </div>

      {/* Filters */}
      <div className="flex gap-2 mb-6">
        {["pending", "approved", "rejected", ""].map(status => (
          <button
            key={status}
            onClick={() => setFilter(status)}
            className={`px-4 py-2 rounded-xl border-2 border-black font-medium ${
              filter === status ? "bg-[hsl(var(--primary))]" : "bg-white"
            }`}
            data-testid={`filter-req-${status || "all"}`}
          >
            {status === "" ? "Wszystkie" : status === "pending" ? "Oczekujące" : status === "approved" ? "Zaakceptowane" : "Odrzucone"}
          </button>
        ))}
      </div>

      {requests.length === 0 ? (
        <p className="text-gray-500">Brak zgłoszeń</p>
      ) : (
        <div className="space-y-4">
          {requests.map(req => (
            <div key={req.request_id} className="card-kawaii p-4 bg-white" data-testid={`admin-task-request-${req.request_id}`}>
              <div className="flex items-start gap-4">
                <div className={`w-14 h-14 rounded-xl border-2 border-black flex items-center justify-center platform-${req.platform}`}>
                  {getPlatformIcon(req.platform)}
                </div>
                <div className="flex-1">
                  <div className="flex items-start justify-between mb-2">
                    <div>
                      <h3 className="font-bold text-lg">{req.title}</h3>
                      <p className="text-sm text-gray-500">
                        od @{req.user_nickname} • {new Date(req.created_at).toLocaleString()}
                      </p>
                    </div>
                    <span className={`px-3 py-1 border-2 rounded-full text-sm font-semibold status-${req.status}`}>
                      {req.status === "pending" ? "Oczekuje" : req.status === "approved" ? "Zaakceptowane" : "Odrzucone"}
                    </span>
                  </div>
                  
                  <p className="text-gray-700 mb-3">{req.description}</p>
                  
                  <div className="flex flex-wrap gap-3 mb-3">
                    <span className="px-3 py-1 bg-green-100 text-green-700 rounded-full text-sm font-semibold">
                      Do akceptacji: {req.net_amount || (req.payment_amount - 1)} PLN
                    </span>
                    <span className="px-3 py-1 bg-gray-100 text-gray-500 rounded-full text-sm">
                      (wpłata: {req.payment_amount} PLN - 1 PLN prowizji)
                    </span>
                    <span className="px-3 py-1 bg-purple-100 text-purple-700 rounded-full text-sm font-semibold">
                      Nagroda: {req.reward_points} pkt
                    </span>
                    <a
                      href={req.task_link}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-3 py-1 bg-gray-100 text-gray-700 rounded-full text-sm hover:bg-gray-200"
                    >
                      Link →
                    </a>
                  </div>
                  
                  <p className="text-sm text-gray-500 mb-3">
                    Szukaj przelewu z komentarzem: <span className="font-mono bg-gray-100 px-2 py-1 rounded">@{req.user_nickname}</span>
                  </p>
                </div>
              </div>
              
              {req.status === "pending" && (
                <div className="flex gap-2 mt-4 pt-4 border-t border-gray-200">
                  <button
                    onClick={() => handleReview(req.request_id, "approved")}
                    className="flex-1 py-2 bg-green-100 text-green-700 rounded-xl font-semibold hover:bg-green-200 flex items-center justify-center gap-2"
                    data-testid={`approve-req-${req.request_id}`}
                  >
                    <Check className="w-5 h-5" />
                    Zatwierdź (płatność ok)
                  </button>
                  <button
                    onClick={() => handleReview(req.request_id, "rejected")}
                    className="flex-1 py-2 bg-red-100 text-red-700 rounded-xl font-semibold hover:bg-red-200 flex items-center justify-center gap-2"
                    data-testid={`reject-req-${req.request_id}`}
                  >
                    <X className="w-5 h-5" />
                    Odrzuć
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

// Admin Withdrawals Management
const AdminWithdrawals = () => {
  const { t } = useTranslation();
  const [withdrawals, setWithdrawals] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState("pending");

  useEffect(() => {
    fetchWithdrawals();
  }, [filter]);

  const fetchWithdrawals = () => {
    setLoading(true);
    axios.get(`${API}/admin/withdrawals${filter ? `?status=${filter}` : ""}`)
      .then(res => setWithdrawals(res.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  };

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
      <div className="flex gap-2 mb-6">
        {["pending", "completed", "rejected", ""].map(status => (
          <button
            key={status}
            onClick={() => setFilter(status)}
            className={`px-4 py-2 rounded-xl border-2 border-black font-medium ${
              filter === status ? "bg-[hsl(var(--primary))]" : "bg-white"
            }`}
            data-testid={`filter-wd-${status || "all"}`}
          >
            {status === "" ? "Wszystkie" : t(`withdrawals.status.${status}`)}
          </button>
        ))}
      </div>

      {withdrawals.length === 0 ? (
        <p className="text-gray-500">Brak wypłat</p>
      ) : (
        <div className="space-y-4">
          {withdrawals.map(wd => (
            <div key={wd.withdrawal_id} className="card-kawaii p-4 bg-white" data-testid={`admin-withdrawal-${wd.withdrawal_id}`}>
              <div className="flex items-center gap-4">
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-1">
                    <span className="text-2xl font-bold font-[Fredoka]">{wd.amount} PLN</span>
                    <span className={`px-3 py-1 border-2 rounded-full text-sm font-semibold status-${wd.status}`}>
                      {t(`withdrawals.status.${wd.status}`)}
                    </span>
                  </div>
                  <p className="text-gray-600">
                    @{wd.user_nickname} • {wd.payout_method}: {wd.payout_details}
                  </p>
                  <p className="text-sm text-gray-400">
                    {new Date(wd.created_at).toLocaleString()}
                  </p>
                </div>
                {wd.status === "pending" && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleUpdate(wd.withdrawal_id, "completed")}
                      className="px-4 py-2 bg-green-100 text-green-600 rounded-xl font-semibold hover:bg-green-200"
                      data-testid={`complete-${wd.withdrawal_id}`}
                    >
                      {t("admin.markCompleted")}
                    </button>
                    <button
                      onClick={() => handleUpdate(wd.withdrawal_id, "rejected")}
                      className="px-4 py-2 bg-red-100 text-red-600 rounded-xl font-semibold hover:bg-red-200"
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

// Main Admin Dashboard Component
export default function AdminDashboard() {
  return (
    <div className="min-h-screen bg-[hsl(var(--background))]">
      <AdminNav />
      <main className="max-w-7xl mx-auto px-4 py-8">
        <Routes>
          <Route index element={<AdminOverview />} />
          <Route path="task-requests" element={<AdminTaskRequests />} />
          <Route path="tasks" element={<AdminTasks />} />
          <Route path="submissions" element={<AdminSubmissions />} />
          <Route path="users" element={<AdminUsers />} />
          <Route path="withdrawals" element={<AdminWithdrawals />} />
        </Routes>
      </main>
    </div>
  );
}
