from rest_framework import serializers

from .models import LedgerEntry, Payment, Payout


class PayObligationSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=["sandbox", "cash"], default="sandbox")
    idempotency_key = serializers.CharField(min_length=4, max_length=120, required=False, allow_blank=True)
    simulate_failure = serializers.BooleanField(required=False, default=False)


class AcknowledgePaymentSerializer(serializers.Serializer):
    approve = serializers.BooleanField(default=True)


class PaymentSerializer(serializers.ModelSerializer):
    member_name = serializers.CharField(source="membership.user.full_name", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "group", "obligation", "membership", "member_name", "method", "amount",
            "status", "reference", "ack_deadline_at", "confirmed_at", "created_at",
        ]
        read_only_fields = fields


class LedgerEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = LedgerEntry
        fields = ["id", "cycle", "membership", "kind", "amount", "created_at"]
        read_only_fields = fields


class PayoutSerializer(serializers.ModelSerializer):
    cycle_number = serializers.IntegerField(source="cycle.number", read_only=True)
    recipient_name = serializers.CharField(source="recipient.user.full_name", read_only=True)

    class Meta:
        model = Payout
        fields = [
            "id", "cycle", "cycle_number", "recipient", "recipient_name",
            "gross", "premium", "holdback", "setoff", "net", "status",
            "receipt_no", "paid_at", "acknowledged_at",
        ]
        read_only_fields = fields
