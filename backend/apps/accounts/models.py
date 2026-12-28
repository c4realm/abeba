import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, password=None, **extra):
        if not phone:
            raise ValueError("phone is required")
        user = self.model(phone=phone, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", "admin")
        return self.create_user(phone, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        MEMBER = "member"
        ADMIN = "admin"
        COMPLIANCE = "compliance"
        SUPPORT = "support"
        FINANCE_REVIEWER = "finance_reviewer"
        SECURITY_ADMIN = "security_admin"

    class Standing(models.TextChoices):
        GOOD = "good"
        RESTRICTED = "restricted"
        SUSPENDED = "suspended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=16, unique=True)  # +2519XXXXXXXX
    email = models.EmailField(unique=True, null=True, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    full_name = models.CharField(max_length=120, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    standing = models.CharField(max_length=12, choices=Standing.choices, default=Standing.GOOD)
    birth_date = models.DateField(null=True, blank=True)
    student_id = models.CharField(max_length=32, unique=True, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []
    objects = UserManager()


class AuthToken(models.Model):
    """Single-use hashed token for email verification and password reset."""
    class Purpose(models.TextChoices):
        VERIFY_EMAIL = "verify_email"
        PASSWORD_RESET = "password_reset"  # noqa: S105

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="auth_tokens")
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class StudentRegistry(models.Model):
    """Mock university registry (seed from CSV)."""
    student_id = models.CharField(max_length=32, unique=True)
    full_name = models.CharField(max_length=120)
    institution = models.CharField(max_length=120)
    enrolled_until = models.DateField()


class IdentityVerification(models.Model):
    """Minimal Fayda eSignet verification state (no biometrics or raw ID images/numbers)."""
    class Provider(models.TextChoices):
        FAYDA_ESIGNET = "fayda_esignet"
        DEV_SIMULATION = "dev_simulation"

    class Status(models.TextChoices):
        PENDING = "pending"
        VERIFIED = "verified"
        FAILED = "failed"
        DEV_SIMULATION = "dev_simulation"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="identity_verifications")
    provider = models.CharField(max_length=24, choices=Provider.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    subject_ref = models.CharField(max_length=128, blank=True)  # opaque provider sub hash/reference
    consent_recorded_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    failure_code = models.CharField(max_length=64, blank=True)
    claims_summary = models.JSONField(default=dict)  # minimal non-sensitive claims (e.g. verified_flag)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user", "status"])]


class FaydaAuthState(models.Model):
    """Single-use OIDC state, nonce, and PKCE S256 verifier."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="fayda_states")
    state = models.CharField(max_length=128, unique=True)
    nonce = models.CharField(max_length=128)
    code_verifier = models.CharField(max_length=128)
    code_hash_used = models.CharField(max_length=64, blank=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
