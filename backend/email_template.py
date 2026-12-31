"""HTML and plain-text bodies for the Polish new-task notification email.

Layout is table-based with inline CSS so Gmail, Apple Mail, and Outlook can
render it. Images use absolute HTTPS URLs hosted on the public site.
"""
from __future__ import annotations

import html
from typing import Optional

BRAND_PINK = "#FF9AA2"
BRAND_PINK_SOFT = "#FFE4E8"
BRAND_PINK_CARD = "#FFF7F8"
BRAND_CREAM = "#FFFDF9"
BRAND_INK = "#2D2D2D"
BRAND_MUTED = "#5C5C5C"
BRAND_WHITE = "#FFFFFF"
BRAND_MINT = "#B5EAD7"
BRAND_LILAC = "#C7CEEA"
BRAND_NIGHT = "#1A1A2E"

PLATFORM_MARKS = {
    "youtube": "▶",
    "tiktok": "♪",
    "instagram": "◉",
    "telegram": "✈",
    "facebook": "f",
    "google_maps": "⌖",
    "znanylekarz": "+",
}

FONT_STACK = "Nunito, Trebuchet MS, Arial, Helvetica, sans-serif"
HEADING_STACK = "Fredoka, Trebuchet MS, Arial, Helvetica, sans-serif"


def platform_mark(platform_key: str) -> str:
    key = (platform_key or "").strip().lower()
    return PLATFORM_MARKS.get(key, "★")


def asset_url(site: str, path: str) -> str:
    return f"{site.rstrip('/')}{path}"


def _img(src: str, alt: str, *, width: int, height: Optional[int] = None, extra_style: str = "") -> str:
    height_attr = f' height="{height}"' if height else ""
    height_css = f"height:{height}px;" if height else "height:auto;"
    safe_src = html.escape(src, quote=True)
    safe_alt = html.escape(alt, quote=True)
    return (
        f'<img src="{safe_src}" alt="{safe_alt}" width="{width}"{height_attr} '
        f'style="display:block;border:0;outline:none;text-decoration:none;'
        f'width:{width}px;{height_css}max-width:100%;{extra_style}" />'
    )


def render_task_email_html(
    *,
    subject: str,
    preheader: str,
    greeting: str,
    title: str,
    platform_key: str,
    platform_name: str,
    reward: int,
    site: str,
    unsubscribe_url: str,
    from_name: str = "TaskPay",
    from_email: str = "",
) -> str:
    safe_subject = html.escape(subject)
    safe_preheader = html.escape(preheader)
    safe_greeting = html.escape(greeting)
    safe_title = html.escape(title)
    safe_platform = html.escape(platform_name)
    safe_mark = html.escape(platform_mark(platform_key))
    safe_site = html.escape(site, quote=True)
    safe_unsub = html.escape(unsubscribe_url, quote=True)
    safe_from_name = html.escape(from_name or "TaskPay")
    safe_from_email = html.escape(from_email) if from_email else ""
    reward_label = html.escape(f"{int(reward)} pkt")

    hero_src = asset_url(site, "/pixel-art/pixel-hero.jpg")
    mascot_src = asset_url(site, "/pixel-art/mascot-stand.png")
    coin_src = asset_url(site, "/pixel-art/pixel-coin.png")
    crown_src = asset_url(site, "/pixel-art/pixel-crown.png")

    sender_line = safe_from_name
    if safe_from_email:
        sender_line = f"{safe_from_name} · {safe_from_email}"

    return f"""<!DOCTYPE html>
<html lang="pl" xmlns="http://www.w3.org/1999/xhtml" xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta http-equiv="X-UA-Compatible" content="IE=edge" />
  <meta name="x-apple-disable-message-reformatting" />
  <meta name="color-scheme" content="light dark" />
  <meta name="supported-color-schemes" content="light dark" />
  <title>{safe_subject}</title>
  <!--[if mso]>
  <noscript>
    <xml>
      <o:OfficeDocumentSettings>
        <o:PixelsPerInch>96</o:PixelsPerInch>
      </o:OfficeDocumentSettings>
    </xml>
  </noscript>
  <style type="text/css">
    table, td, a {{ font-family: Arial, Helvetica, sans-serif !important; }}
  </style>
  <![endif]-->
  <style type="text/css">
    :root {{ color-scheme: light dark; supported-color-schemes: light dark; }}
    body, table, td, a {{ -webkit-text-size-adjust:100%; -ms-text-size-adjust:100%; }}
    table, td {{ mso-table-lspace:0pt; mso-table-rspace:0pt; border-collapse:collapse; }}
    img {{ -ms-interpolation-mode:bicubic; border:0; outline:none; text-decoration:none; }}
    a {{ color:{BRAND_INK}; }}
    .pixel {{ image-rendering: pixelated; image-rendering: crisp-edges; }}
    @media only screen and (max-width:620px) {{
      .email-shell {{ width:100% !important; max-width:100% !important; }}
      .email-pad {{ padding-left:16px !important; padding-right:16px !important; }}
      .hero-img {{ width:100% !important; height:auto !important; }}
      .stack {{ display:block !important; width:100% !important; }}
      .stack-center {{ text-align:center !important; }}
      .mascot-img {{ margin:12px auto 0 !important; }}
      .cta-link {{ padding:16px 22px !important; font-size:18px !important; }}
    }}
    @media (prefers-color-scheme: dark) {{
      .dm-bg {{ background:{BRAND_NIGHT} !important; }}
      .dm-card {{ background:#16213E !important; }}
      .dm-ink {{ color:#F4F4F4 !important; }}
      .dm-muted {{ color:#D0D4E4 !important; }}
      .dm-soft {{ background:#1F2A44 !important; }}
      .dm-footer {{ background:#12182B !important; }}
      .dm-link {{ color:#FFD0D5 !important; }}
    }}
  </style>
</head>
<body class="dm-bg" style="margin:0;padding:0;background:{BRAND_CREAM};font-family:{FONT_STACK};color:{BRAND_INK};">
  <div style="display:none;font-size:1px;line-height:1px;max-height:0;max-width:0;opacity:0;overflow:hidden;mso-hide:all;">
    {safe_preheader}
    &nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;
  </div>
  <table role="presentation" class="dm-bg" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{BRAND_CREAM}" style="background:{BRAND_CREAM};">
    <tr>
      <td align="center" style="padding:24px 12px;">
        <table role="presentation" class="email-shell" width="600" cellspacing="0" cellpadding="0" border="0" style="width:600px;max-width:600px;">
          <tr>
            <td bgcolor="{BRAND_INK}" style="background:{BRAND_INK};border-radius:22px;padding:0 6px 6px 0;">
              <table role="presentation" class="dm-card" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{BRAND_WHITE}" style="width:100%;background:{BRAND_WHITE};border:2px solid {BRAND_INK};border-radius:20px;overflow:hidden;">
                <tr>
                  <td bgcolor="{BRAND_PINK}" style="background:{BRAND_PINK};border-bottom:2px solid {BRAND_INK};padding:16px 22px;">
                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                      <tr>
                        <td valign="middle" width="44" style="width:44px;">
                          <table role="presentation" cellspacing="0" cellpadding="0" border="0" bgcolor="{BRAND_WHITE}" style="background:{BRAND_WHITE};border:2px solid {BRAND_INK};border-radius:12px;">
                            <tr>
                              <td style="padding:4px;">
                                {_img(coin_src, "Moneta TaskPay", width=28, height=28, extra_style="image-rendering:pixelated;")}
                              </td>
                            </tr>
                          </table>
                        </td>
                        <td valign="middle" style="padding-left:12px;">
                          <div class="dm-ink" style="font-family:{HEADING_STACK};font-size:26px;line-height:1.1;font-weight:700;color:{BRAND_INK};letter-spacing:0.2px;">TaskPay</div>
                          <div class="dm-ink" style="font-family:{FONT_STACK};font-size:13px;line-height:1.3;color:{BRAND_INK};margin-top:3px;">Zadania za punkty · 1 punkt = 1 zł</div>
                        </td>
                        <td valign="middle" align="right" width="52" style="width:52px;">
                          {_img(crown_src, "Korona TaskPay", width=40, height=30, extra_style="image-rendering:pixelated;margin-left:auto;")}
                        </td>
                      </tr>
                    </table>
                  </td>
                </tr>
                <tr>
                  <td bgcolor="{BRAND_NIGHT}" style="background:{BRAND_NIGHT};border-bottom:2px solid {BRAND_INK};padding:0;line-height:0;font-size:0;">
                    <a href="{safe_site}" style="text-decoration:none;">
                      <img class="hero-img pixel" src="{html.escape(hero_src, quote=True)}" alt="Pixel-art: osoba wykonuje zadania na laptopie i telefonie" width="600" height="338" style="display:block;border:0;outline:none;text-decoration:none;width:100%;max-width:600px;height:auto;" />
                    </a>
                  </td>
                </tr>
                <tr>
                  <td class="email-pad dm-card" bgcolor="{BRAND_WHITE}" style="background:{BRAND_WHITE};padding:28px 28px 8px;">
                    <p class="dm-muted" style="margin:0 0 8px;font-family:{FONT_STACK};font-size:15px;line-height:1.4;color:{BRAND_MUTED};">{safe_greeting}</p>
                    <h1 class="dm-ink" style="margin:0 0 12px;font-family:{HEADING_STACK};font-size:28px;line-height:1.2;font-weight:700;color:{BRAND_INK};">Nowe zadanie czeka na Ciebie!</h1>
                    <p class="dm-ink" style="margin:0 0 20px;font-family:{FONT_STACK};font-size:16px;line-height:1.55;color:{BRAND_INK};">Na TaskPay pojawiło się świeże zadanie. Wejdź, wykonaj je i zgarnij punkty na wypłatę BLIK.</p>
                    <table role="presentation" class="dm-soft" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{BRAND_PINK_CARD}" style="width:100%;background:{BRAND_PINK_CARD};border:2px solid {BRAND_INK};border-radius:16px;">
                      <tr>
                        <td style="padding:18px 18px 16px;">
                          <table role="presentation" cellspacing="0" cellpadding="0" border="0">
                            <tr>
                              <td bgcolor="{BRAND_LILAC}" style="background:{BRAND_LILAC};border:2px solid {BRAND_INK};border-radius:999px;padding:5px 12px;font-family:{FONT_STACK};font-size:13px;font-weight:700;color:{BRAND_INK};">
                                {safe_mark}&nbsp;{safe_platform}
                              </td>
                            </tr>
                          </table>
                          <div class="dm-ink" style="margin:12px 0 14px;font-family:{HEADING_STACK};font-size:22px;line-height:1.3;font-weight:700;color:{BRAND_INK};">{safe_title}</div>
                          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                            <tr>
                              <td valign="middle" width="36" style="width:36px;">
                                {_img(coin_src, "Nagroda w punktach", width=28, height=28, extra_style="image-rendering:pixelated;")}
                              </td>
                              <td valign="middle" style="padding-left:8px;">
                                <div class="dm-ink" style="font-family:{HEADING_STACK};font-size:22px;line-height:1.1;font-weight:700;color:{BRAND_INK};">{reward_label}</div>
                                <div class="dm-muted" style="font-family:{FONT_STACK};font-size:13px;line-height:1.3;color:{BRAND_MUTED};">1 punkt = 1 zł</div>
                              </td>
                            </tr>
                          </table>
                        </td>
                      </tr>
                    </table>
                  </td>
                </tr>
                <tr>
                  <td class="email-pad dm-card" align="center" bgcolor="{BRAND_WHITE}" style="background:{BRAND_WHITE};padding:22px 28px 8px;">
                    <table role="presentation" cellspacing="0" cellpadding="0" border="0" align="center">
                      <tr>
                        <td bgcolor="{BRAND_INK}" style="background:{BRAND_INK};border-radius:16px;padding:0 4px 4px 0;">
                          <table role="presentation" cellspacing="0" cellpadding="0" border="0">
                            <tr>
                              <td align="center" bgcolor="{BRAND_PINK}" style="background:{BRAND_PINK};border:2px solid {BRAND_INK};border-radius:16px;">
                                <!--[if mso]>
                                <v:roundrect xmlns:v="urn:schemas-microsoft-com:vml" xmlns:w="urn:schemas-microsoft-com:office:word" href="{safe_site}" style="height:52px;v-text-anchor:middle;width:260px;" arcsize="30%" strokecolor="{BRAND_INK}" strokeweight="2px" fillcolor="{BRAND_PINK}">
                                  <w:anchorlock/>
                                  <center style="color:{BRAND_INK};font-family:Arial,sans-serif;font-size:18px;font-weight:bold;">Wykonaj zadanie</center>
                                </v:roundrect>
                                <![endif]-->
                                <!--[if !mso]><!-->
                                <a class="cta-link" href="{safe_site}" style="display:inline-block;padding:15px 34px;font-family:{HEADING_STACK};font-size:18px;line-height:1.2;font-weight:700;color:{BRAND_INK};text-decoration:none;border-radius:14px;">Wykonaj zadanie</a>
                                <!--<![endif]-->
                              </td>
                            </tr>
                          </table>
                        </td>
                      </tr>
                    </table>
                    <p class="dm-muted" style="margin:16px 0 0;font-family:{FONT_STACK};font-size:14px;line-height:1.5;color:{BRAND_MUTED};">Zadanie czeka — im szybciej wejdziesz, tym większa szansa, że zdążysz je wykonać.</p>
                  </td>
                </tr>
                <tr>
                  <td class="email-pad dm-card" bgcolor="{BRAND_WHITE}" style="background:{BRAND_WHITE};padding:8px 28px 22px;">
                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                      <tr>
                        <td class="stack" valign="middle" style="padding-right:12px;">
                          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" bgcolor="{BRAND_MINT}" style="background:{BRAND_MINT};border:2px solid {BRAND_INK};border-radius:16px;">
                            <tr>
                              <td style="padding:14px 16px;font-family:{FONT_STACK};font-size:14px;line-height:1.5;color:{BRAND_INK};">
                                Punkty z zadania wpadają na Twoje konto TaskPay. Potem wymieniasz je na wypłatę BLIK.
                              </td>
                            </tr>
                          </table>
                        </td>
                        <td class="stack stack-center" valign="bottom" width="120" align="center" style="width:120px;">
                          <table role="presentation" cellspacing="0" cellpadding="0" border="0" align="center" bgcolor="{BRAND_NIGHT}" style="background:{BRAND_NIGHT};border:2px solid {BRAND_INK};border-radius:16px;">
                            <tr>
                              <td style="padding:6px 8px 0;">
                                <img class="mascot-img pixel" src="{html.escape(mascot_src, quote=True)}" alt="Maskotka TaskPay" width="96" height="109" style="display:block;border:0;outline:none;text-decoration:none;width:96px;height:auto;image-rendering:pixelated;" />
                              </td>
                            </tr>
                          </table>
                        </td>
                      </tr>
                    </table>
                  </td>
                </tr>
                <tr>
                  <td class="email-pad dm-footer" bgcolor="{BRAND_PINK_SOFT}" style="background:{BRAND_PINK_SOFT};border-top:2px solid {BRAND_INK};padding:18px 28px 22px;">
                    <p class="dm-ink" style="margin:0 0 10px;font-family:{FONT_STACK};font-size:12px;line-height:1.55;color:{BRAND_INK};">
                      Dostajesz tę wiadomość, bo włączyłeś powiadomienia e-mail o nowych zadaniach na TaskPay.
                    </p>
                    <p class="dm-ink" style="margin:0 0 10px;font-family:{FONT_STACK};font-size:13px;line-height:1.55;color:{BRAND_INK};">
                      <a class="dm-link" href="{safe_unsub}" style="color:{BRAND_INK};font-weight:700;text-decoration:underline;">Wypisz się jednym kliknięciem</a>
                    </p>
                    <p class="dm-muted" style="margin:0 0 10px;font-family:{FONT_STACK};font-size:12px;line-height:1.55;color:{BRAND_MUTED};">
                      Zgodnie z RODO możesz w każdej chwili wycofać zgodę na te e-maile. Link wypisu działa bez logowania.
                    </p>
                    <p class="dm-muted" style="margin:0;font-family:{FONT_STACK};font-size:12px;line-height:1.55;color:{BRAND_MUTED};">
                      {sender_line}<br />
                      <a class="dm-link" href="{safe_site}" style="color:{BRAND_INK};font-weight:700;text-decoration:none;">{safe_site}</a>
                    </p>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def render_task_email_text(
    *,
    greeting: str,
    title: str,
    platform_name: str,
    reward: int,
    site: str,
    unsubscribe_url: str,
    from_name: str = "TaskPay",
    from_email: str = "",
) -> str:
    sender = from_name or "TaskPay"
    if from_email:
        sender = f"{sender} <{from_email}>"
    return (
        f"{greeting}\n\n"
        f"Nowe zadanie czeka na Ciebie!\n\n"
        f"Na TaskPay pojawiło się nowe zadanie. Wejdź, wykonaj je i zgarnij punkty.\n\n"
        f"Tytuł: {title}\n"
        f"Platforma: {platform_name}\n"
        f"Nagroda: {reward} pkt (1 punkt = 1 zł)\n\n"
        f"Wykonaj zadanie: {site}\n\n"
        f"Zadanie czeka — im szybciej wejdziesz, tym większa szansa, że zdążysz je wykonać.\n\n"
        f"Dostajesz tę wiadomość, bo włączyłeś powiadomienia e-mail o nowych zadaniach na TaskPay.\n"
        f"Wypisz się jednym kliknięciem: {unsubscribe_url}\n"
        f"Zgodnie z RODO możesz w każdej chwili wycofać zgodę. Link wypisu działa bez logowania.\n\n"
        f"{sender}\n"
        f"{site}\n"
    )
