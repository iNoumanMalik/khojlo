from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import ensure_active, get_current_user, require_current_privacy_policy
from app.core.config import settings
from app.core.database import get_db
from app.core.inbox import inbox_key
from app.core.rate_limit import FailureLimiter
from app.core.security import (
    PASSWORD_RESET_TOKEN,
    REFRESH_TOKEN,
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    password_stamp,
    stamp_matches,
    decode_token,
    hash_password,
    verify_google_id_token,
    verify_password,
)
from app.core.throwaway_emails import is_throwaway
from app.models.otp import OtpPurpose
from app.models.user import User, UserRole
from app.schemas.auth import (
    ForgotPasswordRequest,
    GoogleAuthRequest,
    LoginRequest,
    MessageResponse,
    OtpSentResponse,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    ResetTokenResponse,
    TokenPair,
    VerifyEmailRequest,
    VerifyResetOtpRequest,
)
from app.schemas.user import UserOut
from app.services import otp_service, verification_service
from app.services.reserved_names import person_name_problem, safe_person_name

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens_for(user: User) -> TokenPair:
    ensure_active(user)  # Module 8: no new sessions for suspended or banned accounts
    return TokenPair(
        access_token=create_access_token(user.id, password_stamp(user.hashed_password)),
        refresh_token=create_refresh_token(user.id, password_stamp(user.hashed_password)),
    )


def _by_email(db: Session, email: str) -> User | None:
    """The account with this email, whatever its capital letters. New accounts are stored
    in small letters; older ones may not be."""
    return db.scalar(select(User).where(func.lower(User.email) == email.strip().lower())
                     .order_by(User.is_verified.desc(), User.id).limit(1))


def _in_inbox(db: Session, email: str) -> User | None:
    """An account whose email reaches the same mailbox as this one, a verified one first."""
    if not settings.ONE_ACCOUNT_PER_MAILBOX:
        return None
    return db.scalar(select(User).where(User.inbox == inbox_key(email))
                     .order_by(User.is_verified.desc(), User.id).limit(1))


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> User:
    exists = _by_email(db, payload.email)
    if exists:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered"
        )
    if _in_inbox(db, payload.email) is not None:  # BR-28
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an account with another spelling of this email. "
                   "Sign in to that one instead.",
        )
    if is_throwaway(payload.email):  # BR-28
        raise HTTPException(
            status_code=422,
            detail="Please use your own email address. Temporary ones can’t be used here.",
        )
    if why := person_name_problem(payload.full_name):  # BR-26
        raise HTTPException(status_code=422, detail=why)
    require_current_privacy_policy(payload.privacy_policy_version)
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        interests=payload.interests,
    )
    user.record_privacy_consent()
    db.add(user)
    db.commit()
    db.refresh(user)
    otp_service.create_and_send(db, user, OtpPurpose.verify_email, background_tasks)
    return user


# Failed sign-ins are counted per (client IP, email) and per IP; see Settings.LOGIN_*. A
# lockout is per pair, so someone typing a victim's email from another address can't lock
# the victim out. Behind a reverse proxy, run uvicorn with --proxy-headers so the IP is real.
login_limiter = FailureLimiter(settings.LOGIN_MAX_FAILURES, settings.LOGIN_FAILURE_WINDOW_SECONDS)
login_ip_limiter = FailureLimiter(
    settings.LOGIN_MAX_FAILURES_PER_IP, settings.LOGIN_FAILURE_WINDOW_SECONDS
)


def _authenticate(request: Request, db: Session, email: str, password: str) -> User:
    """Checks an email and password; shared by the JSON and Swagger form endpoints.

    While a lockout lasts, even the right password is refused: otherwise the lock would
    only slow guessing down for attackers who have to be right once.
    """
    ip = request.client.host if request.client else "unknown"
    pair = (ip, email.strip().lower())
    wait = max(login_limiter.retry_after(pair), login_ip_limiter.retry_after(ip))
    if wait:
        minutes = max(1, -(-wait // 60))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed sign-in attempts. Try again in {minutes} "
            f"minute{'s' if minutes != 1 else ''}.",
            headers={"Retry-After": str(wait)},
        )
    user = _by_email(db, email)
    if user is None or not verify_password(password, user.hashed_password):
        # An unknown email counts too, so the lockout doesn't reveal which emails exist.
        login_limiter.record(pair)
        login_ip_limiter.record(ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password"
        )
    login_limiter.reset(pair)
    return user


@router.post("/login", response_model=TokenPair)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenPair:
    return _tokens_for(_authenticate(request, db, payload.email, payload.password))


@router.post("/login/form", response_model=TokenPair, include_in_schema=False)
def login_form(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenPair:
    """OAuth2 password-flow endpoint so Swagger's Authorize button works."""
    return _tokens_for(_authenticate(request, db, form.username, form.password))


@router.post("/google", response_model=TokenPair)
def google_login(payload: GoogleAuthRequest, db: Session = Depends(get_db)) -> TokenPair:
    claims = verify_google_id_token(payload.id_token)
    if claims is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Google ID token"
        )
    google_id = claims["sub"]
    email = (claims.get("email") or "").strip().lower()
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Google account has no email"
        )

    user = db.execute(select(User).where(User.google_id == google_id)).scalar_one_or_none()
    if user is None:
        user = _by_email(db, email)
        if user is None:
            # Another spelling of their address. Only if they proved it's theirs: anyone can
            # sign up with an address they don't own and leave it unverified.
            same = _in_inbox(db, email)
            if same is not None and same.is_verified and same.google_id is None:
                user = same
        if user is not None:
            user.google_id = google_id
            user.is_verified = True  # Google already proved ownership of this email
        else:
            user = User(
                email=email,
                full_name=safe_person_name(claims.get("name") or email.split("@")[0]),
                hashed_password=None,
                google_id=google_id,
                role=UserRole.customer,
                is_verified=True,
            )
            db.add(user)
        db.commit()
        db.refresh(user)
    return _tokens_for(user)


@router.post("/refresh", response_model=TokenPair)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    data = decode_token(payload.refresh_token)
    if data is None or data.get("type") != REFRESH_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )
    user = db.get(User, int(data["sub"]))
    if user is None or not stamp_matches(data, user.hashed_password):  # B05
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token"
        )
    return _tokens_for(user)


# ─────────────────────────── email verification ───────────────────────────


@router.post("/email/verify/send", response_model=OtpSentResponse)
def send_verification_email(
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OtpSentResponse:
    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email is already verified"
        )
    cooldown = otp_service.create_and_send(db, user, OtpPurpose.verify_email, background_tasks)
    return OtpSentResponse(
        expires_in_minutes=settings.OTP_EXPIRE_MINUTES, resend_cooldown_seconds=cooldown
    )


@router.post("/email/verify", response_model=UserOut)
def verify_email(
    payload: VerifyEmailRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if not user.is_verified:
        otp_service.verify_code(db, user, OtpPurpose.verify_email, payload.code)
        user.is_verified = True
        # Module 8: a verified email is one of the automatic verification checks.
        jobs = [job for b in user.businesses for job in verification_service.refresh(db, b)]
        db.commit()
        db.refresh(user)
        for job in jobs:
            background_tasks.add_task(job)
    return user


# ─────────────────────────── forgot / reset password ───────────────────────────


@router.post("/password/forgot", response_model=OtpSentResponse)
def forgot_password(
    payload: ForgotPasswordRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> OtpSentResponse:
    generic = OtpSentResponse(
        expires_in_minutes=settings.OTP_EXPIRE_MINUTES,
        resend_cooldown_seconds=settings.OTP_RESEND_COOLDOWN_SECONDS,
    )
    user = _by_email(db, payload.email)
    # Google-only accounts have no password to reset. Respond identically to the
    # unknown-email case either way, so this endpoint can't be used to enumerate
    # registered emails.
    if user is None or user.hashed_password is None:
        return generic
    try:
        cooldown = otp_service.create_and_send(db, user, OtpPurpose.reset_password,
                                               background_tasks)
    except HTTPException as exc:
        # B07: "please wait" or "too many today" would tell a stranger this email has an
        # account. Answer exactly as for an unknown email; no new code is sent.
        if exc.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            return generic
        raise
    return OtpSentResponse(
        expires_in_minutes=settings.OTP_EXPIRE_MINUTES, resend_cooldown_seconds=cooldown
    )


@router.post("/password/forgot/verify", response_model=ResetTokenResponse)
def verify_reset_otp(
    payload: VerifyResetOtpRequest, db: Session = Depends(get_db)
) -> ResetTokenResponse:
    user = _by_email(db, payload.email)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect code.")
    otp_service.verify_code(db, user, OtpPurpose.reset_password, payload.code)
    return ResetTokenResponse(
        reset_token=create_password_reset_token(user.id, password_stamp(user.hashed_password)),
        expires_in_minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
    )


@router.post("/password/reset", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> MessageResponse:
    data = decode_token(payload.reset_token)
    if data is None or data.get("type") != PASSWORD_RESET_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired reset token"
        )
    user = db.get(User, int(data["sub"]))
    # B05: once the password changes, this reset token (and every sign-in) is spent.
    if user is None or not stamp_matches(data, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired reset token"
        )
    user.hashed_password = hash_password(payload.new_password)
    db.commit()
    return MessageResponse(message="Password updated. You can now sign in.")
