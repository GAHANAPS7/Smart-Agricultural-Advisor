from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status, Body
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Notification, User
from app.schemas.schemas import NotificationRead
from app.api.deps import get_current_user

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=List[NotificationRead])
def get_user_notifications(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    unread: Optional[bool] = Query(None),
    channel: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Returns notifications for the authenticated user with paging, optional unread filter,
    and optional channel filter, sorted by most recent.
    """
    query = db.query(Notification).filter(Notification.user_id == current_user.id)

    if unread is True:
        query = query.filter(Notification.is_read == False)
    elif unread is False:
        query = query.filter(Notification.is_read == True)

    if channel:
        query = query.filter(Notification.channel == channel)

    return (
        query.order_by(Notification.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/channels/status")
def get_channel_status():
    """
    Returns public health/configuration status of communication providers (SMTP, Twilio).
    """
    from app.core.config import settings

    smtp_configured = bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)
    twilio_configured = bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN)
    whatsapp_configured = bool(twilio_configured and settings.TWILIO_WHATSAPP_FROM)

    return {
        "email": {
            "configured": smtp_configured,
            "provider": settings.SMTP_HOST if smtp_configured else "Unconfigured (Missing SMTP)",
            "from_address": settings.EMAIL_FROM or settings.SMTP_USER if smtp_configured else None,
        },
        "sms": {
            "configured": twilio_configured,
            "mode": "twilio" if twilio_configured else "simulated",
            "provider": "Twilio REST API" if twilio_configured else "Real-time Console Simulator",
            "default_country_code": settings.DEFAULT_COUNTRY_CODE or "+91",
        },
        "whatsapp": {
            "configured": whatsapp_configured,
            "provider": "Twilio WhatsApp Sandbox" if whatsapp_configured else "Unconfigured",
        },
    }


@router.post("/test")
def send_user_test_notification(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Sends a live test notification (Email, SMS, WhatsApp, or In-App) to the authenticated user.
    Records delivery status and returns detailed delivery confirmation.
    """
    import datetime
    import time
    from app.services.notifications import dispatch_channel
    from app.core.config import settings

    channel = (payload.get("channel") or "in_app").lower().strip()
    if channel not in ("email", "sms", "whatsapp", "in_app"):
        raise HTTPException(
            status_code=400,
            detail="Channel must be one of: email, sms, whatsapp, in_app",
        )

    user_name = current_user.full_name or current_user.username or "Farmer"
    subject = f"Test Notification ({channel.upper()}) - AgriAdvisor"

    if channel == "email":
        if not current_user.email or not current_user.email.strip():
            raise HTTPException(
                status_code=400,
                detail="Please enter and save your Contact Email first before sending a test email.",
            )
        plain_body = (
            f"Hello {user_name},\n\n"
            f"This is a test notification from AgriAdvisor AI verifying that your Email alert channel is working properly!\n\n"
            f"Recipient: {current_user.email}\n"
            f"Timestamp: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            f"Best regards,\nAgriAdvisor Team"
        )
        html_body = f"""<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; padding: 20px; color: #1e293b; background: #f8fafc;">
  <div style="max-width: 500px; margin: 0 auto; background: #ffffff; border-radius: 12px; padding: 24px; border: 1px solid #e2e8f0; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);">
    <div style="background: #065f46; color: white; padding: 14px 18px; border-radius: 10px; font-weight: bold; margin-bottom: 18px; font-size: 16px;">
      AgriAdvisor AI &bull; Test Email
    </div>
    <p style="font-size: 14px; line-height: 1.5;">Hello <strong>{user_name}</strong>,</p>
    <p style="font-size: 14px; line-height: 1.5;">This is a test notification verifying that your <strong>Email alert channel</strong> is active and delivering correctly!</p>
    <div style="padding: 14px; background: #f1f5f9; border-radius: 8px; font-size: 13px; margin: 18px 0; border-left: 4px solid #065f46;">
      <div><strong>Recipient:</strong> {current_user.email}</div>
      <div><strong>Status:</strong> Active &amp; Verified</div>
      <div><strong>Date/Time:</strong> {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
    </div>
    <p style="font-size: 12px; color: #64748b; margin-top: 24px; border-top: 1px solid #f1f5f9; padding-top: 12px;">
      AgriAdvisor Automated Notification System
    </p>
  </div>
</body>
</html>"""

    elif channel == "sms":
        if not current_user.phone or not current_user.phone.strip():
            raise HTTPException(
                status_code=400,
                detail="Please enter and save your Contact Phone first before sending a test SMS.",
            )
        plain_body = f"AgriAdvisor: Hello {user_name}, your SMS alerts are active and verified! (Test ID: {int(time.time())})"
        html_body = plain_body

    else:
        plain_body = f"AgriAdvisor: Hello {user_name}, test message on {channel} channel."
        html_body = plain_body

    notif = dispatch_channel(
        channel=channel,
        user=current_user,
        subject=subject,
        plain_body=plain_body,
        html_body=html_body,
        event="user_test",
        case_id=None,
        db=db,
    )

    twilio_configured = bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN)

    return {
        "status": notif.status,
        "channel": channel,
        "recipient": current_user.email if channel == "email" else current_user.phone,
        "error": notif.error,
        "notification_id": notif.id,
        "mode": "twilio" if (channel == "sms" and twilio_configured) else ("simulated" if channel == "sms" else "smtp"),
        "message": (
            f"Test email successfully sent to {current_user.email}!"
            if (channel == "email" and notif.status == "sent")
            else (
                f"Test SMS dispatched to {current_user.phone} via Twilio!"
                if (channel == "sms" and notif.status == "sent" and twilio_configured)
                else (
                    f"Test SMS simulated and logged to backend console for {current_user.phone}. (To receive live SMS on your phone, configure TWILIO_ACCOUNT_SID in backend/.env)"
                    if (channel == "sms" and notif.status == "sent")
                    else (
                        f"Failed to send {channel} notification: {notif.error or 'unknown error'}"
                        if notif.status == "failed"
                        else f"Notification status: {notif.status} ({notif.error or ''})"
                    )
                )
            )
        ),
    }


@router.patch("/{id}/read", response_model=NotificationRead)
def mark_notification_read(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Marks a notification as read. Enforces user ownership.
    """
    notif = db.query(Notification).filter(Notification.id == id).first()
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    # Enforce that farmers and users cannot access or mark other users' notifications
    if notif.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this notification",
        )

    notif.is_read = True
    notif.status = "read"
    db.commit()
    db.refresh(notif)
    return notif


@router.post("/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Marks all unread notifications for the authenticated user as read.
    """
    updated_count = (
        db.query(Notification)
        .filter(
            Notification.user_id == current_user.id,
            Notification.is_read == False,
        )
        .update(
            {"is_read": True, "status": "read"},
            synchronize_session="fetch",
        )
    )
    db.commit()
    return {"message": "All notifications marked as read", "count": updated_count}
