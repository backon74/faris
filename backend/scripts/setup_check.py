"""Checks used by ./setup.sh. Not meant to be run by hand.

keys      the database, sign-in, the embedding model and Claude answer with the keys in backend/.env
database  exit code 0 when the migrations and the seed are already applied
facts     how many facts are published
admin     gives an account the admin role
"""

import math
import re
import sys

import httpx
import psycopg
from dotenv import dotenv_values

from app.config import BACKEND, get_config, project_url
from scripts.deploy import is_public_key

SMALL_MODEL = "claude-haiku-5-5"


# The similarity of each text to the first one, measured with BAAI/bge-m3
# itself. The thresholds in the settings table only fit this model.
MODEL_CHECK = [
    ("When does add/drop end?", 1.0),
    ("متى تنتهي فترة الحذف والإضافة؟", 0.786),
    ("How can I pay my tuition?", 0.395),
    ("Where is the library?", 0.378),
]


def check_model(vectors: list[list[float]]) -> None:
    for vector, (_, expected) in zip(vectors, MODEL_CHECK, strict=True):
        dot = sum(a * b for a, b in zip(vectors[0], vector, strict=True))
        similarity = dot / (math.hypot(*vectors[0]) * math.hypot(*vector))
        if abs(similarity - expected) > 0.05:
            raise ValueError(
                f"It answers, but not like BGE-M3 ({similarity:.2f}, expected {expected:.2f}), so Faris could "
                "choose wrong facts. Do not go on with it"
            )


def connect() -> psycopg.Connection:
    return psycopg.connect(get_config().database_url, connect_timeout=15, autocommit=True)


def reason(error: Exception) -> str:
    """The first line of the error, without any key or part of the password."""
    config = get_config()
    text = (str(error).strip().splitlines() or [type(error).__name__])[0]
    password = config.database_url.split("://")[-1].rsplit("@", 1)[0].partition(":")[2]
    parts = [part for part in re.split(r"[^A-Za-z0-9]+", password) if len(part) > 2]
    keys = (config.anthropic_api_key, config.deepinfra_api_key, config.cloudflare_api_token)
    for value in (password, *keys, *parts):
        if value:
            text = text.replace(value, "***")
    return text[:200]


def check_sign_in(url: str, key: str, http: httpx.Client | None = None) -> str:
    """Asks Supabase Auth for its public settings, as the web app reaches it.
    Returns a note about what to change in the dashboard, if anything."""
    response = (http or httpx.Client(timeout=15)).get(
        f"{project_url(url)}/auth/v1/settings", headers={"apikey": key}
    )
    if response.status_code != 200:
        raise ValueError(f"Supabase sign-in answers with status {response.status_code}")
    settings = response.json()
    if settings.get("disable_signup") or not settings.get("external", {}).get("email"):
        return "new accounts are off. Turn on Email in Authentication > Sign In / Providers"
    if not settings.get("mailer_autoconfirm"):
        return 'a new account has to be confirmed by email. Turn off "Confirm email" in Authentication > Sign In / Providers > Email'
    return ""


def keys() -> int:
    import anthropic

    from app.services.embeddings import hosted_embedder

    config = get_config()
    web = dotenv_values(BACKEND.parent / "web" / ".env.local")
    if not is_public_key(web.get("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY") or ""):
        print(
            "The Supabase key in web/.env.local is not the publishable key. Visitors can read this value, so it"
        )
        print("must start with sb_publishable_ (never sb_secret_). Delete its line and run ./setup.sh again.")
        return 1

    def database() -> None:
        connect().close()

    def sign_in() -> None:
        note = check_sign_in(
            web.get("NEXT_PUBLIC_SUPABASE_URL") or config.supabase_url,
            web.get("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY") or "",
        )
        if note:
            print(f"Note about sign-in: {note}")

    def embeddings() -> None:
        embedder = hosted_embedder(
            config.deepinfra_api_key, config.cloudflare_account_id, config.cloudflare_api_token
        )
        check_model(embedder.embed([text for text, _ in MODEL_CHECK]))

    def claude() -> None:
        anthropic.Anthropic(api_key=config.anthropic_api_key).messages.create(
            model=SMALL_MODEL, max_tokens=16, messages=[{"role": "user", "content": "Say hi"}]
        )

    failed = False
    for name, key, check in (
        ("Supabase database", "DATABASE_URL", database),
        ("Supabase sign-in", "SUPABASE_URL", sign_in),
        ("DeepInfra", "DEEPINFRA_API_KEY", embeddings)
        if config.deepinfra_api_key
        else ("Cloudflare", "CLOUDFLARE_API_TOKEN (or CLOUDFLARE_ACCOUNT_ID)", embeddings),
        ("Claude", "ANTHROPIC_API_KEY", claude),
    ):
        try:
            check()
            print(f"{name}: works")
        except Exception as error:  # noqa: BLE001 - every failure is shown to the person
            failed = True
            print(f"{name}: does not work. {reason(error)}")
            print(f"  Check the key and the account's credit. To enter it again, delete the {key} line")
            print("  in backend/.env and run ./setup.sh")
    return int(failed)


def database() -> int:
    with connect() as connection:
        if connection.execute("select to_regclass('public.settings')").fetchone()[0] is None:
            return 1
        return int(connection.execute("select count(*) from public.settings").fetchone()[0] == 0)


def facts() -> int:
    with connect() as connection:
        published, total = connection.execute(
            "select count(*) filter (where status = 'published'), count(*) from public.facts where status <> 'archived'"
        ).fetchone()
    print(f"{published} of {total} facts are published.")
    if published < total:
        print("Faris does not use drafts. Read their Arabic and publish them with:")
        print('  cd backend && .venv/bin/python -m scripts.check_facts "Your Name"')
    return 0


def admin(email: str) -> int:
    with connect() as connection:
        done = connection.execute(
            """insert into public.user_roles (user_id, role)
               select id, 'admin' from auth.users where lower(email) = lower(%s)
               on conflict (user_id) do update set role = 'admin' returning user_id""",
            (email,),
        ).fetchone()
    if done is None:
        print(f"No account with the email {email}. Create it in the app first.")
        return 1
    print(f"{email} is an admin now. Sign out and in again, then open http://localhost:3000/admin")
    return 0


if __name__ == "__main__":
    command, *rest = sys.argv[1:]
    sys.exit({"keys": keys, "database": database, "facts": facts, "admin": admin}[command](*rest))
