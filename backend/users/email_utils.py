"""
Non-blocking email dispatch.

With USE_CELERY=True emails are queued for a Celery worker. Otherwise (the default, and
what free hosting needs) they are sent from a background thread. Either way the HTTP
request never waits for, or fails because of, the mail server.
"""
import logging
import threading

from django.conf import settings

from . import tasks

logger = logging.getLogger(__name__)


def _run(task, kwargs):
    try:
        task(**kwargs)
    except Exception as exc:
        logger.error('[email] %s failed: %s', task.name, exc)


def _dispatch(task, **kwargs):
    if settings.USE_CELERY:
        try:
            # retry=False: fail fast instead of blocking the request when Redis is down
            task.apply_async(kwargs=kwargs, retry=False)
            return
        except Exception as exc:
            logger.warning('[email] Celery queue unavailable, using a thread: %s', exc)
    threading.Thread(target=_run, args=(task, kwargs), daemon=True).start()


def dispatch_otp_email(user_email: str, otp_code: str):
    _dispatch(tasks.send_otp_email_task, user_email=user_email, otp_code=otp_code)


def dispatch_welcome_email(user_email: str, first_name: str):
    _dispatch(tasks.send_welcome_email_task, user_email=user_email, first_name=first_name)


def dispatch_login_notification(user_email: str, ip: str, ua: str, ts: str, device: str = ''):
    _dispatch(
        tasks.send_login_notification_task,
        user_email=user_email, ip_address=ip, user_agent=ua, timestamp=ts, device=device,
    )


def dispatch_password_reset_email(user_email: str, name: str, reset_url: str):
    _dispatch(tasks.send_password_reset_email_task, user_email=user_email, username=name, reset_url=reset_url)


def dispatch_order_confirmation_email(**kwargs):
    _dispatch(tasks.send_order_confirmation_email_task, **kwargs)


def dispatch_seller_new_order_email(**kwargs):
    _dispatch(tasks.send_seller_new_order_email_task, **kwargs)


def dispatch_order_status_email(**kwargs):
    _dispatch(tasks.send_order_status_email_task, **kwargs)


def dispatch_seller_approval_email(user_email: str, seller_name: str, approved: bool):
    _dispatch(
        tasks.send_seller_approval_email_task,
        user_email=user_email, seller_name=seller_name, approved=approved,
    )


def dispatch_contact_email(recipient: str, name: str, email: str, message: str):
    _dispatch(tasks.send_contact_email_task, recipient=recipient, name=name, email=email, message=message)
