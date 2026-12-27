import type { Branding } from "./api";

/* Apply /api/config branding: page title, optional favicon from the logo
   URL, locale and the `colors` CSS custom properties (white-label contract
   shared with the legacy vanilla UI). */
export function applyBranding(cfg: Branding): void {
  if (cfg.name) document.title = cfg.name;
  if (cfg.locale) document.documentElement.lang = cfg.locale;
  if (cfg.colors) {
    for (const [k, v] of Object.entries(cfg.colors)) {
      document.documentElement.style.setProperty(k, v);
    }
  }
  if (cfg.logo) {
    let link = document.querySelector<HTMLLinkElement>("link[rel=icon]");
    if (!link) {
      link = document.createElement("link");
      link.rel = "icon";
      document.head.appendChild(link);
    }
    link.href = cfg.logo;
  }
}
