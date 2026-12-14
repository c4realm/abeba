from decimal import Decimal

from rest_framework import serializers

from apps.cycles.models import Cycle, Obligation

from .models import Group, GroupTerms, Guarantor, Membership


class GroupCreateSerializer(serializers.Serializer):
    """Whitelist of what a client may send. Anything else (organizer, status, invite_code...) is ignored."""
    name = serializers.CharField(min_length=3, max_length=80, trim_whitespace=True)
    member_count = serializers.IntegerField(min_value=3, max_value=50)
    contribution = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("50"), max_value=Decimal("100000")
    )
    frequency = serializers.ChoiceField(choices=["weekly", "biweekly", "monthly"])
    payout_model = serializers.ChoiceField(
        choices=Group.PayoutModel.values, required=False, default=Group.PayoutModel.ROTATIONAL
    )
    student_only = serializers.BooleanField(required=False, default=False)


class GroupSerializer(serializers.ModelSerializer):
    """What we send back. The invite code is only shown to the organizer."""
    organizer = serializers.CharField(source="organizer.full_name", read_only=True)
    is_organizer = serializers.SerializerMethodField()
    invite_code = serializers.SerializerMethodField()
    terms_hash = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = [
            "id", "name", "member_count", "contribution", "frequency", "payout_model", "lottery_seed", "status",
            "student_only", "start_date", "organizer", "is_organizer", "invite_code", "terms_hash", "created_at",
        ]
        read_only_fields = fields

    def get_is_organizer(self, group) -> bool:
        return group.organizer_id == self.context["request"].user.id

    def get_invite_code(self, group):
        return group.invite_code if self.get_is_organizer(group) else None

    def get_terms_hash(self, group):
        terms = group.terms.order_by("-version").first()
        return terms.terms_hash if terms else None


class JoinGroupSerializer(serializers.Serializer):
    invite_code = serializers.CharField(max_length=16, trim_whitespace=True)
    tier_request = serializers.ChoiceField(choices=["", "early", "middle", "late"], required=False, default="")
    student_id = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")


class ApproveMemberSerializer(serializers.Serializer):
    tier = serializers.ChoiceField(choices=["early", "middle", "late"], required=False, allow_null=True)
    slot = serializers.IntegerField(min_value=1, max_value=50, required=False, allow_null=True)


class AcceptTermsSerializer(serializers.Serializer):
    terms_hash = serializers.CharField(min_length=64, max_length=64)


class StartGroupSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False, allow_null=True)


class GroupTermsSerializer(serializers.ModelSerializer):
    class Meta:
        model = GroupTerms
        fields = ["version", "terms_json", "terms_hash", "frozen_at"]
        read_only_fields = fields


class MembershipSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    user_id = serializers.UUIDField(source="user.id", read_only=True)

    class Meta:
        model = Membership
        fields = [
            "id", "user_id", "full_name", "status", "tier_request",
            "tier", "slot", "accepted_terms_hash", "accepted_at",
        ]
        read_only_fields = fields


class CycleSerializer(serializers.ModelSerializer):
    recipient_name = serializers.CharField(source="recipient.user.full_name", read_only=True, default=None)
    recipient_slot = serializers.IntegerField(source="recipient.slot", read_only=True, default=None)
    paid_count = serializers.SerializerMethodField()
    total_count = serializers.SerializerMethodField()

    class Meta:
        model = Cycle
        fields = [
            "id", "number", "due_date", "status", "recipient",
            "recipient_name", "recipient_slot", "paid_count", "total_count",
        ]
        read_only_fields = fields

    def get_paid_count(self, cycle) -> int:
        return cycle.obligations.filter(status__in=[Obligation.Status.PAID, Obligation.Status.COVERED]).count()

    def get_total_count(self, cycle) -> int:
        return cycle.obligations.count()


class ObligationSerializer(serializers.ModelSerializer):
    cycle_number = serializers.IntegerField(source="cycle.number", read_only=True)
    due_date = serializers.DateField(source="cycle.due_date", read_only=True)
    member_name = serializers.CharField(source="membership.user.full_name", read_only=True)

    class Meta:
        model = Obligation
        fields = [
            "id", "cycle", "cycle_number", "due_date", "membership", "member_name",
            "amount", "status", "fee_applied", "paid_at", "extension_days", "dispute_open",
        ]
        read_only_fields = fields


class NominateGuarantorSerializer(serializers.Serializer):
    phone = serializers.RegexField(r"^\+251[79]\d{8}$")


class RespondGuarantorSerializer(serializers.Serializer):
    accept = serializers.BooleanField()


class GuarantorSerializer(serializers.ModelSerializer):
    guarantor_name = serializers.CharField(source="guarantor_user.full_name", read_only=True)
    guaranteed_name = serializers.CharField(source="guaranteed_membership.user.full_name", read_only=True)

    class Meta:
        model = Guarantor
        fields = [
            "id", "group", "guaranteed_membership", "guaranteed_name",
            "guarantor_user", "guarantor_name", "status", "max_liability", "accepted_at", "created_at",
        ]
        read_only_fields = fields
