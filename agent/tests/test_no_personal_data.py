"""CI guard: this public repo must hold generic code only. Fails on real-looking emails or phone numbers."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<![\w.])\+\d{1,3}[\s-]?\(?\d{1,4}\)?[\s-]?\d{3}[\s-]?\d{3,4}(?!\d)")
OK_DOMAINS = {"example.com", "example.org", "example.net", "users.noreply.github.com", "anthropic.com",
              "mail.anthropic.com", "noreply.github.com", "acme.com"}
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2", ".pdf", ".lock", ".svg"}
SKIP_NAMES = {"package-lock.json", "test_no_personal_data.py"}


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / p for p in out.splitlines()]


def test_no_emails_or_phone_numbers():
    bad = []
    for f in tracked():
        if f.suffix.lower() in SKIP_SUFFIX or f.name in SKIP_NAMES or not f.is_file():
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for m in EMAIL.finditer(text):
            dom = m.group(0).split("@")[1].lower()
            if dom not in OK_DOMAINS and not dom.endswith(".example") and not m.group(0).lower().startswith(("noreply", "no-reply")):
                bad.append(f"{f.relative_to(ROOT)}: email {m.group(0)}")
        for m in PHONE.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))
            if digits.count("0") >= len(digits) - 3:        # +353 00 000 0000 style placeholder
                continue
            bad.append(f"{f.relative_to(ROOT)}: phone-like {m.group(0)}")
    assert not bad, "personal data in the public repo:\n" + "\n".join(bad[:20])
