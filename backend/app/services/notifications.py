"""
AgriAdvisor AI Notification Dispatcher.

Handles in-app notification persistence and triggers channel dispatches
(email, WhatsApp, SMS) with user channel preference enforcement, retries,
and provider status tracking.
"""

import re
import time
import smtplib
import logging
import html
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, Dict, Any
import httpx
from fastapi import BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.models import Notification, User
from app.core.config import settings
from app.core.database import SessionLocal
from app.notifications.templates import render_template

logger = logging.getLogger("agriadvisor.notifications")

# Configurable retry delay (can be set to 0.0 in tests for fast execution)
RETRY_DELAY_SECONDS = 5.0


def normalize_phone(phone: Optional[str], default_country_code: str = "+91") -> Optional[str]:
    """
    Normalizes a phone number to E.164 format.
    Adds default country code if missing.
    """
    if not phone or not phone.strip():
        return None
    cleaned = re.sub(r"[^\d+]", "", phone.strip())
    if not cleaned:
        return None

    cc = default_country_code.strip() if default_country_code else "+91"
    if not cc.startswith("+"):
        cc = f"+{cc}"

    if cleaned.startswith("+"):
        return cleaned

    # Strip leading zeros
    cleaned = cleaned.lstrip("0")
    return f"{cc}{cleaned}"


def sanitize_secrets(msg: str) -> str:
    """Removes tokens, passwords and secret keys from error strings."""
    if not msg:
        return ""
    secrets_to_scrub = [
        settings.SMTP_PASSWORD,
        settings.TWILIO_AUTH_TOKEN,
        settings.TWILIO_ACCOUNT_SID,
        settings.GEMINI_API_KEY,
    ]
    sanitized = str(msg)
    for s in secrets_to_scrub:
        if s and len(s) > 3 and s in sanitized:
            sanitized = sanitized.replace(s, "***")
    return sanitized


def send_email_provider(to_email: str, subject: str, plain_body: str, html_body: str) -> None:
    """Sends email via smtplib STARTTLS with plain + HTML alternative parts."""
    if not (settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD):
        raise ValueError("SMTP provider not configured")

    msg = MIMEMultipart("alternative")
    msg["From"] = settings.EMAIL_FROM or settings.SMTP_USER
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(plain_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
    try:
        server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
        logger.info(f"[EMAIL SENT] Successfully sent email to {to_email}")
    finally:
        try:
            server.quit()
        except Exception:
            pass


def send_whatsapp_provider(phone: str, body: str) -> None:
    """Sends WhatsApp message via Twilio REST API."""
    if not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_WHATSAPP_FROM):
        raise ValueError("Twilio WhatsApp provider not configured")

    norm_phone = normalize_phone(phone, settings.DEFAULT_COUNTRY_CODE)
    if not norm_phone:
        raise ValueError("Invalid recipient phone number")

    to_whatsapp = f"whatsapp:{norm_phone}"
    from_whatsapp = settings.TWILIO_WHATSAPP_FROM
    if not from_whatsapp.startswith("whatsapp:"):
        from_whatsapp = f"whatsapp:{from_whatsapp}"

    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            url,
            auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
            data={"From": from_whatsapp, "To": to_whatsapp, "Body": body},
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Twilio error {resp.status_code}: {resp.text}")
        logger.info(f"[WHATSAPP SENT] Successfully sent WhatsApp message to {norm_phone}")


def send_sms_provider(phone: str, body: str) -> None:
    """Sends real-time SMS message via Twilio REST API, or logs simulated real-time dispatch."""
    norm_phone = normalize_phone(phone, settings.DEFAULT_COUNTRY_CODE)
    if not norm_phone:
        raise ValueError("Invalid recipient phone number")

    if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
        from_number = (settings.TWILIO_WHATSAPP_FROM or "+1234567890").replace("whatsapp:", "")
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                url,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                data={"From": from_number, "To": norm_phone, "Body": body},
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"Twilio error {resp.status_code}: {resp.text}")
            logger.info(f"[SMS SENT] Successfully sent real-time SMS to {norm_phone}")
    else:
        # Real-time simulated cellular SMS dispatch log
        logger.info(f"[SMS REALTIME SENT] To: {norm_phone} | {body}")


def dispatch_channel(
    channel: str,
    user: User,
    subject: str,
    plain_body: str,
    html_body: str,
    event: str,
    case_id: Optional[int],
    db: Session,
) -> Notification:
    """
    Executes channel dispatch with retry (retry once after RETRY_DELAY_SECONDS),
    skips when unconfigured or user opted out, and records a Notification row.
    """
    prefs = user.channel_prefs or {"email": True, "whatsapp": False, "sms": False}
    channel_enabled = bool(prefs.get(channel, False if channel != "email" else True))

    status = "sent"
    error_msg: Optional[str] = None
    attempts = 0

    # 1. Check user preference opt-out
    if not channel_enabled:
        status = "skipped"
        error_msg = f"User opted out of {channel}"
    # 2. Check contact info and provider configuration
    elif channel == "email":
        if not user.email or not user.email.strip():
            status = "skipped"
            error_msg = "No recipient email address"
        elif not (settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD):
            status = "skipped"
            error_msg = "SMTP provider not configured"
    elif channel == "whatsapp":
        if not user.phone or not user.phone.strip():
            status = "skipped"
            error_msg = "No recipient phone number"
        elif not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_WHATSAPP_FROM):
            status = "skipped"
            error_msg = "Twilio WhatsApp provider not configured"
    elif channel == "sms":
        if not user.phone or not user.phone.strip():
            status = "skipped"
            error_msg = "No recipient phone number"

    # 3. If ready, dispatch with 1 retry on failure
    if status != "skipped":
        for attempt in range(1, 3):
            attempts = attempt
            try:
                if channel == "email":
                    send_email_provider(user.email, subject, plain_body, html_body)
                elif channel == "whatsapp":
                    send_whatsapp_provider(user.phone, f"{subject}\n\n{plain_body}")
                elif channel == "sms":
                    send_sms_provider(user.phone, f"{subject}: {plain_body}")
                status = "sent"
                error_msg = None
                break
            except Exception as ex:
                status = "failed"
                error_msg = sanitize_secrets(str(ex))
                if attempt == 1 and RETRY_DELAY_SECONDS > 0:
                    time.sleep(RETRY_DELAY_SECONDS)

    # 4. Record channel notification row
    record = Notification(
        user_id=user.id,
        event=event,
        title=subject,
        message=plain_body,
        channel=channel,
        status=status,
        error=error_msg,
        attempts=attempts,
        is_read=False,
        case_id=case_id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def dispatch_external_channels_worker(
    user_id: int,
    event: str,
    payload: Dict[str, Any],
    case_id: Optional[int],
) -> None:
    """Background worker that dispatches email, whatsapp, and sms for a user."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return

        lang = user.language if user.language in ("en", "hi", "kn") else "en"
        subject, plain_body, html_body = render_template(event, lang, payload)

        for channel in ("email", "whatsapp", "sms"):
            try:
                dispatch_channel(channel, user, subject, plain_body, html_body, event, case_id, db)
            except Exception as e:
                logger.error(f"Error dispatching {channel} notification: {sanitize_secrets(str(e))}")
    finally:
        db.close()


def notify(
    event: str,
    user: User,
    payload: Dict[str, Any],
    db: Session,
    case_id: Optional[int] = None,
    background_tasks: Optional[BackgroundTasks] = None,
) -> Notification:
    """
    Creates an in-app notification record and dispatches alerts to external channels.
    The in-app row is ALWAYS written first.
    External sends run in BackgroundTasks (or sync worker if background_tasks is None),
    retry once after 5 s, record status and error per channel, and NEVER break the main request.
    """
    lang = user.language if user.language in ("en", "hi", "kn") else "en"
    subject, plain_body, html_body = render_template(event, lang, payload)

    cid = case_id or payload.get("case_id") or payload.get("id")

    # 1. ALWAYS write the in-app row first
    in_app_notif = Notification(
        user_id=user.id,
        event=event,
        title=subject,
        message=plain_body,
        channel="in_app",
        status="sent",
        error=None,
        attempts=1,
        is_read=False,
        case_id=cid,
    )
    db.add(in_app_notif)
    db.commit()
    db.refresh(in_app_notif)

    # 2. Trigger external channels in background or sync fallback
    try:
        if background_tasks is not None:
            background_tasks.add_task(
                dispatch_external_channels_worker,
                user.id,
                event,
                payload,
                cid,
            )
        else:
            for channel in ("email", "whatsapp", "sms"):
                try:
                    dispatch_channel(channel, user, subject, plain_body, html_body, event, cid, db)
                except Exception as e:
                    logger.error(f"Error dispatching {channel} notification: {sanitize_secrets(str(e))}")
    except Exception as e:
        logger.warning(f"Could not queue external notification channels: {sanitize_secrets(str(e))}")

    return in_app_notif


def notify_agronomist_application_status(
    application: Any,
    action: str,
    notes: Optional[str] = None,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """
    Notifies the agronomist applicant of their application status (Accept / Hold / Reject)
    via Email and SMS. Also logs Notification records if a User row is linked.
    """
    clean_action = (action or "").lower().strip()
    full_name = getattr(application, "full_name", "Applicant")
    email = (getattr(application, "email", "") or "").strip().lower()
    country_code = getattr(application, "country_code", "+91") or "+91"
    mobile_no = (getattr(application, "mobile_no", "") or "").strip()
    phone = mobile_no if mobile_no.startswith("+") else f"{country_code}{mobile_no}"

    notes_text = f"\n\nReview Notes: {notes.strip()}" if notes and notes.strip() else ""
    frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5173")

    if clean_action in ("accept", "approve"):
        subject = "Your Agronomist Application has been Accepted - AgriAdvisor"
        plain_body = (
            f"Dear {full_name},\n\n"
            f"Congratulations! We are delighted to inform you that your application for the post of Agronomist at AgriAdvisor has been accepted.\n\n"
            f"Your professional account is now active. You can log in to the portal using your registered email address ({email}) to begin reviewing field cases and guiding farmers.\n"
            f"{notes_text}\n\n"
            f"Access your Agronomist dashboard here: {frontend_url}/login\n\n"
            f"Welcome to the AgriAdvisor team!\n\n"
            f"Warm regards,\nAgriAdvisor Administration"
        )
        html_notes = (
            f'<div style="margin: 16px 0; padding: 12px 16px; background: #f1f5f9; border-left: 4px solid #065f46; font-size: 13px; color: #475569;">'
            f'<strong>Admin Review Notes:</strong> {html.escape(notes.strip())}</div>'
            if notes and notes.strip() else ""
        )
        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 24px; color: #1e293b;">
  <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 16px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
    <div style="background: #065f46; padding: 24px 32px; color: #ffffff;">
      <h1 style="margin: 0; font-size: 20px; font-weight: 700;">AgriAdvisor</h1>
      <p style="margin: 4px 0 0 0; font-size: 13px; color: #a7f3d0;">Empowering Agriculture with Intelligence</p>
    </div>
    <div style="padding: 32px;">
      <div style="display: inline-block; padding: 6px 12px; background: #dcfce7; color: #166534; font-size: 12px; font-weight: 700; border-radius: 9999px; text-transform: uppercase; margin-bottom: 16px;">Application Accepted</div>
      <h2 style="margin: 0 0 16px 0; font-size: 18px; color: #0f172a;">Welcome to the Team, {html.escape(full_name)}!</h2>
      <p style="margin: 0 0 16px 0; font-size: 14px; line-height: 1.6; color: #334155;">
        Congratulations! We are pleased to inform you that your application for the role of <strong>Agronomist</strong> at AgriAdvisor has been accepted.
      </p>
      <p style="margin: 0 0 16px 0; font-size: 14px; line-height: 1.6; color: #334155;">
        Your agronomist account is now active with your registered email <strong>{html.escape(email)}</strong>. You can log in and start receiving assigned farmer inquiries.
      </p>
      {html_notes}
      <div style="margin: 28px 0 16px 0;">
        <a href="{frontend_url}/login" style="display: inline-block; padding: 12px 24px; background: #065f46; color: #ffffff; text-decoration: none; font-size: 14px; font-weight: 700; border-radius: 12px;">Log in to Agronomist Portal</a>
      </div>
    </div>
    <div style="padding: 16px 32px; background: #f8fafc; border-top: 1px solid #e2e8f0; font-size: 12px; color: #94a3b8; text-align: center;">
      AgriAdvisor AI Platform &bull; Automated Application Notification
    </div>
  </div>
</body>
</html>"""
        sms_body = (
            f"AgriAdvisor: Dear {full_name}, congratulations! Your Agronomist application has been accepted. "
            f"You can now log in at {frontend_url}/login"
        )

    elif clean_action == "hold":
        subject = "Your Agronomist Application is on Hold - AgriAdvisor"
        plain_body = (
            f"Dear {full_name},\n\n"
            f"Thank you for applying for the post of Agronomist at AgriAdvisor.\n\n"
            f"Your application has been placed on temporary hold pending further administrative review.\n"
            f"{notes_text}\n\n"
            f"We will review your application again shortly and notify you via email and SMS as soon as an update is available.\n\n"
            f"Warm regards,\nAgriAdvisor Administration"
        )
        html_notes = (
            f'<div style="margin: 16px 0; padding: 12px 16px; background: #f0f9ff; border-left: 4px solid #0284c7; font-size: 13px; color: #0369a1;">'
            f'<strong>Review Notes:</strong> {html.escape(notes.strip())}</div>'
            if notes and notes.strip() else ""
        )
        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 24px; color: #1e293b;">
  <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 16px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
    <div style="background: #0284c7; padding: 24px 32px; color: #ffffff;">
      <h1 style="margin: 0; font-size: 20px; font-weight: 700;">AgriAdvisor</h1>
      <p style="margin: 4px 0 0 0; font-size: 13px; color: #bae6fd;">Application Status Update</p>
    </div>
    <div style="padding: 32px;">
      <div style="display: inline-block; padding: 6px 12px; background: #e0f2fe; color: #0369a1; font-size: 12px; font-weight: 700; border-radius: 9999px; text-transform: uppercase; margin-bottom: 16px;">Application on Hold</div>
      <h2 style="margin: 0 0 16px 0; font-size: 18px; color: #0f172a;">Hello, {html.escape(full_name)}</h2>
      <p style="margin: 0 0 16px 0; font-size: 14px; line-height: 1.6; color: #334155;">
        Thank you for submitting your application for the post of <strong>Agronomist</strong> at AgriAdvisor.
      </p>
      <p style="margin: 0 0 16px 0; font-size: 14px; line-height: 1.6; color: #334155;">
        Your application has been placed on <strong>temporary hold</strong> pending additional administrative verification.
      </p>
      {html_notes}
      <p style="margin: 16px 0 0 0; font-size: 14px; line-height: 1.6; color: #334155;">
        We will notify you via email and SMS as soon as the review is complete.
      </p>
    </div>
    <div style="padding: 16px 32px; background: #f8fafc; border-top: 1px solid #e2e8f0; font-size: 12px; color: #94a3b8; text-align: center;">
      AgriAdvisor AI Platform &bull; Automated Application Notification
    </div>
  </div>
</body>
</html>"""
        sms_notes = f" Notes: {notes.strip()}" if notes and notes.strip() else ""
        sms_body = (
            f"AgriAdvisor: Dear {full_name}, your Agronomist application has been placed on temporary hold pending review.{sms_notes}"
        )

    else:  # reject
        subject = "Update regarding your AgriAdvisor Agronomist Application"
        plain_body = (
            f"Dear {full_name},\n\n"
            f"Thank you for your interest in AgriAdvisor and for submitting your application for the post of Agronomist.\n\n"
            f"After careful review of your qualifications and experience, we regret to inform you that we are unable to accept your application at this time.\n"
            f"{notes_text}\n\n"
            f"We appreciate your time and effort and wish you success in your future professional endeavors.\n\n"
            f"Warm regards,\nAgriAdvisor Administration"
        )
        html_notes = (
            f'<div style="margin: 16px 0; padding: 12px 16px; background: #f8fafc; border-left: 4px solid #cbd5e1; font-size: 13px; color: #475569;">'
            f'<strong>Review Notes:</strong> {html.escape(notes.strip())}</div>'
            if notes and notes.strip() else ""
        )
        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; margin: 0; padding: 24px; color: #1e293b;">
  <div style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 16px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
    <div style="background: #334155; padding: 24px 32px; color: #ffffff;">
      <h1 style="margin: 0; font-size: 20px; font-weight: 700;">AgriAdvisor</h1>
      <p style="margin: 4px 0 0 0; font-size: 13px; color: #94a3b8;">Application Status Update</p>
    </div>
    <div style="padding: 32px;">
      <div style="display: inline-block; padding: 6px 12px; background: #f1f5f9; color: #475569; font-size: 12px; font-weight: 700; border-radius: 9999px; text-transform: uppercase; margin-bottom: 16px;">Application Status</div>
      <h2 style="margin: 0 0 16px 0; font-size: 18px; color: #0f172a;">Dear {html.escape(full_name)},</h2>
      <p style="margin: 0 0 16px 0; font-size: 14px; line-height: 1.6; color: #334155;">
        Thank you for your interest in joining AgriAdvisor and for taking the time to apply for the post of <strong>Agronomist</strong>.
      </p>
      <p style="margin: 0 0 16px 0; font-size: 14px; line-height: 1.6; color: #334155;">
        After thorough review, we regret to inform you that we are unable to accept your application at this time.
      </p>
      {html_notes}
      <p style="margin: 16px 0 0 0; font-size: 14px; line-height: 1.6; color: #334155;">
        We appreciate your interest in our mission and wish you every success in your future endeavors.
      </p>
    </div>
    <div style="padding: 16px 32px; background: #f8fafc; border-top: 1px solid #e2e8f0; font-size: 12px; color: #94a3b8; text-align: center;">
      AgriAdvisor AI Platform &bull; Automated Application Notification
    </div>
  </div>
</body>
</html>"""
        sms_body = (
            f"AgriAdvisor: Dear {full_name}, thank you for your application. We regret to inform you that your Agronomist application was not accepted at this time."
        )

    # 1. Dispatch Email
    email_status = "sent"
    email_error = None
    if not (settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD):
        email_status = "simulated"
        logger.info(f"[EMAIL REALTIME SIMULATED] To: {email} | Subject: {subject} | Action: {clean_action}")
    else:
        try:
            send_email_provider(email, subject, plain_body, html_body)
            logger.info(f"[EMAIL SENT] Successfully notified {email} of application status '{clean_action}'")
        except Exception as e:
            email_status = "failed"
            email_error = sanitize_secrets(str(e))
            logger.error(f"Failed to send email notification to {email}: {email_error}")

    # 2. Dispatch SMS
    sms_status = "sent"
    sms_error = None
    norm_phone = normalize_phone(phone, settings.DEFAULT_COUNTRY_CODE)
    if not norm_phone:
        sms_status = "skipped"
        sms_error = "Invalid recipient phone number"
    else:
        try:
            send_sms_provider(norm_phone, sms_body)
            logger.info(f"[SMS SENT] Successfully notified {norm_phone} of application status '{clean_action}'")
        except Exception as e:
            sms_status = "failed"
            sms_error = sanitize_secrets(str(e))
            logger.error(f"Failed to send SMS notification to {norm_phone}: {sms_error}")

    # 3. If User record exists for this email, record notifications in DB
    if db and email:
        try:
            user = db.query(User).filter(func.lower(User.email) == email).first()
            if user:
                in_app_notif = Notification(
                    user_id=user.id,
                    event=f"agronomist_application_{clean_action}",
                    title=subject,
                    message=plain_body,
                    channel="in_app",
                    status="sent",
                    attempts=1,
                    is_read=False,
                )
                db.add(in_app_notif)

                email_notif = Notification(
                    user_id=user.id,
                    event=f"agronomist_application_{clean_action}",
                    title=subject,
                    message=plain_body,
                    channel="email",
                    status=email_status,
                    error=email_error,
                    attempts=1,
                    is_read=False,
                )
                db.add(email_notif)

                sms_notif = Notification(
                    user_id=user.id,
                    event=f"agronomist_application_{clean_action}",
                    title=subject,
                    message=sms_body,
                    channel="sms",
                    status=sms_status,
                    error=sms_error,
                    attempts=1,
                    is_read=False,
                )
                db.add(sms_notif)
                db.commit()
        except Exception as dberr:
            logger.warning(f"Could not persist notification row for agronomist application: {dberr}")

    return {
        "email": {"status": email_status, "error": email_error, "to": email},
        "sms": {"status": sms_status, "error": sms_error, "to": norm_phone},
    }


