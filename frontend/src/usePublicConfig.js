import { useEffect, useState } from "react";
import axios from "axios";
import { API } from "./api";
import { PLATFORMS } from "./catalog";

export const DEFAULT_PUBLIC_CONFIG = {
  enabled_platforms: PLATFORMS,
  show_mascot: true,
  show_hero_art: true,
  social_links: [],
  show_socials_in_footer: true,
  show_socials_in_profile_header: true,
};

export function enabledPlatforms(config) {
  const list = Array.isArray(config?.enabled_platforms) ? config.enabled_platforms : PLATFORMS;
  const cleaned = list.filter((item) => PLATFORMS.includes(item));
  return cleaned.length ? cleaned : PLATFORMS;
}

export default function usePublicConfig() {
  const [config, setConfig] = useState(DEFAULT_PUBLIC_CONFIG);

  useEffect(() => {
    axios.get(`${API}/public/config`)
      .then((res) => setConfig({ ...DEFAULT_PUBLIC_CONFIG, ...res.data }))
      .catch(() => setConfig(DEFAULT_PUBLIC_CONFIG));
  }, []);

  return config;
}
