from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from services import accounts as account_service
from services import audit, fayda
from services.rules import RuleViolation

from .serializers import (
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileSerializer,
    RegisterSerializer,
    TokenSerializer,
)

REFRESH_COOKIE = "abeba_refresh"


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
        path="/api/v1/auth/",
    )


def _client_ip(request) -> str | None:
    return request.META.get("REMOTE_ADDR")


class Register(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = s.save()
        return Response({"id": str(user.id), "phone": user.phone}, status=status.HTTP_201_CREATED)


class Login(TokenObtainPairView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request, *args, **kwargs):
        try:
            response = super().post(request, *args, **kwargs)
        except AuthenticationFailed:
            audit.log_security_event(
                "auth.login_failed",
                ip_address=_client_ip(request),
                detail={"phone": str(request.data.get("phone", ""))[:16]},
            )
            raise
        refresh = response.data.pop("refresh", None)
        if refresh:
            _set_refresh_cookie(response, refresh)
        return response


class Refresh(TokenRefreshView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request, *args, **kwargs):
        raw_refresh = request.COOKIES.get(REFRESH_COOKIE)
        if not raw_refresh:
            return Response({"detail": "Refresh cookie missing."}, status=status.HTTP_401_UNAUTHORIZED)
        serializer = self.get_serializer(data={"refresh": raw_refresh})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError:
            audit.log_security_event("auth.refresh_failed", ip_address=_client_ip(request))
            return Response({"detail": "Invalid or expired refresh token."}, status=status.HTTP_401_UNAUTHORIZED)
        data = dict(serializer.validated_data)
        rotated = data.pop("refresh", None)
        response = Response(data, status=status.HTTP_200_OK)
        if rotated:
            _set_refresh_cookie(response, rotated)
        return response


class Logout(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        raw_refresh = request.COOKIES.get(REFRESH_COOKIE)
        if raw_refresh:
            try:
                RefreshToken(raw_refresh).blacklist()
            except TokenError:
                pass
        response = Response({"detail": "Logged out."})
        response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth/")
        return response


class Profile(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(ProfileSerializer(request.user).data)

    def patch(self, request):
        s = ProfileSerializer(request.user, data=request.data, partial=True)
        try:
            s.is_valid(raise_exception=True)
        except account_service.AccountRuleError as err:
            raise ValidationError({"student_id": [err.message]}) from err
        s.save()
        return Response(s.data)


class VerifyEmailRequest(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        try:
            account_service.request_email_verification(request.user)
        except account_service.AccountRuleError as err:
            raise ValidationError({"detail": err.message}) from err
        return Response({"detail": "Verification email sent."})


class VerifyEmailConfirm(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = TokenSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            account_service.confirm_email_verification(s.validated_data["token"])
        except account_service.AccountRuleError as err:
            raise ValidationError({"detail": err.message}) from err
        return Response({"detail": "Email verified."})


class PasswordResetRequest(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = PasswordResetRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        account_service.request_password_reset(s.validated_data["identifier"])
        return Response({"detail": "If an account with that identifier exists, a reset token has been sent."})


class PasswordResetConfirm(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        s = PasswordResetConfirmSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            account_service.confirm_password_reset(s.validated_data["token"], s.validated_data["password"])
        except account_service.AccountRuleError as err:
            raise ValidationError({"detail": err.message}) from err
        except DjangoValidationError as err:
            raise ValidationError({"password": list(err.messages)}) from err
        return Response({"detail": "Password reset complete."})


class FaydaStatus(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(fayda.fayda_status_summary(request.user))


class FaydaStart(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        consent = bool(request.data.get("consent_accepted", False))
        try:
            payload = fayda.start_fayda_flow(request.user, consent_accepted=consent)
        except RuleViolation as err:
            raise ValidationError({"detail": err.message, "code": err.code}) from err
        return Response(payload)


class FaydaCallback(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        state = str(request.data.get("state", "")).strip()
        code = str(request.data.get("code", "")).strip()
        try:
            record = fayda.consume_fayda_callback(request.user, state=state, code=code)
        except RuleViolation as err:
            raise ValidationError({"detail": err.message, "code": err.code}) from err
        return Response({"status": record.status, "provider": record.provider})


class FaydaSimulate(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        consent = bool(request.data.get("consent_accepted", False))
        try:
            record = fayda.run_dev_simulation(request.user, consent_accepted=consent)
        except RuleViolation as err:
            raise ValidationError({"detail": err.message, "code": err.code}) from err
        return Response({
            "status": record.status,
            "provider": record.provider,
            "label": "Development simulation — not Fayda verified",
        })
