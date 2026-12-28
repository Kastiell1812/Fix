import { useEffect, useState } from "react";
import axios from "axios";
import { useTranslation } from "react-i18next";
import { API } from "../api";

export default function HistoryPage({ Shell }) {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);

  useEffect(() => {
    axios.get(`${API}/transactions/my`).then((res) => setRows(res.data)).catch(() => setRows([]));
  }, []);

  return (
    <Shell>
      <main className="max-w-3xl mx-auto px-4 py-8" data-testid="history-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("nav.history")}</h1>
        <div className="space-y-3">
          {rows.length === 0 && <p className="text-gray-500">{t("history.empty")}</p>}
          {rows.map((row) => (
            <div key={row.transaction_id} className="card-kawaii p-4 bg-white flex justify-between gap-3">
              <div>
                <p className="font-semibold">{row.description}</p>
                <p className="text-xs text-gray-500">{row.type} • {new Date(row.created_at).toLocaleString()}</p>
              </div>
              <div className="text-right">
                <p className={`font-bold ${row.amount >= 0 ? "text-green-700" : "text-red-600"}`}>
                  {row.amount >= 0 ? "+" : ""}{Number(row.amount).toFixed(2)} zł
                </p>
                <p className="text-xs text-gray-500">{Number(row.balance_after).toFixed(2)} zł</p>
              </div>
            </div>
          ))}
        </div>
      </main>
    </Shell>
  );
}
