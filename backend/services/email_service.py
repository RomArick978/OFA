import html
import os
import smtplib
from datetime import date
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from db.database import get_connection


def get_smtp_config() -> dict[str, Any]:
    return {
        "host": os.getenv("SMTP_HOST", ""),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": os.getenv("SMTP_USER", ""),
        "password": os.getenv("SMTP_PASSWORD", ""),
        "from_email": os.getenv("SMTP_FROM", os.getenv("SMTP_USER", "")),
        "use_tls": os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes"),
    }


def is_smtp_configured() -> bool:
    cfg = get_smtp_config()
    return bool(cfg["host"] and cfg["user"] and cfg["password"] and cfg["from_email"])


def _score_color(score: int) -> str:
    if score >= 9:
        return "#dc2626"
    if score >= 7:
        return "#d97706"
    if score >= 5:
        return "#2563eb"
    return "#64748b"


def build_html_email(pack: dict, intro: str | None = None) -> str:
    channel = html.escape(pack["channel"])
    count = pack["count"]
    today = date.today().strftime("%d/%m/%Y")
    intro_html = (
        f'<p style="color:#475569;font-size:14px;margin:0 0 20px;">{html.escape(intro)}</p>'
        if intro
        else ""
    )

    signals_html = []
    for s in pack.get("signals", []):
        score = int(s.get("Score /10", 0))
        titre = html.escape(str(s.get("Titre", "")))
        categorie = html.escape(str(s.get("Catégorie", "")))
        impact = html.escape(str(s.get("Impact OFA", "")))
        resume = html.escape(str(s.get("Résumé", "")))
        why = html.escape(str(s.get("Pourquoi c'est important", "")))
        opportunite = html.escape(str(s.get("Opportunité OFA", "")))
        persona = html.escape(str(s.get("Persona", "")))
        pub_date = html.escape(str(s.get("Date publication", "")))
        url = s.get("URL", "")
        url_html = (
            f'<a href="{html.escape(url)}" style="color:#2563eb;">Lire la source</a>'
            if url
            else ""
        )
        color = _score_color(score)

        signals_html.append(f"""
        <div style="border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin-bottom:16px;background:#f8fafc;">
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
            <span style="background:{color};color:white;font-weight:bold;font-size:12px;padding:2px 8px;border-radius:4px;">{score}/10</span>
            <span style="color:#64748b;font-size:12px;">{categorie} · {impact}</span>
          </div>
          <h3 style="margin:0 0 8px;color:#0f172a;font-size:16px;">{titre}</h3>
          <p style="margin:0 0 8px;color:#64748b;font-size:12px;">{pub_date}</p>
          <p style="margin:0 0 8px;color:#334155;font-size:14px;line-height:1.5;">{resume}</p>
          <p style="margin:0 0 4px;color:#475569;font-size:13px;"><strong>Pourquoi c'est important :</strong> {why}</p>
          <p style="margin:0 0 4px;color:#475569;font-size:13px;"><strong>Opportunité OFA :</strong> {opportunite}</p>
          <p style="margin:0 0 8px;color:#475569;font-size:13px;"><strong>Personas :</strong> {persona}</p>
          {url_html}
        </div>
        """)

    body = f"""<!DOCTYPE html>
<html><body style="font-family:'Segoe UI',Arial,sans-serif;background:#f1f5f9;padding:24px;margin:0;">
  <div style="max-width:640px;margin:0 auto;background:white;border-radius:12px;overflow:hidden;box-shadow:0 4px 6px rgba(0,0,0,0.05);">
    <div style="background:linear-gradient(135deg,#0f2744,#2563a8);padding:24px;color:white;">
      <h1 style="margin:0;font-size:20px;">Veille OFA — {channel}</h1>
      <p style="margin:8px 0 0;opacity:0.85;font-size:14px;">{count} signal(s) · {today}</p>
    </div>
    <div style="padding:24px;">
      {intro_html}
      {''.join(signals_html) if signals_html else '<p style="color:#64748b;">Aucun signal pour ce canal.</p>'}
    </div>
    <div style="padding:16px 24px;background:#f8fafc;border-top:1px solid #e2e8f0;color:#94a3b8;font-size:11px;">
      Once For All · Veille stratégique automatisée
    </div>
  </div>
</body></html>"""
    return body


def build_plain_email(pack: dict, intro: str | None = None) -> str:
    lines = [pack.get("markdown", "")]
    if intro:
        lines.insert(0, intro + "\n\n---\n")
    return "\n".join(lines)


def send_email(
    to: list[str],
    subject: str,
    html_body: str,
    plain_body: str,
    cc: list[str] | None = None,
) -> None:
    cfg = get_smtp_config()
    if not is_smtp_configured():
        raise ValueError(
            "SMTP non configuré. Définissez SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM dans backend/.env"
        )

    if not to:
        raise ValueError("Aucun destinataire")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = cfg["from_email"]
    msg["To"] = ", ".join(to)
    if cc:
        msg["Cc"] = ", ".join(cc)

    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    recipients = to + (cc or [])

    with smtplib.SMTP(cfg["host"], cfg["port"], timeout=30) as server:
        if cfg["use_tls"]:
            server.starttls()
        server.login(cfg["user"], cfg["password"])
        server.sendmail(cfg["from_email"], recipients, msg.as_string())


def log_email_send(
    channel: str,
    recipients: list[str],
    subject: str,
    signal_count: int,
    status: str = "sent",
    error: str | None = None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO diffusion_email_log
            (channel, recipients, subject, signal_count, status, error)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                channel,
                ", ".join(recipients),
                subject,
                signal_count,
                status,
                error,
            ),
        )
        conn.commit()
