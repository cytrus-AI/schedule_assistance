from __future__ import annotations

import json
import smtplib
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.request import Request, urlopen

from event_monitor.models import DeliveryResult


class NotifyAdapter(ABC):
    @abstractmethod
    def send(self, channel: str, message: str, dedupe_key: str) -> DeliveryResult:
        raise NotImplementedError


class ConsoleNotifyAdapter(NotifyAdapter):
    def send(self, channel: str, message: str, dedupe_key: str) -> DeliveryResult:
        message_id = f"console-{uuid.uuid4().hex[:10]}"
        print(f"[notify:{channel}] dedupe={dedupe_key}\n{message}\n")
        return DeliveryResult(status="sent", message_id=message_id, sent_at=datetime.now(timezone.utc))


class SlackWebhookNotifyAdapter(NotifyAdapter):
    def __init__(self, webhook_url: str, timeout_seconds: int = 10) -> None:
        self.webhook_url = webhook_url
        self.timeout_seconds = timeout_seconds

    def send(self, channel: str, message: str, dedupe_key: str) -> DeliveryResult:
        payload = json.dumps({"text": message}).encode("utf-8")
        req = Request(
            self.webhook_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(req, timeout=self.timeout_seconds):
            pass
        message_id = f"slack-{uuid.uuid4().hex[:10]}"
        return DeliveryResult(status="sent", message_id=message_id, sent_at=datetime.now(timezone.utc))


class EmailNotifyAdapter(NotifyAdapter):
    def __init__(
        self,
        smtp_host: str,
        smtp_port: int,
        smtp_username: str,
        smtp_password: str,
        mail_from: str,
        mail_to: str,
        use_tls: bool = True,
        use_ssl: bool = False,
    ) -> None:
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_username = smtp_username
        self.smtp_password = smtp_password
        self.mail_from = mail_from
        self.mail_to = mail_to
        self.use_tls = use_tls
        self.use_ssl = use_ssl

    def send(self, channel: str, message: str, dedupe_key: str) -> DeliveryResult:
        msg = EmailMessage()
        msg["Subject"] = f"[Event Monitor] Update ({dedupe_key})"
        msg["From"] = self.mail_from
        msg["To"] = self.mail_to
        msg.set_content(message)

        if self.use_ssl:
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port, timeout=20) as smtp:
                if self.smtp_username:
                    smtp.login(self.smtp_username, self.smtp_password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=20) as smtp:
                if self.use_tls:
                    smtp.starttls()
                if self.smtp_username:
                    smtp.login(self.smtp_username, self.smtp_password)
                smtp.send_message(msg)

        message_id = f"email-{uuid.uuid4().hex[:10]}"
        return DeliveryResult(status="sent", message_id=message_id, sent_at=datetime.now(timezone.utc))
