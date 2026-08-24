from __future__ import annotations

import json
import os
import smtplib
import urllib.request
from email.message import EmailMessage


def send_notifications(subject: str, body: str) -> list[str]:
    channels: list[str] = []

    webhook_url = os.getenv("AGENT_TASK_MONITOR_ALERT_WEBHOOK_URL")
    if webhook_url:
        request = urllib.request.Request(
            webhook_url,
            data=json.dumps({"text": f"{subject}\n{body}"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=10):
            pass
        channels.append("webhook")

    smtp_host = os.getenv("AGENT_TASK_MONITOR_SMTP_HOST")
    smtp_to = os.getenv("AGENT_TASK_MONITOR_SMTP_TO")
    smtp_from = os.getenv("AGENT_TASK_MONITOR_SMTP_FROM")
    if smtp_host and smtp_to and smtp_from:
        port = int(os.getenv("AGENT_TASK_MONITOR_SMTP_PORT", "587"))
        username = os.getenv("AGENT_TASK_MONITOR_SMTP_USERNAME")
        password = os.getenv("AGENT_TASK_MONITOR_SMTP_PASSWORD")
        use_tls = os.getenv("AGENT_TASK_MONITOR_SMTP_TLS", "true").lower() != "false"

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = smtp_from
        message["To"] = smtp_to
        message.set_content(body)

        with smtplib.SMTP(smtp_host, port, timeout=10) as smtp:
            if use_tls:
                smtp.starttls()
            if username and password:
                smtp.login(username, password)
            smtp.send_message(message)
        channels.append("email")

    return channels
