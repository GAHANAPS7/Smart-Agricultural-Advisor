import logging
import os
import re
import shutil
import time
from collections import defaultdict
from threading import Lock

from app.api.deps import get_current_user
from app.auth.firebase_client import FirebaseClient, get_firebase
from app.core.config import settings
from app.core.database import get_db
from app.models.models import AgronomistApplication, Farm, User
from app.schemas.schemas import (
    AgronomistApplicationRead,
    AvailabilityUpdate,
    LanguageUpdate,
    NotificationPrefsUpdate,
    UserMe,
    UserProfileUpdate,
    UserRegister,
    UserRegisterResponse,
)
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import func
from sqlalchemy.orm import Session

logger = logging.getLogger("agriadvisor.auth")

router = APIRouter(prefix="/auth", tags=["Authentication"])
me_router = APIRouter(tags=["Authentication"])

# Thread-safe in-memory rate limiter: 5 requests / minute per IP
_rate_limits = defaultdict(list)
_rate_limit_lock = Lock()
USERNAME_REGEX = re.compile(r"^[a-z0-9_.]{3,20}$")


def check_register_rate_limit(request: Request):
    ip = "unknown"
    if request.client and request.client.host:
        ip = request.client.host
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",")[0].strip()

    now = time.time()
    with _rate_limit_lock:
        _rate_limits[ip] = [t for t in _rate_limits[ip] if now - t < 60]
        if len(_rate_limits[ip]) >= 5:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts, try again in a minute.",
            )
        _rate_limits[ip].append(now)


def validate_username(username: str) -> str:
    cleaned = username.strip().lower()
    if not USERNAME_REGEX.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Username must be 3-20 characters long and contain only lowercase letters, digits, underscores, or periods.",
        )
    return cleaned


def validate_password(password: str) -> str:
    if len(password) < 6:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 6 characters long.",
        )
    return password


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserRegisterResponse,
    dependencies=[Depends(check_register_rate_limit)],
)
def register_farmer(
    payload: UserRegister,
    db: Session = Depends(get_db),
    fb: FirebaseClient = Depends(get_firebase),
):
    """
    Public registration endpoint: FARMER ONLY.
    Ignores any role passed in payload.
    Enforces username rules and min 6-char password.
    Creates Firebase user, sets 'farmer' custom claim, and inserts DB row.
    Rolls back Firebase user creation if DB insertion fails.
    """
    clean_username = validate_username(payload.username)
    validate_password(payload.password)

    # Check case-insensitive uniqueness in DB
    existing_db = db.query(User).filter(func.lower(User.username) == clean_username).first()
    if existing_db:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already taken",
        )

    # Check Firebase uniqueness
    login_email = f"{clean_username}@{settings.AUTH_EMAIL_DOMAIN}".lower()
    existing_fb = fb.get_user_by_email(login_email)
    if existing_fb:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already taken",
        )

    # 1. Create Firebase User
    try:
        uid = fb.create_user(
            email=login_email,
            password=payload.password,
            display_name=payload.full_name,
        )
        fb.set_role_claim(uid, "farmer")
    except Exception as e:
        logger.error(f"Failed to create user in Firebase: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register user in authentication service.",
        )

    # 2. Insert DB record
    user = User(
        username=clean_username,
        firebase_uid=uid,
        full_name=payload.full_name,
        role="farmer",  # Fixed to farmer
        email=str(payload.email) if payload.email else None,
        phone=payload.phone,
        language=payload.language or "en",
        active=True,
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except Exception as e:
        db.rollback()
        logger.error(f"DB insert failed for user {clean_username}, rolling back Firebase: {e}")
        try:
            fb.delete_user(uid)
        except Exception as del_err:
            logger.error(f"Failed to rollback Firebase user {uid}: {del_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database record creation failed.",
        )

    return UserRegisterResponse(username=clean_username, login_email=login_email)


@router.get("/me", response_model=UserMe)
@me_router.get("/me", response_model=UserMe)
def get_me(current_user: User = Depends(get_current_user)):
    """
    Returns the profile and assigned role of the currently authenticated user.
    """
    return current_user


@router.patch("/me/availability", response_model=UserMe)
@me_router.patch("/me/availability", response_model=UserMe)
def update_availability(
    payload: AvailabilityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Updates the availability flag of the current user (e.g. agronomist toggling queue availability).
    """
    current_user.available = payload.available
    db.commit()
    db.refresh(current_user)
    return current_user


@router.patch("/me/language", response_model=UserMe)
@me_router.patch("/me/language", response_model=UserMe)
def update_language(
    payload: LanguageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Updates the preferred language of the current user.
    """
    lang = payload.language.lower()
    if lang not in ("en", "hi", "kn"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Language must be one of: en, hi, kn",
        )
    current_user.language = lang
    db.commit()
    db.refresh(current_user)
    return current_user


@router.put("/me/notification-prefs", response_model=UserMe)
@me_router.put("/me/notification-prefs", response_model=UserMe)
def update_notification_prefs(
    payload: NotificationPrefsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Updates the notification channel preferences (email, whatsapp, sms) and contact details.
    """
    current_prefs = dict(current_user.channel_prefs or {"email": True, "whatsapp": False, "sms": False})
    if payload.channel_prefs:
        current_prefs.update(payload.channel_prefs)
    current_user.channel_prefs = current_prefs

    if payload.email is not None:
        current_user.email = payload.email.strip() or None
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    if payload.full_name is not None and payload.full_name.strip():
        current_user.full_name = payload.full_name.strip()

    db.commit()
    db.refresh(current_user)
    return current_user


@router.patch("/me/profile", response_model=UserMe)
@router.put("/me/profile", response_model=UserMe)
@me_router.patch("/me/profile", response_model=UserMe)
@me_router.put("/me/profile", response_model=UserMe)
def update_profile(
    payload: UserProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Updates the authenticated user's profile (name, phone, email, language, channel preferences).
    Synchronizes farm operator_name if the user is a farmer.
    """
    if payload.full_name is not None:
        new_name = payload.full_name.strip()
        old_name = current_user.full_name
        current_user.full_name = new_name or None
        if new_name:
            # Sync farm operator name if matching
            farms = db.query(Farm).filter(
                (Farm.operator_name == old_name) | (Farm.operator_name == current_user.username)
            ).all()
            for f in farms:
                f.operator_name = new_name

    if payload.email is not None:
        current_user.email = payload.email.strip() or None

    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None

    if payload.language is not None:
        lang = payload.language.lower().strip()
        if lang in ("en", "hi", "kn"):
            current_user.language = lang

    if payload.channel_prefs is not None:
        current_prefs = dict(current_user.channel_prefs or {"email": True, "whatsapp": False, "sms": False})
        current_prefs.update(payload.channel_prefs)
        current_user.channel_prefs = current_prefs

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post(
    "/agronomist-apply",
    status_code=status.HTTP_201_CREATED,
    response_model=AgronomistApplicationRead,
)
async def submit_agronomist_application(
    full_name: str = Form(...),
    email: str = Form(...),
    qualification: str = Form(...),
    experience: str = Form(...),
    country_code: str = Form("+91"),
    mobile_no: str = Form(...),
    dob: str | None = Form(None),
    resume: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    """
    Public registration endpoint for the post of Agronomist.
    Saves application and uploaded resume/CV for admin review.
    """
    clean_name = full_name.strip()
    clean_email = email.strip().lower()
    clean_qualification = qualification.strip()
    clean_exp = experience.strip()
    clean_cc = country_code.strip()
    clean_phone = mobile_no.strip()

    if not clean_name or not clean_email or not clean_qualification or not clean_exp or not clean_phone:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Full name, email, qualification, experience, and mobile number are required.",
        )

    # Check if application already submitted
    existing_app = (
        db.query(AgronomistApplication)
        .filter(
            AgronomistApplication.email == clean_email,
            AgronomistApplication.status.in_(["pending", "hold", "accepted"]),
        )
        .first()
    )
    if existing_app:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An application with email '{clean_email}' has already been submitted (status: {existing_app.status}).",
        )

    # Handle resume upload if provided
    resume_path = None
    resume_filename = None
    if resume and resume.filename:
        upload_dir = os.path.join(settings.UPLOAD_DIR or "uploads", "resumes")
        os.makedirs(upload_dir, exist_ok=True)
        safe_filename = f"{int(time.time())}_{re.sub(r'[^a-zA-Z0-9_.-]', '_', resume.filename)}"
        target_path = os.path.join(upload_dir, safe_filename)
        with open(target_path, "wb") as buffer:
            shutil.copyfileobj(resume.file, buffer)
        resume_path = target_path
        resume_filename = resume.filename

    app_record = AgronomistApplication(
        full_name=clean_name,
        email=clean_email,
        qualification=clean_qualification,
        experience=clean_exp,
        country_code=clean_cc,
        mobile_no=clean_phone,
        resume_path=resume_path,
        resume_filename=resume_filename,
        dob=dob.strip() if dob else None,
        status="pending",
    )
    db.add(app_record)
    db.commit()
    db.refresh(app_record)

    logger.info(f"New agronomist application submitted: ID {app_record.id} for {clean_name} ({clean_email})")
    return app_record


