export default function DisplayName({ user, name, className = "" }) {
  const label = name || user?.nickname || user?.name || "";
  const approved = user?.approved_tasks || 0;
  const gold = user?.gold_nickname || approved >= 20;
  const legend = user?.legend || approved >= 50;
  return (
    <span className={`inline-flex items-center gap-1 ${className}`}>
      {legend && <span aria-hidden="true">👑</span>}
      <span className={gold ? "gold-shimmer font-bold" : ""}>{label}</span>
    </span>
  );
}
