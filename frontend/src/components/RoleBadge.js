import { useTranslation } from "react-i18next";

const COLORS = {
  owner: "bg-amber-200 text-amber-900",
  admin: "bg-purple-200 text-purple-900",
  influencer: "bg-pink-200 text-pink-900",
  tester: "bg-sky-200 text-sky-900",
};

export default function RoleBadge({ role }) {
  const { t } = useTranslation();
  if (!role || role === "user") return null;
  return (
    <span className={`px-2 py-0.5 rounded-full text-xs font-bold ${COLORS[role] || "bg-gray-200"}`}>
      {t(`roles.${role}`)}
    </span>
  );
}
