from datetime import date

from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import StudentRegistry, User
from apps.cycles.models import Cycle, Obligation
from apps.groups.models import Group, GroupTerms, Membership
from services import audit


def make_verified_user(phone: str, **extra) -> User:
    return User.objects.create_user(
        phone,
        "Str0ng-pass-1234",
        full_name=extra.pop("full_name", "Member"),
        email=extra.pop("email", f"{phone[-4:]}@example.com"),
        email_verified_at=extra.pop("email_verified_at", timezone.now()),
        birth_date=extra.pop("birth_date", date(2000, 1, 1)),
        **extra,
    )


def auth_client(user: User) -> APIClient:
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def test_full_group_lifecycle_to_active_cycles_and_obligations(db):
    org = make_verified_user("+251911100001", full_name="Org")
    u2 = make_verified_user("+251911100002", full_name="M2")
    u3 = make_verified_user("+251911100003", full_name="M3")

    oc = auth_client(org)
    r = oc.post(
        "/api/v1/groups/",
        {"name": "Bloom Circle", "member_count": 3, "contribution": "500.00", "frequency": "monthly"},
        format="json",
    )
    assert r.status_code == 201
    gid = r.data["id"]
    invite_code = r.data["invite_code"]
    digest = r.data["terms_hash"]

    assert oc.post(f"/api/v1/groups/{gid}/open-recruiting/").status_code == 200

    # Non-organizer cannot lock or approve
    r_join2 = auth_client(u2).post(
        "/api/v1/groups/join/", {"invite_code": invite_code, "tier_request": "late"}, format="json"
    )
    assert r_join2.status_code == 201
    m2_id = r_join2.data["id"]
    assert auth_client(u2).post(f"/api/v1/groups/{gid}/members/{m2_id}/approve/", {}, format="json").status_code == 403

    r_join3 = auth_client(u3).post(
        "/api/v1/groups/join/", {"invite_code": invite_code, "tier_request": "early"}, format="json"
    )
    assert r_join3.status_code == 201
    m3_id = r_join3.data["id"]

    # Approve members
    assert oc.post(f"/api/v1/groups/{gid}/members/{m2_id}/approve/", {}, format="json").status_code == 200
    assert oc.post(f"/api/v1/groups/{gid}/members/{m3_id}/approve/", {}, format="json").status_code == 200

    # Cannot lock before all members accept terms
    assert oc.post(f"/api/v1/groups/{gid}/lock/").status_code == 400

    # Wrong terms hash rejected
    assert oc.post(f"/api/v1/groups/{gid}/accept-terms/", {"terms_hash": "0" * 64}, format="json").status_code == 400

    for u in (org, u2, u3):
        assert auth_client(u).post(
            f"/api/v1/groups/{gid}/accept-terms/", {"terms_hash": digest}, format="json"
        ).status_code == 200

    assert oc.post(f"/api/v1/groups/{gid}/lock/").status_code == 200
    terms = GroupTerms.objects.get(group_id=gid, version=1)
    assert terms.frozen_at is not None

    slots = list(Membership.objects.filter(group_id=gid, status="approved").values_list("slot", flat=True))
    assert sorted(slots) == [1, 2, 3]

    r_start = oc.post(f"/api/v1/groups/{gid}/start/", {}, format="json")
    assert r_start.status_code == 200 and r_start.data["status"] == "active"

    assert Cycle.objects.filter(group_id=gid).count() == 3
    assert Cycle.objects.get(group_id=gid, number=1).status == Cycle.Status.OPEN
    assert Obligation.objects.filter(cycle__group_id=gid).count() == 9

    # Visibility: member sees own 3 obligations, organizer sees all 9
    assert len(auth_client(u2).get(f"/api/v1/groups/{gid}/obligations/").data["results"]) == 3
    assert len(oc.get(f"/api/v1/groups/{gid}/obligations/").data["results"]) == 9
    assert audit.verify_chain()[0]


def test_join_enforces_verified_email_age_and_student_registry(db):
    org = make_verified_user("+251911100010", full_name="Org")
    oc = auth_client(org)
    r = oc.post(
        "/api/v1/groups/",
        {
            "name": "Campus Only",
            "member_count": 3,
            "contribution": "200.00",
            "frequency": "weekly",
            "student_only": True,
        },
        format="json",
    )
    gid = r.data["id"]
    code = r.data["invite_code"]
    oc.post(f"/api/v1/groups/{gid}/open-recruiting/")

    unverified = make_verified_user("+251911100011", email_verified_at=None)
    assert auth_client(unverified).post("/api/v1/groups/join/", {"invite_code": code}, format="json").status_code == 400

    minor = make_verified_user("+251911100012", birth_date=date(2015, 1, 1))
    assert auth_client(minor).post("/api/v1/groups/join/", {"invite_code": code}, format="json").status_code == 400

    non_student = make_verified_user("+251911100013")
    assert (
        auth_client(non_student)
        .post("/api/v1/groups/join/", {"invite_code": code, "student_id": "SMU-999"}, format="json")
        .status_code
        == 400
    )

    StudentRegistry.objects.create(
        student_id="SMU-001", full_name="Student One", institution="SMU", enrolled_until=date(2027, 9, 1)
    )
    assert (
        auth_client(non_student)
        .post("/api/v1/groups/join/", {"invite_code": code, "student_id": "SMU-001"}, format="json")
        .status_code
        == 201
    )


def test_remove_member_frees_slot_and_blocks_organizer_removal(db):
    org = make_verified_user("+251911100020", full_name="Org")
    u2 = make_verified_user("+251911100021", full_name="M2")
    oc = auth_client(org)
    gid = oc.post(
        "/api/v1/groups/",
        {"name": "Remove Test", "member_count": 3, "contribution": "100.00", "frequency": "weekly"},
        format="json",
    ).data["id"]
    group = Group.objects.get(pk=gid)
    oc.post(f"/api/v1/groups/{gid}/open-recruiting/")

    m2_id = auth_client(u2).post(
        "/api/v1/groups/join/", {"invite_code": group.invite_code}, format="json"
    ).data["id"]
    oc.post(f"/api/v1/groups/{gid}/members/{m2_id}/approve/", {"slot": 1}, format="json")

    org_membership = Membership.objects.get(group=group, user=org)
    assert oc.post(f"/api/v1/groups/{gid}/members/{org_membership.id}/remove/").status_code == 403

    r_rm = oc.post(f"/api/v1/groups/{gid}/members/{m2_id}/remove/")
    assert r_rm.status_code == 200 and r_rm.data["status"] == "removed" and r_rm.data["slot"] is None
    # Removed user loses group visibility (IDOR -> 404)
    assert auth_client(u2).get(f"/api/v1/groups/{gid}/").status_code == 404
