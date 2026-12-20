import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.contrib import admin
from django.test import RequestFactory

from apps.accounts.models import User
from apps.audit.models import AuditEvent, SecurityEvent
from apps.groups.models import GroupTerms
from apps.money.models import LedgerEntry, Payment, Payout, ShortfallCover

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _run_with_env(extra_env: dict[str, str], code: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, **extra_env}
    return subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_dev_admin_login_page_accessible(client):
    assert settings.ADMIN_ENABLED is True
    assert "django.contrib.admin" in settings.INSTALLED_APPS
    resp = client.get("/admin/login/")
    assert resp.status_code == 200


def test_non_dev_staging_disables_admin_and_returns_404():
    code = (
        "import django; django.setup(); "
        "import config.settings as cs; "
        "from django.conf import settings; "
        "from django.core.management import call_command; "
        "from django.test import Client; "
        "assert settings.ADMIN_ENABLED is False; "
        "assert 'django.contrib.admin' not in settings.INSTALLED_APPS; "
        "assert 'django.contrib.sessions' not in settings.INSTALLED_APPS; "
        "assert not hasattr(cs, 'TEMPLATES') and settings.TEMPLATES == []; "
        "call_command('check'); "
        "resp = Client().get('/admin/', secure=True, HTTP_HOST='localhost'); "
        "assert resp.status_code == 404, resp.status_code; "
        "print('STAGING_OK')"
    )
    res = _run_with_env(
        {
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "ENVIRONMENT": "staging",
            "DEBUG": "0",
            "SECRET_KEY": "staging-secret-key-for-admin-test-32bytes",
        },
        code,
    )
    assert res.returncode == 0, f"stdout={res.stdout}\nstderr={res.stderr}"
    assert "STAGING_OK" in res.stdout


def test_production_with_debug_raises_improperly_configured():
    code = "import config.settings"
    res = _run_with_env(
        {
            "ENVIRONMENT": "production",
            "DEBUG": "1",
            "SECRET_KEY": "prod-secret-key-for-admin-test-32bytes",
        },
        code,
    )
    assert res.returncode != 0
    assert "ImproperlyConfigured" in res.stderr


def test_sensitive_models_are_read_only_in_admin(db):
    superuser = User.objects.create_superuser("+251911000099", "Str0ng-admin-1234")
    req = RequestFactory().get("/admin/")
    req.user = superuser

    readonly_models = (
        LedgerEntry,
        Payment,
        Payout,
        ShortfallCover,
        AuditEvent,
        SecurityEvent,
        GroupTerms,
    )
    for model in readonly_models:
        model_admin = admin.site._registry[model]
        assert model_admin.has_add_permission(req) is False, model.__name__
        assert model_admin.has_change_permission(req) is False, model.__name__
        assert model_admin.has_delete_permission(req) is False, model.__name__
