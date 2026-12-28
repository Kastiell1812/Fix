const EVENT_NAME = "taskpay:coin-drop";

let lastDrop = { at: 0, amount: null };

export function emitCoinDrop(amount) {
  if (typeof window === "undefined") return;
  const value = Number(amount);
  const safeAmount = Number.isFinite(value) ? value : 0;
  const now = Date.now();
  if (now - lastDrop.at < 700 && lastDrop.amount === safeAmount) {
    return;
  }
  lastDrop = { at: now, amount: safeAmount };
  window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: { amount: safeAmount } }));
}

export function subscribeCoinDrop(handler) {
  if (typeof window === "undefined") {
    return () => {};
  }
  const listener = (event) => handler(event.detail || {});
  window.addEventListener(EVENT_NAME, listener);
  return () => window.removeEventListener(EVENT_NAME, listener);
}
