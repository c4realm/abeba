from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cycles.models import Cycle, Obligation
from services import groups as group_service
from services import guarantors as guarantor_service

from .models import Group, Guarantor, Membership
from .serializers import (
    AcceptTermsSerializer,
    ApproveMemberSerializer,
    CycleSerializer,
    GroupCreateSerializer,
    GroupSerializer,
    GroupTermsSerializer,
    GuarantorSerializer,
    JoinGroupSerializer,
    MembershipSerializer,
    NominateGuarantorSerializer,
    ObligationSerializer,
    RespondGuarantorSerializer,
    StartGroupSerializer,
)

ACTIVE_MEMBERSHIP = [Membership.Status.PENDING, Membership.Status.APPROVED, Membership.Status.ACTIVE]
CONFIRMED_MEMBERSHIP = [Membership.Status.APPROVED, Membership.Status.ACTIVE]


def groups_visible_to(user):
    """The ONLY groups this user may see. Filtering here means other people's groups simply do not exist
    for them (a 404), which blocks 'insecure direct object reference' attacks."""
    return Group.objects.filter(memberships__user=user, memberships__status__in=ACTIVE_MEMBERSHIP).distinct()


def _raise_for_violation(err: group_service.RuleViolation):
    if err.code in ("restricted", "forbidden"):
        raise PermissionDenied(err.message) from err
    if err.code == "not_found":
        raise NotFound(err.message) from err
    raise ValidationError({"detail": err.message}) from err


class GroupListCreate(generics.ListCreateAPIView):
    serializer_class = GroupSerializer

    def get_queryset(self):
        return groups_visible_to(self.request.user).order_by("-created_at")

    def create(self, request, *args, **kwargs):
        incoming = GroupCreateSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            group = group_service.create_group(request.user, **incoming.validated_data)
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(GroupSerializer(group, context={"request": request}).data, status=status.HTTP_201_CREATED)


class GroupDetail(generics.RetrieveAPIView):
    serializer_class = GroupSerializer

    def get_queryset(self):
        return groups_visible_to(self.request.user)


class JoinGroup(APIView):
    def post(self, request):
        incoming = JoinGroupSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            membership = group_service.join_group(request.user, **incoming.validated_data)
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(MembershipSerializer(membership).data, status=status.HTTP_201_CREATED)


class OpenRecruiting(APIView):
    def post(self, request, pk):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        try:
            group = group_service.open_recruiting(group, request.user)
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(GroupSerializer(group, context={"request": request}).data)


class GroupMembers(generics.ListAPIView):
    serializer_class = MembershipSerializer

    def get_queryset(self):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=self.request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=self.kwargs["pk"],
        )
        qs = group.memberships.select_related("user").exclude(status=Membership.Status.REMOVED)
        if group.organizer_id != self.request.user.id:
            qs = qs.filter(status__in=CONFIRMED_MEMBERSHIP)
        return qs.order_by("slot", "id")


class ApproveMember(APIView):
    def post(self, request, pk, membership_id):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        incoming = ApproveMemberSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            membership = group_service.approve_member(
                group, request.user, membership_id, **incoming.validated_data
            )
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(MembershipSerializer(membership).data)


class RemoveMember(APIView):
    def post(self, request, pk, membership_id):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        try:
            membership = group_service.remove_member(group, request.user, membership_id)
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(MembershipSerializer(membership).data)


class GroupTermsDetail(APIView):
    def get(self, request, pk):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        terms = group.terms.order_by("-version").first()
        if not terms:
            raise NotFound("Terms not found.")
        return Response(GroupTermsSerializer(terms).data)


class AcceptTerms(APIView):
    def post(self, request, pk):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        incoming = AcceptTermsSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            membership = group_service.accept_terms(group, request.user, incoming.validated_data["terms_hash"])
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(MembershipSerializer(membership).data)


class LockGroup(APIView):
    def post(self, request, pk):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        try:
            group = group_service.lock_group(group, request.user)
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(GroupSerializer(group, context={"request": request}).data)


class StartGroup(APIView):
    def post(self, request, pk):
        group = get_object_or_404(groups_visible_to(request.user), pk=pk)
        incoming = StartGroupSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            group = group_service.start_group(
                group, request.user, first_due_date=incoming.validated_data.get("start_date")
            )
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(GroupSerializer(group, context={"request": request}).data)


class GroupCycles(generics.ListAPIView):
    serializer_class = CycleSerializer

    def get_queryset(self):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=self.request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=self.kwargs["pk"],
        )
        return Cycle.objects.filter(group=group).select_related("recipient__user").order_by("number")


class GroupObligations(generics.ListAPIView):
    serializer_class = ObligationSerializer

    def get_queryset(self):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=self.request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=self.kwargs["pk"],
        )
        qs = Obligation.objects.filter(cycle__group=group).select_related("cycle", "membership__user")
        if group.organizer_id != self.request.user.id:
            qs = qs.filter(membership__user=self.request.user)
        return qs.order_by("cycle__number", "membership__slot")


class GroupGuarantors(APIView):
    def get(self, request, pk):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=pk,
        )
        qs = Guarantor.objects.filter(group=group).select_related(
            "guarantor_user", "guaranteed_membership__user"
        )
        if group.organizer_id != request.user.id:
            qs = qs.filter(guaranteed_membership__user=request.user) | qs.filter(guarantor_user=request.user)
        return Response(GuarantorSerializer(qs.distinct().order_by("-created_at"), many=True).data)

    def post(self, request, pk):
        group = get_object_or_404(
            Group.objects.filter(memberships__user=request.user, memberships__status__in=CONFIRMED_MEMBERSHIP),
            pk=pk,
        )
        incoming = NominateGuarantorSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            g = guarantor_service.nominate_guarantor(group, request.user, incoming.validated_data["phone"])
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(GuarantorSerializer(g).data, status=status.HTTP_201_CREATED)


class RespondGuarantor(APIView):
    def post(self, request, guarantor_id):
        incoming = RespondGuarantorSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        try:
            g = guarantor_service.respond_guarantor(
                guarantor_id, request.user, accept=incoming.validated_data["accept"]
            )
        except group_service.RuleViolation as err:
            _raise_for_violation(err)
        return Response(GuarantorSerializer(g).data)
