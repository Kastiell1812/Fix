const BACKEND_URL = (process.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");

export default function Avatar({ user, size = 40 }) {
  const label = (user?.nickname || user?.name || "?").slice(0, 2).toUpperCase();
  const src = user?.picture
    ? (user.picture.startsWith("http") ? user.picture : `${BACKEND_URL}${user.picture}`)
    : "";
  if (src) {
    return (
      <img
        src={src}
        alt={label}
        className="rounded-full border-2 border-black object-cover"
        style={{ width: size, height: size }}
      />
    );
  }
  return (
    <span
      className="inline-flex items-center justify-center rounded-full border-2 border-black bg-[hsl(var(--secondary))] font-bold"
      style={{ width: size, height: size, fontSize: size / 3 }}
    >
      {label}
    </span>
  );
}
