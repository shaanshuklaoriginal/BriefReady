"""Tests for production configuration: hosts, CSRF origins, secrets, debug and database.

Pure rules are tested directly against ``briefready.config`` with a dict standing in for the
environment. The "real settings module" tests start a fresh interpreter with a controlled
environment, because Django settings are read once at import time.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from . import config

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET = "x" * 12 + "unit-test-secret-key-not-used-anywhere-else-" + "y" * 20
NEON_URL = "postgresql://appuser:s3cr3tPassw0rd@ep-cool-name-123456-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"

VERCEL_PROD = {
    "VERCEL": "1",
    "VERCEL_ENV": "production",
    "VERCEL_URL": "brief-ready-abc123-shaan.vercel.app",
    "VERCEL_BRANCH_URL": "brief-ready-git-main-shaan.vercel.app",
    "VERCEL_PROJECT_PRODUCTION_URL": "brief-ready-mocha.vercel.app",
    "DJANGO_SECRET_KEY": SECRET,
    "DATABASE_URL": NEON_URL,
}


def run_settings(extra_env, code="print('ok')"):
    """Import briefready.settings in a clean interpreter. Returns (returncode, stdout, stderr)."""
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "SYSTEMROOT", "LANG", "LC_ALL")}
    env["DJANGO_SETTINGS_MODULE"] = "briefready.settings"
    env.update(extra_env)
    script = f"import sys; sys.path.insert(0, {str(BASE_DIR)!r}); from django.conf import settings; {code}"
    proc = subprocess.run([sys.executable, "-I", "-c", script], env=env, capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout, proc.stderr


class HostParsingTests(SimpleTestCase):
    def test_normalizes_common_pasted_forms(self):
        cases = {
            "https://Brief-Ready.vercel.app/": "brief-ready.vercel.app",
            "  brief-ready.vercel.app  ": "brief-ready.vercel.app",
            "'brief-ready.vercel.app'": "brief-ready.vercel.app",
            "brief-ready.vercel.app:443": "brief-ready.vercel.app",
            "http://localhost:8000/path?q=1": "localhost",
            ".vercel.app": ".vercel.app",
            "[::1]": "[::1]",
        }
        for raw, expected in cases.items():
            self.assertEqual(config.normalize_host(raw), expected, raw)

    def test_rejects_garbage(self):
        for raw in ("", "   ", None, "bad host", "evil.com\\@x", "a..b", "exa mple.com", "-bad.com", "http://", "ex_ample.com"):
            self.assertIsNone(config.normalize_host(raw), raw)

    def test_csv_with_spaces_scheme_and_empty_items(self):
        env = {"DJANGO_ALLOWED_HOSTS": " https://a.example.com/ , b.example.com,, c.example.com:8443 ,"}
        hosts = config.build_allowed_hosts(env, production=True)
        self.assertEqual(hosts, ["a.example.com", "b.example.com", "c.example.com"])

    def test_vercel_production_host_is_allowed_automatically(self):
        hosts = config.build_allowed_hosts(VERCEL_PROD, production=True)
        for expected in (
            "brief-ready-mocha.vercel.app",
            "brief-ready-git-main-shaan.vercel.app",
            "brief-ready-abc123-shaan.vercel.app",
        ):
            self.assertIn(expected, hosts)
        self.assertNotIn(".vercel.app", hosts)
        self.assertNotIn("*", hosts)
        self.assertNotIn("localhost", hosts)

    def test_vercel_preview_host_is_allowed_automatically(self):
        env = dict(VERCEL_PROD, VERCEL_ENV="preview", VERCEL_URL="brief-ready-pr7-shaan.vercel.app")
        env.pop("VERCEL_PROJECT_PRODUCTION_URL")
        hosts = config.build_allowed_hosts(env, production=True)
        self.assertIn("brief-ready-pr7-shaan.vercel.app", hosts)

    def test_wildcard_rejected_in_production_and_suffix_is_opt_in(self):
        with self.assertRaises(ImproperlyConfigured):
            config.build_allowed_hosts({"DJANGO_ALLOWED_HOSTS": "*"}, production=True)
        hosts = config.build_allowed_hosts({"DJANGO_ALLOWED_HOSTS": "x.example.com"}, production=True)
        self.assertNotIn(".vercel.app", hosts)
        opted_in = config.build_allowed_hosts(
            {"DJANGO_ALLOWED_HOSTS": "x.example.com", "DJANGO_ALLOW_VERCEL_APP_HOSTS": "1"}, production=True
        )
        self.assertIn(".vercel.app", opted_in)

    def test_production_without_any_host_fails_clearly(self):
        with self.assertRaises(ImproperlyConfigured) as ctx:
            config.build_allowed_hosts({}, production=True)
        self.assertIn("DJANGO_ALLOWED_HOSTS", str(ctx.exception))

    def test_local_development_hosts(self):
        hosts = config.build_allowed_hosts({}, production=False)
        for expected in ("localhost", "127.0.0.1", "testserver"):
            self.assertIn(expected, hosts)


class HostEnforcementTests(TestCase):
    """Run real requests through Django's host validation using the computed host list."""

    def _client_for(self, env):
        return override_settings(
            ALLOWED_HOSTS=config.build_allowed_hosts(env, production=True), SECURE_SSL_REDIRECT=False
        )

    def test_valid_vercel_production_host_returns_200(self):
        with self._client_for(VERCEL_PROD):
            response = Client(HTTP_HOST="brief-ready-mocha.vercel.app").get("/")
        self.assertEqual(response.status_code, 200)

    def test_valid_vercel_preview_and_deployment_hosts_return_200(self):
        with self._client_for(VERCEL_PROD):
            for host in ("brief-ready-git-main-shaan.vercel.app", "brief-ready-abc123-shaan.vercel.app"):
                self.assertEqual(Client(HTTP_HOST=host).get("/").status_code, 200, host)

    def test_invalid_host_is_rejected_with_400(self):
        with self._client_for(VERCEL_PROD):
            for host in ("evil.example.com", "someone-elses-app.vercel.app", "brief-ready-mocha.vercel.app.evil.com"):
                self.assertEqual(Client(HTTP_HOST=host).get("/").status_code, 400, host)

    def test_explicit_hosts_variable_with_scheme_and_slash_works(self):
        env = {"DJANGO_ALLOWED_HOSTS": "https://brief-ready-mocha.vercel.app/, www.example.com"}
        with self._client_for(env):
            self.assertEqual(Client(HTTP_HOST="brief-ready-mocha.vercel.app").get("/").status_code, 200)
            self.assertEqual(Client(HTTP_HOST="www.example.com").get("/").status_code, 200)
            self.assertEqual(Client(HTTP_HOST="evil.example.com").get("/").status_code, 400)

    def test_vercel_suffix_applies_only_when_opted_in(self):
        env = dict(VERCEL_PROD, DJANGO_ALLOW_VERCEL_APP_HOSTS="1")
        with self._client_for(env):
            self.assertEqual(Client(HTTP_HOST="any-other-name.vercel.app").get("/").status_code, 200)
            self.assertEqual(Client(HTTP_HOST="example.com").get("/").status_code, 400)


class CsrfOriginTests(SimpleTestCase):
    def test_origins_have_scheme_and_are_not_hosts(self):
        origins = config.build_csrf_origins(VERCEL_PROD)
        self.assertIn("https://brief-ready-mocha.vercel.app", origins)
        for origin in origins:
            self.assertTrue(origin.startswith("https://"), origin)
        self.assertNotIn("https://.vercel.app", origins)
        self.assertFalse(any("*" in o for o in origins))

    def test_explicit_origins_are_normalised(self):
        env = {"DJANGO_CSRF_TRUSTED_ORIGINS": "https://Example.com/, www.example.org ,http://localhost:8000, ftp://bad.example.com,,"}
        self.assertEqual(
            config.build_csrf_origins(env),
            ["https://example.com", "https://www.example.org", "http://localhost:8000"],
        )

    def test_wildcard_origin_kept_in_django_form(self):
        self.assertEqual(config.normalize_origin("https://*.example.com"), "https://*.example.com")
        self.assertIsNone(config.normalize_origin("https://*"))

    def test_hosts_variable_is_never_used_as_origins(self):
        self.assertEqual(config.build_csrf_origins({"DJANGO_ALLOWED_HOSTS": "a.example.com,.vercel.app"}), [])


class CsrfRequestTests(TestCase):
    """POSTs with CSRF protection ON, the way a browser on Vercel (HTTPS behind a proxy) sends them."""

    HOST = "brief-ready-mocha.vercel.app"

    def _post(self, client, origin, token_header=True):
        client.get("/", secure=True, HTTP_HOST=self.HOST)
        token = client.cookies["csrftoken"].value
        extra = {"HTTP_HOST": self.HOST, "HTTP_ORIGIN": origin}
        if token_header:
            extra["HTTP_X_CSRFTOKEN"] = token
        return client.post(
            reverse("reviewer:save"),
            json.dumps({"text": "Build a modern website quickly", "brief": "b", "checklist": "c", "questions": "q"}),
            content_type="application/json",
            secure=True,
            **extra,
        )

    def _settings(self):
        return override_settings(
            ALLOWED_HOSTS=config.build_allowed_hosts(VERCEL_PROD, production=True),
            CSRF_TRUSTED_ORIGINS=config.build_csrf_origins(VERCEL_PROD),
            SECURE_SSL_REDIRECT=False,
        )

    def test_same_site_post_with_token_succeeds(self):
        with self._settings():
            response = self._post(Client(enforce_csrf_checks=True), "https://" + self.HOST)
        self.assertEqual(response.status_code, 200)

    def test_post_without_token_is_forbidden(self):
        with self._settings():
            response = self._post(Client(enforce_csrf_checks=True), "https://" + self.HOST, token_header=False)
        self.assertEqual(response.status_code, 403)

    def test_foreign_origin_is_forbidden_even_with_valid_token(self):
        with self._settings():
            response = self._post(Client(enforce_csrf_checks=True), "https://evil.example.com")
        self.assertEqual(response.status_code, 403)

    def test_trusted_origins_decide_cross_alias_posts(self):
        """A page on one Vercel alias posting to another alias is cross-origin: only trusted origins pass."""
        other_alias = "https://brief-ready-git-main-shaan.vercel.app"
        with self._settings():
            allowed = self._post(Client(enforce_csrf_checks=True), other_alias)
        self.assertEqual(allowed.status_code, 200)
        with override_settings(
            ALLOWED_HOSTS=config.build_allowed_hosts(VERCEL_PROD, production=True),
            CSRF_TRUSTED_ORIGINS=[],
            SECURE_SSL_REDIRECT=False,
        ):
            denied = self._post(Client(enforce_csrf_checks=True), other_alias)
        self.assertEqual(denied.status_code, 403)

    def test_same_origin_behind_proxy_uses_forwarded_proto(self):
        """Vercel terminates TLS: Django sees http plus X-Forwarded-Proto: https and must treat it as secure."""
        client = Client(enforce_csrf_checks=True)
        with override_settings(
            ALLOWED_HOSTS=[self.HOST],
            CSRF_TRUSTED_ORIGINS=[],
            SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
            SECURE_SSL_REDIRECT=True,
        ):
            page = client.get("/", HTTP_HOST=self.HOST, HTTP_X_FORWARDED_PROTO="https")
            self.assertEqual(page.status_code, 200)  # no redirect loop
            response = client.post(
                reverse("reviewer:review"),
                {"request_text": "Build a modern website quickly", "csrfmiddlewaretoken": client.cookies["csrftoken"].value},
                HTTP_HOST=self.HOST,
                HTTP_ORIGIN="https://" + self.HOST,
                HTTP_X_FORWARDED_PROTO="https",
            )
        self.assertEqual(response.status_code, 200)

    def test_form_post_with_hidden_token_succeeds(self):
        with self._settings():
            client = Client(enforce_csrf_checks=True)
            client.get("/", secure=True, HTTP_HOST=self.HOST)
            response = client.post(
                reverse("reviewer:review"),
                {"request_text": "Build a modern website quickly", "csrfmiddlewaretoken": client.cookies["csrftoken"].value},
                secure=True,
                HTTP_HOST=self.HOST,
                HTTP_ORIGIN="https://" + self.HOST,
            )
        self.assertEqual(response.status_code, 200)


class SecretKeyTests(SimpleTestCase):
    def test_missing_secret_fails_in_production_without_fallback(self):
        with self.assertRaises(ImproperlyConfigured) as ctx:
            config.get_secret_key({}, production=True)
        self.assertIn("DJANGO_SECRET_KEY", str(ctx.exception))

    def test_blank_and_dev_secret_rejected_in_production(self):
        for value in ("", "   ", config.DEV_SECRET_KEY, "django-insecure-abc"):
            with self.assertRaises(ImproperlyConfigured, msg=repr(value)):
                config.get_secret_key({"DJANGO_SECRET_KEY": value}, production=True)

    def test_real_secret_used_and_dev_fallback_only_locally(self):
        self.assertEqual(config.get_secret_key({"DJANGO_SECRET_KEY": SECRET}, production=True), SECRET)
        self.assertEqual(config.get_secret_key({}, production=False), config.DEV_SECRET_KEY)

    def test_error_message_never_contains_the_secret(self):
        try:
            config.get_secret_key({"DJANGO_SECRET_KEY": "django-insecure-leakcheck"}, production=True)
        except ImproperlyConfigured as exc:
            self.assertNotIn("leakcheck", str(exc))


class EnvironmentDetectionTests(SimpleTestCase):
    def test_detection(self):
        self.assertTrue(config.is_production({"VERCEL_ENV": "production"}))
        self.assertTrue(config.is_production({"VERCEL_ENV": "preview"}))
        self.assertTrue(config.is_production({"VERCEL": "1"}))
        self.assertTrue(config.is_production({"DJANGO_ENV": "production"}))
        self.assertTrue(config.is_production({"RENDER": "true"}))
        self.assertFalse(config.is_production({}))
        self.assertFalse(config.is_production({"VERCEL": "1", "VERCEL_ENV": "development"}))  # vercel dev
        self.assertFalse(config.is_production({"VERCEL_ENV": "production", "DJANGO_ENV": "development"}))


class DatabaseConfigTests(SimpleTestCase):
    def test_local_uses_sqlite_without_database_url(self):
        db = config.get_database({}, production=False, base_dir=BASE_DIR)
        self.assertEqual(db["ENGINE"], "django.db.backends.sqlite3")
        self.assertEqual(Path(db["NAME"]), BASE_DIR / "db.sqlite3")

    def test_production_requires_database_url(self):
        for env in ({}, {"DATABASE_URL": ""}, {"DATABASE_URL": "   "}):
            with self.assertRaises(ImproperlyConfigured) as ctx:
                config.get_database(env, production=True, base_dir=BASE_DIR)
            self.assertIn("DATABASE_URL", str(ctx.exception))

    def test_production_rejects_sqlite_url(self):
        with self.assertRaises(ImproperlyConfigured):
            config.get_database({"DATABASE_URL": "sqlite:///db.sqlite3"}, production=True, base_dir=BASE_DIR)

    def test_neon_postgres_configuration(self):
        db = config.get_database({"DATABASE_URL": NEON_URL}, production=True, base_dir=BASE_DIR)
        self.assertIn("postgresql", db["ENGINE"])
        self.assertEqual(db["HOST"], "ep-cool-name-123456-pooler.us-east-2.aws.neon.tech")
        self.assertEqual(db["NAME"], "neondb")
        self.assertEqual(db["USER"], "appuser")
        self.assertEqual(db["PASSWORD"], "s3cr3tPassw0rd")
        self.assertEqual(db["OPTIONS"]["sslmode"], "require")
        self.assertTrue(db["DISABLE_SERVER_SIDE_CURSORS"])
        self.assertTrue(db["CONN_HEALTH_CHECKS"])
        self.assertEqual(db["CONN_MAX_AGE"], 60)

    def test_ssl_is_forced_when_url_omits_it(self):
        url = "postgresql://u:p@ep-x-pooler.eu-central-1.aws.neon.tech/neondb"
        db = config.get_database({"DATABASE_URL": url}, production=True, base_dir=BASE_DIR)
        self.assertEqual(db["OPTIONS"]["sslmode"], "require")

    def test_pasted_psql_wrapper_and_quotes_are_cleaned(self):
        db = config.get_database({"DATABASE_URL": f"psql '{NEON_URL}'"}, production=True, base_dir=BASE_DIR)
        self.assertEqual(db["NAME"], "neondb")
        db = config.get_database({"DATABASE_URL": f'"{NEON_URL}"'}, production=True, base_dir=BASE_DIR)
        self.assertEqual(db["NAME"], "neondb")

    def test_error_never_echoes_the_password(self):
        try:
            config.get_database({"DATABASE_URL": "postgresql://u:topsecret@host:notaport/db"}, production=True, base_dir=BASE_DIR)
        except ImproperlyConfigured as exc:
            self.assertNotIn("topsecret", str(exc))
        else:
            self.fail("an unparseable URL must raise ImproperlyConfigured")


class RealSettingsModuleTests(SimpleTestCase):
    """Import the actual settings module in a clean interpreter with a controlled environment."""

    def test_local_defaults(self):
        code = "print(settings.DEBUG, settings.DATABASES['default']['ENGINE'], settings.SECRET_KEY == %r)" % config.DEV_SECRET_KEY
        rc, out, err = run_settings({}, code)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.split(), ["True", "django.db.backends.sqlite3", "True"])

    def test_vercel_production_environment_builds_correct_settings(self):
        code = (
            "import json; d = settings.DATABASES['default']; "
            "print(json.dumps({'debug': settings.DEBUG, 'hosts': settings.ALLOWED_HOSTS, 'csrf': settings.CSRF_TRUSTED_ORIGINS, "
            "'engine': d['ENGINE'], 'ssl': d['OPTIONS']['sslmode'], 'redirect': settings.SECURE_SSL_REDIRECT, "
            "'cookie_secure': settings.SESSION_COOKIE_SECURE, 'csrf_cookie_secure': settings.CSRF_COOKIE_SECURE, "
            "'proxy': settings.SECURE_PROXY_SSL_HEADER, 'static_root': str(settings.STATIC_ROOT), "
            "'storage': settings.STORAGES['staticfiles']['BACKEND'], 'hsts': settings.SECURE_HSTS_SECONDS}))"
        )
        rc, out, err = run_settings(VERCEL_PROD, code)
        self.assertEqual(rc, 0, err)
        data = json.loads(out)
        self.assertFalse(data["debug"])
        self.assertIn("brief-ready-mocha.vercel.app", data["hosts"])
        self.assertIn("https://brief-ready-mocha.vercel.app", data["csrf"])
        self.assertIn("postgresql", data["engine"])
        self.assertEqual(data["ssl"], "require")
        self.assertTrue(data["redirect"] and data["cookie_secure"] and data["csrf_cookie_secure"])
        self.assertEqual(data["proxy"], ["HTTP_X_FORWARDED_PROTO", "https"])
        self.assertTrue(data["static_root"].endswith("staticfiles"))
        self.assertEqual(data["storage"], "django.contrib.staticfiles.storage.StaticFilesStorage")
        self.assertGreater(data["hsts"], 0)

    def test_debug_stays_off_in_production_even_if_requested(self):
        rc, out, err = run_settings(dict(VERCEL_PROD, DJANGO_DEBUG="1"), "print(settings.DEBUG)")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "False")

    def test_production_without_secret_key_refuses_to_start(self):
        env = {k: v for k, v in VERCEL_PROD.items() if k != "DJANGO_SECRET_KEY"}
        rc, out, err = run_settings(env, "print(settings.SECRET_KEY)")
        self.assertNotEqual(rc, 0)
        self.assertIn("DJANGO_SECRET_KEY is required", err)
        self.assertNotIn(config.DEV_SECRET_KEY, out + err)

    def test_production_without_database_url_refuses_to_start(self):
        env = {k: v for k, v in VERCEL_PROD.items() if k != "DATABASE_URL"}
        rc, out, err = run_settings(env, "print(settings.DATABASES)")
        self.assertNotEqual(rc, 0)
        self.assertIn("DATABASE_URL is required", err)

    def test_secrets_never_appear_in_error_output(self):
        env = dict(VERCEL_PROD, DATABASE_URL="postgresql://u:topsecret@host:notaport/db")
        rc, out, err = run_settings(env, "print(settings.DATABASES)")
        self.assertNotEqual(rc, 0)
        self.assertNotIn("topsecret", out + err)
        self.assertNotIn(SECRET, out + err)

    def test_vercel_production_url_via_explicit_hosts_only(self):
        env = {
            "VERCEL": "1",
            "VERCEL_ENV": "production",
            "DJANGO_ALLOWED_HOSTS": "https://brief-ready-mocha.vercel.app/",
            "DJANGO_SECRET_KEY": SECRET,
            "DATABASE_URL": NEON_URL,
        }
        rc, out, err = run_settings(env, "print(settings.ALLOWED_HOSTS)")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "['brief-ready-mocha.vercel.app']")


class MigrationStateTests(TestCase):
    def test_models_and_migrations_are_in_sync(self):
        """No pending model changes: a Django 5.2 vs 6.x difference must never create a second migration."""
        call_command("makemigrations", "--check", "--dry-run", verbosity=0)

    def test_primary_keys_are_big_auto_fields(self):
        from reviewer.models import Brief

        self.assertEqual(Brief._meta.pk.get_internal_type(), "BigAutoField")
