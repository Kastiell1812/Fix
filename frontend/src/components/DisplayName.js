import RoleBadge from "./RoleBadge";

function resolveStyle(user) {
  if (user?.nick_style) return user.nick_style;
  const approved = user?.approved_tasks || 0;
  if (user?.diamond || approved >= 100) return "diamond";
  if (user?.legend || approved >= 50) return "legend";
  if (user?.gold_nickname || approved >= 20) return "gold";
  return "none";
}

export default function DisplayName({ user, name, showRole = false, className = "" }) {
  const label = name || user?.nickname || user?.name || "";
  const style = resolveStyle(user);
  const diamond = style === "diamond" || style === "crown_diamond" || Boolean(user?.diamond && !user?.nick_style);
  const crown = Boolean(
    user?.has_crown
    || user?.crown
    || style === "legend"
    || style === "crown_diamond"
    || ((user?.legend || (user?.approved_tasks || 0) >= 50) && !user?.nick_style)
  );
  const goldGlow = !diamond && (style === "gold" || style === "legend" || Boolean(user?.gold_nickname && !user?.nick_style));
  const shimmer = diamond ? "diamond-shimmer" : goldGlow ? "gold-shimmer" : "";

  return (
    <span className={`inline-flex items-center gap-1 ${className}`}>
      {diamond ? <span aria-hidden="true">💎</span> : null}
      {crown ? <span aria-hidden="true">👑</span> : null}
      <span className={shimmer ? `${shimmer} font-bold` : ""}>{label}</span>
      {showRole && <RoleBadge role={user?.role} />}
    </span>
  );
}
