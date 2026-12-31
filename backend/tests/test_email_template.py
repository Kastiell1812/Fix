"""Template rendering checks for the Polish new-task email."""
import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("SITE_URL", "https://task-pay.eu")
os.environ.setdefault("MAIL_FROM_NAME", "TaskPay")
os.environ.setdefault("MAIL_FROM_EMAIL", "noreply@task-pay.eu")
os.environ.setdefault("UNSUBSCRIBE_SECRET", "template-test-secret")

from mailer import build_task_email  # noqa: E402


def _sample_email(**task_overrides):
    task = {
        "title": "Polub film TaskPay",
        "platform": "youtube",
        "reward_points": 7,
        **task_overrides,
    }
    user = {"user_id": "user_template_1", "nickname": "Ola", "name": "Ola Nowak"}
    return build_task_email(task, user)


def test_task_email_html_is_branded_and_complete():
    message = _sample_email()
    html = message["html"]

    assert message["subject"] == "Nowe zadanie na TaskPay: Polub film TaskPay"
    assert "Nowe zadanie: Polub film TaskPay · 7 pkt" in html
    assert "Cześć Ola!" in html
    assert "Nowe zadanie czeka na Ciebie!" in html
    assert "Polub film TaskPay" in html
    assert "YouTube" in html
    assert "7 pkt" in html
    assert "1 punkt = 1 zł" in html
    assert "Wykonaj zadanie" in html
    assert 'href="https://task-pay.eu"' in html
    assert "https://task-pay.eu/pixel-art/pixel-hero.jpg" in html
    assert "https://task-pay.eu/pixel-art/mascot-stand.png" in html
    assert "https://task-pay.eu/pixel-art/pixel-coin.png" in html
    assert "https://task-pay.eu/pixel-art/pixel-crown.png" in html
    assert "data:image" not in html
    assert "favicon.svg" not in html
    assert 'role="presentation"' in html
    assert "max-width:600px" in html
    assert "/unsubscribe?token=" in html
    assert "Wypisz się jednym kliknięciem" in html
    assert "RODO" in html
    assert "włączyłeś powiadomienia e-mail" in html
    assert "noreply@task-pay.eu" in html
    assert 'alt="Pixel-art: osoba wykonuje zadania na laptopie i telefonie"' in html
    assert 'alt="Maskotka TaskPay"' in html
    assert "v:roundrect" in html


def test_task_email_plain_text_alternative():
    message = _sample_email()
    text = message["text"]

    assert "Cześć Ola!" in text
    assert "Nowe zadanie czeka na Ciebie!" in text
    assert "Polub film TaskPay" in text
    assert "YouTube" in text
    assert "7 pkt" in text
    assert "1 punkt = 1 zł" in text
    assert "Wykonaj zadanie: https://task-pay.eu" in text
    assert "/unsubscribe?token=" in text
    assert "RODO" in text
    assert "noreply@task-pay.eu" in text


def test_task_email_escapes_html_in_title_and_nickname():
    message = build_task_email(
        {"title": '<script>alert(1)</script>', "platform": "tiktok", "reward_points": 3},
        {"user_id": "user_template_2", "nickname": "<b>Hacker</b>"},
    )
    html = message["html"]
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<b>Hacker</b>" not in html
    assert "Cześć &lt;b&gt;Hacker&lt;/b&gt;!" in html
    assert "TikTok" in html
    assert "<script>alert(1)</script>" in message["text"]


def test_task_email_keeps_unsubscribe_headers():
    message = _sample_email()
    assert "List-Unsubscribe" in message["headers"]
    assert "List-Unsubscribe-Post" in message["headers"]
    assert message["unsubscribe_url"].startswith("https://task-pay.eu/unsubscribe?token=")
