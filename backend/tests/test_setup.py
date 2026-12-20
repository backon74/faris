"""./setup.sh: the Supabase address and the sign-in check."""

import httpx
import pytest

from app.config import Config
from app.services.auth import TokenVerifier
from scripts.setup_check import check_sign_in

PROJECT = "https://abcdefghijklmnopqrst.supabase.co"


@pytest.mark.parametrize("pasted", [PROJECT, f"{PROJECT}/", f"{PROJECT}/rest/v1/", f" {PROJECT}/rest/v1 "])
def test_the_data_api_address_becomes_the_project_address(pasted):
    config = Config(database_url="postgresql://localhost/none", supabase_url=pasted, _env_file=None)
    assert config.supabase_url == PROJECT
    assert TokenVerifier(config.supabase_url).issuer == f"{PROJECT}/auth/v1"


def supabase(**settings) -> httpx.Client:
    def answer(request: httpx.Request) -> httpx.Response:
        if str(request.url) != f"{PROJECT}/auth/v1/settings" or request.headers["apikey"] != "public":
            return httpx.Response(404)
        return httpx.Response(200, json={"external": {"email": True}, "mailer_autoconfirm": True} | settings)

    return httpx.Client(transport=httpx.MockTransport(answer))


def test_sign_in_is_checked_at_the_address_the_web_app_uses():
    assert check_sign_in(f"{PROJECT}/rest/v1/", "public", supabase()) == ""
    with pytest.raises(ValueError):
        check_sign_in(PROJECT, "another key", supabase())


def test_settings_that_stop_new_accounts_are_named():
    assert "new accounts are off" in check_sign_in(PROJECT, "public", supabase(disable_signup=True))
    assert "Confirm email" in check_sign_in(PROJECT, "public", supabase(mailer_autoconfirm=False))
