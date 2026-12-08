"""Daily report: email (Amazon SES) plus a copy in the bucket."""
from __future__ import annotations

import html

T = {
    "tr": {
        "subject": "Offerbound: {s} başvuru gönderildi, {p} seni bekliyor",
        "submitted": "Gönderilenler", "unconfirmed": "Gönderildi ama onay sayfası görülmedi (mailine bak)",
        "ready": "Dolduruldu, gönderilmedi", "pending": "Seni bekleyenler",
        "skipped": "Atlananlar", "errors": "Okunamayan şirket listeleri",
        "none": "Yok.", "checked": "{n} yeni ilan incelendi, {a} uygun bulundu.",
        "cv": "CV", "why": "neden",
    },
    "en": {
        "subject": "Offerbound: {s} applications sent, {p} need you",
        "submitted": "Submitted", "unconfirmed": "Submitted, no confirmation page seen (check your email)",
        "ready": "Filled, not submitted", "pending": "Waiting for you",
        "skipped": "Skipped", "errors": "Boards that could not be read",
        "none": "None.", "checked": "{n} new postings checked, {a} were a fit.",
        "cv": "CV", "why": "why",
    },
}


def build(run: dict, lang: str = "tr") -> tuple[str, str, str]:
    t = T.get(lang, T["en"])
    by = lambda st: [r for r in run["results"] if r["status"] == st]
    subject = t["subject"].format(s=len(by("submitted")) + len(by("unconfirmed")), p=len(by("pending")))
    lines, parts = [t["checked"].format(n=run["checked"], a=run["fit"]), ""], [f"<p>{html.escape(t['checked'].format(n=run['checked'], a=run['fit']))}</p>"]

    def section(title, rows, fmt):
        lines.append(f"## {title}")
        parts.append(f"<h3>{html.escape(title)}</h3>")
        if not rows:
            lines.append(t["none"]); parts.append(f"<p>{t['none']}</p>"); lines.append(""); return
        parts.append("<ul>")
        for r in rows:
            txt = fmt(r)
            lines.append("- " + txt)
            parts.append(f'<li>{html.escape(txt)} · <a href="{html.escape(r["url"])}">link</a></li>')
        parts.append("</ul>"); lines.append("")

    section(t["pending"], by("pending"), lambda r: f"{r['company']} – {r['title']}: {r['reason']} ({t['cv']}: {r.get('cv', '')})")
    section(t["submitted"], by("submitted"), lambda r: f"{r['company']} – {r['title']} ({t['cv']}: {r.get('cv', '')})")
    if by("unconfirmed"):
        section(t["unconfirmed"], by("unconfirmed"), lambda r: f"{r['company']} – {r['title']}")
    if by("ready"):
        section(t["ready"], by("ready"), lambda r: f"{r['company']} – {r['title']} ({t['cv']}: {r.get('cv', '')})")
    skipped = [r for r in run["results"] if r["status"] in ("skipped", "error")]
    section(t["skipped"], skipped[:40], lambda r: f"{r['company']} – {r['title']}: {r['reason']}")
    if run.get("errors"):
        lines.append(f"## {t['errors']}")
        lines += ["- " + e for e in run["errors"]]
        parts.append(f"<h3>{t['errors']}</h3><ul>" + "".join(f"<li>{html.escape(e)}</li>" for e in run["errors"]) + "</ul>")
    return subject, "\n".join(lines), "\n".join(parts)


def send_email(to: str, subject: str, text: str, html_body: str, region: str = "eu-west-1"):
    import boto3
    boto3.client("ses", region_name=region).send_email(
        Source=to, Destination={"ToAddresses": [to]},
        Message={"Subject": {"Data": subject, "Charset": "UTF-8"},
                 "Body": {"Text": {"Data": text, "Charset": "UTF-8"}, "Html": {"Data": html_body, "Charset": "UTF-8"}}})
