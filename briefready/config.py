"""Environment-driven configuration helpers for BriefReady.

Kept free of Django settings access so every rule can be unit tested with a
plain ``dict`` standing in for ``os.environ``. Error messages name variables
but never echo their values, so secrets cannot leak into logs or error pages.
"""

import re

from django.core.exceptions import ImproperlyConfigured

DEV_SECRET_KEY = "django-insecure-dev-only-key-never-use-in-production"
LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]", "testserver"]

_TRUE = {"1", "true", "yes", "on"}
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_HOST_RE = re.compile(rf"^\.?{_LABEL}(?:\.{_LABEL})*$")
_SCHEME_RE = re.compile(r"^([a-z][a-z0-9+.\-]*)://(.*)$", re.I)


def env_flag(env, name, default=False):
    value = env.get(name)
    if value is None or not str(value).strip():
        return default
    return str(value).strip().lower() in _TRUE


def split_list(value):
    """Split on commas and whitespace; ignore empty items."""
    return [p for p in re.split(r"[,\s]+", (value or "").strip()) if p]


def _unquote(value):
    return str(value).strip().strip("'\"").strip()


# ---------------------------------------------------------------- environment


def is_production(env):
    """True on Vercel (production or preview), Render, or when DJANGO_ENV=production.

    ``DJANGO_ENV=development`` forces local behaviour. ``vercel dev`` sets
    VERCEL_ENV=development, so it counts as local.
    """
    mode = env.get("DJANGO_ENV", "").strip().lower()
    if mode in ("production", "prod"):
        return True
    if mode in ("development", "dev", "local"):
        return False
    if env.get("VERCEL_ENV", "").strip().lower() in ("production", "preview"):
        return True
    if env.get("VERCEL", "").strip() == "1" and env.get("VERCEL_ENV", "").strip().lower() != "development":
        return True
    if env.get("RENDER", "").strip().lower() == "true":
        return True
    # Vercel functions run on a Lambda-style runtime. This catches a deployment whose
    # system environment variables were switched off in the project settings.
    if env.get("AWS_LAMBDA_FUNCTION_NAME") or env.get("LAMBDA_TASK_ROOT"):
        return True
    return False


# ---------------------------------------------------------------- secret key


def get_secret_key(env, production):
    key = env.get("DJANGO_SECRET_KEY", "").strip()
    if not production:
        return key or DEV_SECRET_KEY
    if not key:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY is required in production. Generate one with "
            "`python -c \"import secrets; print(secrets.token_urlsafe(64))\"` and add it to the "
            "environment variables of every environment that serves traffic (Vercel: Production and Preview)."
        )
    if key == DEV_SECRET_KEY or key.startswith("django-insecure-"):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY is set to a development-only value. Generate a new random key for production."
        )
    return key


# ---------------------------------------------------------------- hosts


def normalize_host(raw):
    """Return a bare, lowercase hostname, or None if the value is not a valid host.

    Accepts what people actually paste: ``https://App.vercel.app/``,
    ``app.vercel.app:443``, quoted values, and the Django suffix form ``.vercel.app``.
    """
    if raw is None:
        return None
    value = _unquote(raw).lower()
    if not value:
        return None
    value = _SCHEME_RE.sub(r"\2", value)
    value = re.split(r"[/?#]", value, maxsplit=1)[0]
    if value.startswith("["):  # IPv6 literal
        match = re.match(r"^\[[0-9a-f:.]+\]", value)
        return match.group(0) if match else None
    value = re.sub(r":\d+$", "", value).rstrip(".")
    if value == "*":
        return "*"
    return value if _HOST_RE.match(value) else None


def platform_hosts(env):
    """Hostnames the hosting platform tells us about (no scheme)."""
    names = ("VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL", "VERCEL_URL", "RENDER_EXTERNAL_HOSTNAME")
    found = []
    for name in names:
        host = normalize_host(env.get(name))
        if host and host != "*" and host not in found:
            found.append(host)
    return found


def build_allowed_hosts(env, production):
    hosts = []

    def add(host):
        if host and host not in hosts:
            hosts.append(host)

    for raw in split_list(env.get("DJANGO_ALLOWED_HOSTS", "")):
        host = normalize_host(raw)
        if host == "*":
            if production:
                raise ImproperlyConfigured(
                    "DJANGO_ALLOWED_HOSTS must not contain '*' in production. List the exact hostnames, "
                    "or set DJANGO_ALLOW_VERCEL_APP_HOSTS=1 to accept every *.vercel.app name (see README)."
                )
            add("*")
        else:
            add(host)  # invalid entries are dropped

    for host in platform_hosts(env):
        add(host)

    if env_flag(env, "DJANGO_ALLOW_VERCEL_APP_HOSTS"):
        add(".vercel.app")

    if not production:
        for host in LOCAL_HOSTS:
            add(host)
    elif not hosts:
        raise ImproperlyConfigured(
            "No allowed hosts are configured for production. Set DJANGO_ALLOWED_HOSTS to your domain "
            "(for example my-app.vercel.app), or enable system environment variables in the Vercel project "
            "so VERCEL_URL and VERCEL_PROJECT_PRODUCTION_URL are available."
        )
    return hosts


# ---------------------------------------------------------------- CSRF origins


def normalize_origin(raw):
    """Return ``scheme://host[:port]`` (``https`` if no scheme was given), or None.

    ``https://*.example.com`` is kept as Django's wildcard form.
    """
    value = _unquote(raw or "").lower()
    if not value:
        return None
    match = _SCHEME_RE.match(value)
    scheme, rest = (match.group(1), match.group(2)) if match else ("https", value)
    if scheme not in ("http", "https"):
        return None
    rest = re.split(r"[/?#]", rest, maxsplit=1)[0]
    port = ""
    port_match = re.search(r":(\d+)$", rest)
    if port_match:
        port = port_match.group(0)
        rest = rest[: port_match.start()]
    wildcard = rest.startswith("*.")
    host = rest[2:] if wildcard else rest
    host = host.rstrip(".")
    if not _HOST_RE.match(host) or host.startswith("."):
        return None
    return f"{scheme}://{'*.' if wildcard else ''}{host}{port}"


def build_csrf_origins(env):
    """Explicit DJANGO_CSRF_TRUSTED_ORIGINS plus the platform's own exact hostnames.

    Deliberately NOT derived from DJANGO_ALLOWED_HOSTS: those are hostnames, these are
    origins, and the .vercel.app suffix is never trusted for CSRF.
    """
    origins = []
    for raw in split_list(env.get("DJANGO_CSRF_TRUSTED_ORIGINS", "")):
        origin = normalize_origin(raw)
        if origin and origin not in origins:
            origins.append(origin)
    for host in platform_hosts(env):
        origin = f"https://{host}"
        if origin not in origins:
            origins.append(origin)
    return origins


# ---------------------------------------------------------------- database


def clean_database_url(raw):
    """Accept the string as Neon shows it, including a pasted ``psql '...'`` wrapper."""
    value = (raw or "").strip()
    if value.lower().startswith("psql "):
        value = value[5:]
    return _unquote(value)


def _is_local_host(host):
    return host in ("", "localhost", "127.0.0.1", "::1") or host.startswith("/")


def get_database(env, production, base_dir):
    raw = clean_database_url(env.get("DATABASE_URL") or env.get("POSTGRES_URL") or "")
    if not raw:
        if production:
            raise ImproperlyConfigured(
                "DATABASE_URL is required in production (the Neon PostgreSQL connection string). "
                "Production never falls back to SQLite because serverless storage is not persistent."
            )
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": base_dir / "db.sqlite3"}

    import dj_database_url

    try:
        max_age = int(env.get("DJANGO_DB_CONN_MAX_AGE", "60"))
    except ValueError:
        max_age = 60
    try:
        config = dj_database_url.parse(raw, conn_max_age=max_age, conn_health_checks=True)
    except Exception:
        # Never echo the URL: it contains the database password.
        raise ImproperlyConfigured(
            "DATABASE_URL could not be parsed. It should look like "
            "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
        ) from None

    if "sqlite" in config["ENGINE"]:
        if production:
            raise ImproperlyConfigured("SQLite is not supported in production. Use the Neon PostgreSQL DATABASE_URL.")
        return config
    if "postgresql" not in config["ENGINE"]:
        raise ImproperlyConfigured("DATABASE_URL must be a PostgreSQL (or, locally, SQLite) URL.")

    options = config.setdefault("OPTIONS", {})
    if production and not _is_local_host(config.get("HOST", "")) and "sslmode" not in options:
        options["sslmode"] = "require"
    # Neon's pooled endpoint (pgbouncer, transaction mode) does not support server-side cursors.
    config["DISABLE_SERVER_SIDE_CURSORS"] = True
    return config
