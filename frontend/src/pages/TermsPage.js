import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Sparkles } from "lucide-react";

export default function TermsPage() {
  const { t } = useTranslation();
  const rules = [
    t("terms.oneAccount"),
    t("terms.blik"),
    t("terms.rate"),
    t("terms.comment"),
    t("terms.maps"),
    t("terms.referral"),
    t("terms.payoutFee"),
    t("terms.blikFee"),
  ];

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
          <Link to="/register" className="font-semibold hover:underline">
            {t("auth.register")}
          </Link>
        </div>
      </header>
      <main className="max-w-3xl mx-auto px-4 py-8" data-testid="terms-page">
        <div className="card-kawaii p-6 sm:p-8 bg-white">
          <h1 className="text-3xl font-bold font-[Fredoka] mb-3">{t("terms.title")}</h1>
          <p className="text-gray-600 mb-6">{t("terms.intro")}</p>
          <ul className="space-y-3 list-disc list-inside text-gray-700">
            {rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
      </main>
    </div>
  );
}
