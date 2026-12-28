import { useEffect, useState } from "react";
import axios from "axios";
import { Bell } from "lucide-react";
import { useTranslation } from "react-i18next";
import { API } from "../api";

export default function NotificationBell() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);

  const load = () => {
    axios.get(`${API}/notifications`)
      .then((res) => {
        setItems(res.data.items || []);
        setUnread(res.data.unread || 0);
      })
      .catch(() => {});
  };

  useEffect(() => {
    load();
    const timer = setInterval(load, 30000);
    return () => clearInterval(timer);
  }, []);

  const toggle = async () => {
    const next = !open;
    setOpen(next);
    if (next && unread) {
      await axios.post(`${API}/notifications/read`).catch(() => {});
      setUnread(0);
      setItems((current) => current.map((item) => ({ ...item, read: true })));
    }
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={toggle}
        className="relative inline-flex items-center justify-center w-8 h-8 sm:w-10 sm:h-10 rounded-xl border-2 border-black bg-white shrink-0"
        data-testid="notification-bell"
        aria-label={t("notifications.title")}
        title={t("notifications.title")}
      >
        <Bell className="w-4 h-4" />
        {unread > 0 && (
          <span className="absolute -top-1 -right-1 min-w-5 h-5 px-1 bg-red-500 text-white text-xs rounded-full flex items-center justify-center">
            {unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 mt-2 w-72 bg-white border-2 border-black rounded-xl shadow-[4px_4px_0px_0px_rgba(0,0,0,1)] z-50 max-h-80 overflow-auto">
          {items.length === 0 ? (
            <p className="p-3 text-sm text-gray-500">{t("notifications.empty")}</p>
          ) : (
            items.map((item) => (
              <div key={item.notification_id} className="p-3 border-b border-gray-100">
                <p className="font-semibold text-sm">{item.title}</p>
                <p className="text-xs text-gray-600">{item.body}</p>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
