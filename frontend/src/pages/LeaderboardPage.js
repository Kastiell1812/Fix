import { useEffect, useState } from "react";
import axios from "axios";
import { useTranslation } from "react-i18next";
import { API } from "../api";
import DisplayName from "../components/DisplayName";
import Avatar from "../components/Avatar";
import RoleBadge from "../components/RoleBadge";

export default function LeaderboardPage({ Shell }) {
  const { t } = useTranslation();
  const [rows, setRows] = useState([]);
  const [profile, setProfile] = useState(null);

  useEffect(() => {
    axios.get(`${API}/leaderboard`).then((res) => setRows(res.data)).catch(() => setRows([]));
  }, []);

  const openProfile = async (userId) => {
    const res = await axios.get(`${API}/public/users/${userId}`);
    setProfile(res.data);
  };

  return (
    <Shell>
      <main className="max-w-3xl mx-auto px-4 py-8" data-testid="leaderboard-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("nav.leaderboard")}</h1>
        <div className="space-y-3">
          {rows.map((row) => (
            <button
              key={row.user_id}
              type="button"
              onClick={() => openProfile(row.user_id)}
              className="card-kawaii p-4 bg-white flex items-center justify-between w-full text-left"
            >
              <div className="flex items-center gap-3">
                <span className="font-bold w-8">#{row.rank}</span>
                <Avatar user={row} size={36} />
                {row.crown && !row.legend && !row.diamond && <span>👑</span>}
                <DisplayName user={row} name={row.nickname} showRole />
                <span className="text-xs px-2 py-1 rounded-full bg-gray-100">{t(`levels.${row.level}`)}</span>
              </div>
              <span className="font-semibold">{row.approved_tasks}</span>
            </button>
          ))}
        </div>
        {profile && (
          <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50" onClick={() => setProfile(null)}>
            <div className="card-kawaii p-6 bg-white max-w-md w-full" data-testid="public-profile-card" onClick={(e) => e.stopPropagation()}>
              <div className="flex items-center gap-3 mb-3">
                <Avatar user={profile} size={56} />
                <div>
                  <DisplayName user={profile} name={profile.nickname} />
                  <div className="mt-1"><RoleBadge role={profile.role} /></div>
                </div>
              </div>
              <p>{t(`levels.${profile.level}`)}</p>
              <p>{t("leaderboard.approved")}: {profile.approved_tasks}</p>
              <p className="text-sm text-gray-500">{t("leaderboard.joined")}: {profile.created_at ? new Date(profile.created_at).toLocaleDateString() : "-"}</p>
              <div className="flex flex-wrap gap-2 mt-3">
                {(profile.achievements || []).map((badge) => (
                  <span key={badge} className="px-2 py-1 rounded-full bg-[hsl(var(--accent))] text-xs font-bold">{t(`badges.${badge}`)}</span>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>
    </Shell>
  );
}
