import { useEffect, useState } from "react";
import axios from "axios";
import { useTranslation } from "react-i18next";
import { API } from "../api";
import DisplayName from "../components/DisplayName";

export default function LeaderboardPage({ Shell }) {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);

  useEffect(() => {
    axios.get(`${API}/leaderboard`).then((res) => setRows(res.data)).catch(() => setRows([]));
  }, []);

  return (
    <Shell>
      <main className="max-w-3xl mx-auto px-4 py-8" data-testid="leaderboard-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("nav.leaderboard")}</h1>
        <div className="space-y-3">
          {rows.map((row) => (
            <div key={row.user_id} className="card-kawaii p-4 bg-white flex items-center justify-between">
              <div className="flex items-center gap-3">
                <span className="font-bold w-8">#{row.rank}</span>
                {row.crown && !row.legend && <span>👑</span>}
                <DisplayName user={row} name={row.nickname} />
                <span className="text-xs px-2 py-1 rounded-full bg-gray-100">{t(`levels.${row.level}`)}</span>
              </div>
              <span className="font-semibold">{row.approved_tasks}</span>
            </div>
          ))}
        </div>
      </main>
    </Shell>
  );
}
