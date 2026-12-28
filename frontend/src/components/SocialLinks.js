import { Facebook, Globe, Instagram, Music2, Send, Youtube } from "lucide-react";

const ICONS = {
  telegram: Send,
  instagram: Instagram,
  tiktok: Music2,
  youtube: Youtube,
  facebook: Facebook,
  x: Globe,
  website: Globe,
};

export function visibleSocialLinks(config, placement) {
  if (placement === "footer" && config?.show_socials_in_footer === false) return [];
  if (placement === "profile" && config?.show_socials_in_profile_header === false) return [];
  return (config?.social_links || []).filter((link) => {
    if (!link?.enabled || !link?.url) return false;
    if (placement === "footer") return link.show_in_footer !== false;
    if (placement === "profile") return link.show_in_profile_header !== false;
    return true;
  });
}

export default function SocialLinks({ config, placement = "footer", className = "" }) {
  const links = visibleSocialLinks(config, placement);
  if (!links.length) return null;

  return (
    <div className={`flex flex-wrap gap-2 ${className}`} data-testid={`social-links-${placement}`}>
      {links.map((link) => {
        const Icon = ICONS[link.platform] || Globe;
        return (
          <a
            key={link.id || `${link.platform}-${link.url}`}
            href={link.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 px-3 py-2 rounded-xl border-2 border-black bg-white text-sm font-semibold text-[hsl(var(--foreground))] hover:bg-[hsl(var(--primary)/0.25)]"
            data-testid={`social-link-${link.platform}`}
            title={link.label || link.platform}
          >
            <Icon className="w-4 h-4" />
            <span>{link.label || link.platform}</span>
          </a>
        );
      })}
    </div>
  );
}
