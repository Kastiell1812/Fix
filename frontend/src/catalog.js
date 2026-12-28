export const PLATFORM_ACTIONS = {
  youtube: ["like", "comment", "subscribe"],
  telegram: ["subscribe", "like", "comment"],
  instagram: ["subscribe", "like", "comment"],
  tiktok: ["subscribe", "like", "comment"],
  facebook: ["subscribe", "like", "comment"],
  znanylekarz: ["review"],
  google_maps: ["review"],
};

export const PLATFORMS = Object.keys(PLATFORM_ACTIONS);

export const PLATFORM_LABELS = {
  youtube: "YouTube",
  telegram: "Telegram",
  instagram: "Instagram",
  tiktok: "TikTok",
  facebook: "Facebook",
  znanylekarz: "ZnanyLekarz",
  google_maps: "Google Maps",
};

export const STAFF_ROLES = ["tester", "influencer", "admin", "owner"];
export const MANAGER_ROLES = ["admin", "owner"];
export const REVIEW_ROLES = ["admin", "owner"];

export function isStaffRole(role) {
  return STAFF_ROLES.includes(role);
}

export function isManagerRole(role) {
  return MANAGER_ROLES.includes(role);
}

export function canReviewSubmissions(role) {
  return REVIEW_ROLES.includes(role);
}
