import { useTranslation } from "react-i18next";

export default function PayoutProgress({ points = 0 }) {
  const { t } = useTranslation();
  const current = Number(points) || 0;
  const remaining = Math.max(0, 20 - current);
  const pct = Math.min(100, (current / 20) * 100);
  return (
    <div className="card-kawaii p-4 bg-white" data-testid="payout-progress">
      <div className="flex justify-between text-sm mb-2">
        <span>{remaining > 0 ? t("payoutProgress.left", { amount: remaining.toFixed(2) }) : t("payoutProgress.ready")}</span>
        <span>{current.toFixed(2)} / 20 zł</span>
      </div>
      <div className="h-3 bg-gray-100 border-2 border-black rounded-full overflow-hidden">
        <div className="h-full bg-[hsl(var(--primary))]" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
