"""Account lifecycle helpers: age check, single-use auth tokens, and student registry checks."""
import hashlib
import secrets
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.db import transaction

from apps.accounts.models import AuthToken, StudentRegistry, User
from apps.core.clock import get_now
from services import audit
from services.rules import ADDIS


class AccountRuleError(Exception):
    """Raised when an account business rule or token check fails."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def is_adult(birth_date: date | None, today: date | None = None) -> bool:
    """Charter 6.1: members must be at least 18 years old."""
    if birth_date is None:
        return False
    today = today or get_now().astimezone(ADDIS).date()
    age = (today.year - birth_date.year) - ((today.month, today.day) < (birth_date.month, birth_date.day))
    return age >= 18


@transaction.atomic
def issue_auth_token(user: User, purpose: str, ttl_hours: int = 24) -> str:
    """Create a single-use hashed token and invalidate prior unused tokens of the same purpose."""
    now = get_now()
    AuthToken.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(used_at=now)
    raw = secrets.token_urlsafe(32)
    AuthToken.objects.create(
        user=user,
        purpose=purpose,
        token_hash=hash_token(raw),
        expires_at=now + timedelta(hours=ttl_hours),
    )
    return raw


@transaction.atomic
def consume_auth_token(raw_token: str, purpose: str) -> AuthToken:
    """Validate and mark a single-use token as consumed."""
    now = get_now()
    digest = hash_token(raw_token)
    token = AuthToken.objects.select_for_update().select_related("user").filter(
        token_hash=digest, purpose=purpose
    ).first()
    if not token or token.used_at is not None or token.expires_at <= now:
        raise AccountRuleError("invalid_token", "Token is invalid or expired.")
    token.used_at = now
    token.save(update_fields=["used_at"])
    return token


def request_email_verification(user: User) -> None:
    if not user.email:
        raise AccountRuleError("missing_email", "Set an email address before requesting verification.")
    raw = issue_auth_token(user, AuthToken.Purpose.VERIFY_EMAIL, ttl_hours=24)
    send_mail(
        subject="Verify your Abeba Equb email",
        message=f"Use this verification token: {raw}",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


@transaction.atomic
def confirm_email_verification(raw_token: str) -> User:
    token = consume_auth_token(raw_token, AuthToken.Purpose.VERIFY_EMAIL)
    user = User.objects.select_for_update().get(pk=token.user_id)
    user.email_verified_at = get_now()
    user.save(update_fields=["email_verified_at"])
    audit.append_event("account.email_verified", {"user": str(user.id)}, actor=user)
    return user


def request_password_reset(identifier: str) -> None:
    """Send password reset token if a matching user with a verified/set email exists. Never reveals existence."""
    user = User.objects.filter(phone=identifier).first() or User.objects.filter(email__iexact=identifier).first()
    if not user or not user.email:
        return
    raw = issue_auth_token(user, AuthToken.Purpose.PASSWORD_RESET, ttl_hours=1)
    send_mail(
        subject="Reset your Abeba Equb password",
        message=f"Use this single-use reset token: {raw}",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


@transaction.atomic
def confirm_password_reset(raw_token: str, new_password: str) -> User:
    token = consume_auth_token(raw_token, AuthToken.Purpose.PASSWORD_RESET)
    user = User.objects.select_for_update().get(pk=token.user_id)
    validate_password(new_password, user=user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    audit.append_event("account.password_reset", {"user": str(user.id)}, actor=user)
    return user


def verify_student_record(user: User, student_id: str) -> StudentRegistry:
    """Verify student ID against mock StudentRegistry and ensure 1:1 binding."""
    today = get_now().astimezone(ADDIS).date()
    reg = StudentRegistry.objects.filter(student_id=student_id, enrolled_until__gte=today).first()
    if not reg:
        raise AccountRuleError("student_invalid", "Valid active student registry record is required.")
    taken = User.objects.filter(student_id=student_id).exclude(pk=user.pk).exists()
    if taken:
        raise AccountRuleError("student_taken", "This student ID is already linked to another account.")
    return reg


def restore_standing_if_clear(user: User, group=None) -> bool:
    """Restore a restricted user's standing to GOOD once all defaults and open payout claims are settled."""
    from apps.cycles.models import Obligation
    from apps.money.models import ShortfallCover

    if user.standing != User.Standing.RESTRICTED:
        return False
    still_defaulted = Obligation.objects.filter(
        membership__user=user, status=Obligation.Status.DEFAULTED
    ).exists()
    still_claimed = ShortfallCover.objects.filter(
        membership__user=user, source=ShortfallCover.Source.PAYOUT_CLAIM, settled_at__isnull=True
    ).exists()
    if still_defaulted or still_claimed:
        return False
    user.standing = User.Standing.GOOD
    user.save(update_fields=["standing"])
    audit.append_event("user.standing_restored", {"user": str(user.id)}, actor=user, group=group)
    return True
