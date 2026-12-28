export function apiErrorMessage(error, t) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) {
    const key = `errors.${detail}`;
    const translated = t(key);
    if (translated && translated !== key) {
      return translated;
    }
    return detail;
  }
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0];
    const raw = typeof first === "string" ? first : first?.msg;
    if (raw) {
      const cleaned = String(raw).replace(/^Value error,\s*/i, "");
      const key = `errors.${cleaned}`;
      const translated = t(key);
      if (translated && translated !== key) {
        return translated;
      }
      return cleaned;
    }
  }
  return t("common.error");
}
