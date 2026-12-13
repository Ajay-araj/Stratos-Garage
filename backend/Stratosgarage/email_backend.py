"""Send email through Brevo's HTTPS API (https://developers.brevo.com/reference/sendtransacemail)."""
import logging
from email.utils import parseaddr

import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)

BREVO_URL = 'https://api.brevo.com/v3/smtp/email'


class BrevoEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages or []:
            if not message.recipients():
                continue
            try:
                self._send(message)
                sent += 1
            except Exception as exc:
                logger.error('Brevo email failed: %s', exc)
                if not self.fail_silently:
                    raise
        return sent

    def _send(self, message):
        name, address = parseaddr(message.from_email)
        payload = {
            'sender': {'email': address, **({'name': name} if name else {})},
            'to': [{'email': parseaddr(r)[1]} for r in message.to],
            'subject': message.subject,
            'textContent': message.body,
        }
        if message.reply_to:
            payload['replyTo'] = {'email': parseaddr(message.reply_to[0])[1]}
        for content, mimetype in getattr(message, 'alternatives', []):
            if mimetype == 'text/html':
                payload['htmlContent'] = content

        response = requests.post(
            BREVO_URL,
            json=payload,
            headers={'api-key': settings.BREVO_API_KEY, 'accept': 'application/json'},
            timeout=settings.EMAIL_TIMEOUT,
        )
        if response.status_code >= 400:
            raise RuntimeError(f'Brevo returned {response.status_code}: {response.text[:300]}')
