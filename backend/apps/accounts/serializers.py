from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from services import accounts as account_service

from .models import User


class RegisterSerializer(serializers.Serializer):
    phone = serializers.RegexField(r"^\+251[79]\d{8}$")
    full_name = serializers.CharField(max_length=120)
    email = serializers.EmailField(required=False, allow_blank=False)
    birth_date = serializers.DateField(required=False, allow_null=True)
    password = serializers.CharField(write_only=True)

    def validate_phone(self, value):
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError("Could not register with these details.")
        return value

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Could not register with these details.")
        return value

    def validate_birth_date(self, value):
        if value is not None and not account_service.is_adult(value):
            raise serializers.ValidationError("Members must be at least 18 years old.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, data):
        # role/standing are never taken from input (mass-assignment guard, T2)
        return User.objects.create_user(
            phone=data["phone"],
            password=data["password"],
            full_name=data["full_name"],
            email=data.get("email"),
            birth_date=data.get("birth_date"),
        )


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id", "phone", "full_name", "email", "email_verified_at",
            "birth_date", "student_id", "role", "standing", "created_at",
        ]
        read_only_fields = ["id", "phone", "email_verified_at", "role", "standing", "created_at"]

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Email cannot be used.")
        return value

    def validate_birth_date(self, value):
        if value is not None and not account_service.is_adult(value):
            raise serializers.ValidationError("Members must be at least 18 years old.")
        return value

    def validate_student_id(self, value):
        if value:
            account_service.verify_student_record(self.instance, value)
        return value

    def update(self, instance, validated_data):
        email_changed = "email" in validated_data and validated_data["email"] != instance.email
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if email_changed:
            instance.email_verified_at = None
        instance.save()
        return instance


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=256)


class PasswordResetRequestSerializer(serializers.Serializer):
    identifier = serializers.CharField(max_length=120)


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=256)
    password = serializers.CharField(write_only=True)
