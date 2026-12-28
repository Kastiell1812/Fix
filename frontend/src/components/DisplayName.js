import RoleBadge from "./RoleBadge";

export default function DisplayName({ user, name, showRole = false, className = "" }) {
  const label = name || user?.nickname || user?.name || "";
  const approved = user?.approved_tasks || 0;
  const diamond = user?.diamond || approved >= 100;
  const legend = user?.legend || approved >= 50;
  const gold = user?.gold_nickname || approved >= 20;
  const shimmer = diamond ? "diamond-shimmer" : gold ? "gold-shimmer" : "";
  return (
    <span className={`inline-flex items-center gap-1 ${className}`}>
      {diamond ? <span aria-hidden="true">💎</span> : legend ? <span aria-hidden="true">👑</span> : null}
      <span className={shimmer ? `${shimmer} font-bold` : ""}>{label}</span>
      {showRole && <RoleBadge role={user?.role} />}
    </span>
  );
}
