import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";

export default function FaqPage() {
  const { t } = useTranslation();
  const items = ["comment", "fees", "payout", "maps", "rate", "referral", "levels"];
  return (
    <div className="min-h-screen bg-[hsl(var(--background))] px-4 py-8">
      <main className="max-w-3xl mx-auto card-kawaii p-6 bg-white" data-testid="faq-page">
        <h1 className="text-3xl font-bold font-[Fredoka] mb-6">{t("faq.title")}</h1>
        <div className="space-y-4">
          {items.map((key) => (
            <div key={key}>
              <h2 className="font-bold">{t(`faq.${key}Q`)}</h2>
              <p className="text-gray-600">{t(`faq.${key}A`)}</p>
            </div>
          ))}
        </div>
        <Link to="/" className="inline-block mt-6 font-semibold hover:underline">{t("common.back")}</Link>
      </main>
    </div>
  );
}
