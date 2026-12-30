import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useTranslation } from "react-i18next";
import axios from "axios";
import { Sparkles } from "lucide-react";
import { API } from "../api";

// React Strict Mode remounts effects in development, which would otherwise
// unsubscribe twice and replace the first success message with "already off".
const unsubscribeRequests = new Map();

function unsubscribeOnce(token) {
  if (!unsubscribeRequests.has(token)) {
    unsubscribeRequests.set(
      token,
      axios.get(`${API}/email/unsubscribe`, { params: { token } }).then((res) => res.data),
    );
  }
  return unsubscribeRequests.get(token);
}

export default function UnsubscribePage() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [status, setStatus] = useState(token ? "loading" : "invalid");
  const [already, setAlready] = useState(false);

  useEffect(() => {
    if (!token) {
      setStatus("invalid");
      return;
    }
    let cancelled = false;
    unsubscribeOnce(token)
      .then((data) => {
        if (cancelled) return;
        setAlready(Boolean(data?.already));
        setStatus("ok");
      })
      .catch(() => {
        if (!cancelled) setStatus("invalid");
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  const title = status === "ok"
    ? (already ? t("unsubscribe.alreadyTitle") : t("unsubscribe.okTitle"))
    : status === "loading"
      ? t("unsubscribe.loading")
      : t("unsubscribe.invalidTitle");
  const body = status === "ok"
    ? (already ? t("unsubscribe.alreadyBody") : t("unsubscribe.okBody"))
    : status === "loading"
      ? t("unsubscribe.loading")
      : t("unsubscribe.invalidBody");

  return (
    <div className="min-h-screen bg-[hsl(var(--background))]">
      <header className="border-b-2 border-black bg-white">
        <div className="max-w-3xl mx-auto px-4 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <span className="inline-flex w-10 h-10 bg-[hsl(var(--primary))] rounded-xl border-2 border-black items-center justify-center">
              <Sparkles className="w-6 h-6" />
            </span>
            <span className="font-bold text-xl font-[Fredoka]">TaskPay</span>
          </Link>
        </div>
      </header>
      <main className="max-w-lg mx-auto px-4 py-10" data-testid="unsubscribe-page">
        <div className="card-kawaii p-6 sm:p-8 bg-white text-center">
          <h1 className="text-2xl font-bold font-[Fredoka] mb-3">{title}</h1>
          <p className="text-gray-600 mb-6">{body}</p>
          <Link
            to="/"
            className="inline-flex px-6 py-3 bg-[hsl(var(--primary))] border-2 border-black rounded-xl font-bold btn-kawaii"
          >
            {t("unsubscribe.home")}
          </Link>
        </div>
      </main>
    </div>
  );
}
