"""Envio de e-mail pela API HTTP do Brevo (o Render gratuito não permite SMTP)."""

import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class BrevoBackend(BaseEmailBackend):
    def send_messages(self, mensagens):
        enviados = 0
        for m in mensagens:
            try:
                resposta = requests.post(
                    "https://api.brevo.com/v3/smtp/email",
                    headers={"api-key": settings.BREVO_API_KEY},
                    json={
                        "sender": {"email": m.from_email, "name": "Drawing & Combat"},
                        "to": [{"email": destino} for destino in m.to],
                        "subject": m.subject,
                        "textContent": m.body,
                    },
                    timeout=10,
                )
                resposta.raise_for_status()
                enviados += 1
            except requests.RequestException:
                if not self.fail_silently:
                    raise
        return enviados
