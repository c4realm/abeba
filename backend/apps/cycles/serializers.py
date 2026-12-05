from rest_framework import serializers

from .models import Dispute, Notice


class NoticeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notice
        fields = ["id", "group", "obligation", "kind", "title", "body", "read_at", "created_at"]
        read_only_fields = fields


class OpenDisputeSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=500, trim_whitespace=True)


class ResolveDisputeSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["resolved", "rejected"])
    reason = serializers.CharField(min_length=3, max_length=500, trim_whitespace=True)


class HardshipExtensionSerializer(serializers.Serializer):
    days = serializers.IntegerField(min_value=1, max_value=3)


class DisputeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dispute
        fields = [
            "id", "group", "obligation", "opened_by", "reason", "status",
            "resolution_note", "resolved_by", "resolved_at", "created_at",
        ]
        read_only_fields = fields
