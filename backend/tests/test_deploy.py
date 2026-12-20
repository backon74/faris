"""./deploy.sh: only public values may reach the web app, and no key is shown."""

import base64
import json

import httpx
import pytest

from scripts import deploy


def old_key(role: str) -> str:
    return f"h.{base64.urlsafe_b64encode(json.dumps({'role': role}).encode()).decode().rstrip('=')}.s"


@pytest.mark.parametrize(
    ("key", "public"),
    [
        ("sb_publishable_abc", True),
        (old_key("anon"), True),
        (old_key("service_role"), False),
        ("sb_secret_abc", False),
        ("", False),
    ],
)
def test_only_the_publishable_key_is_public(key: str, public: bool) -> None:
    assert deploy.is_public_key(key) is public


def test_a_secret_key_in_the_web_app_stops_the_deploy(tmp_path, monkeypatch) -> None:
    (tmp_path / "backend").mkdir()
    (tmp_path / "web").mkdir()
    (tmp_path / "backend" / ".env").write_text(
        "".join(f"{key}=x\n" for key in deploy.SECRETS + deploy.CLOUDFLARE)
    )
    (tmp_path / "web" / ".env.local").write_text(
        "NEXT_PUBLIC_SUPABASE_URL=x\nNEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_secret_abc\n"
    )
    monkeypatch.setattr(deploy, "REPO", tmp_path)
    with pytest.raises(deploy.Stop) as problem:
        deploy.read_values()
    assert "sb_secret_abc" not in str(problem.value)


def test_an_error_from_render_never_shows_a_key() -> None:
    render = deploy.Render("render-key", ["database-password"])
    render.http = httpx.Client(
        base_url=deploy.RENDER,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(400, json={"message": "bad: database-password render-key"})
        ),
    )
    with pytest.raises(deploy.Stop) as problem:
        render.call("GET", "/services")
    assert "database-password" not in str(problem.value)
    assert "render-key" not in str(problem.value)


def test_domain() -> None:
    assert deploy.clean_domain("https://www.Faris.me/") == "faris.me"
    assert deploy.site_names("faris.me") == ["faris.me", "www.faris.me"]
    assert deploy.site_names("faris.aubh.me") == ["faris.aubh.me"]
    with pytest.raises(deploy.Stop):
        deploy.clean_domain("not a domain")
