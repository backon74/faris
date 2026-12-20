"""Puts Faris online. Run it with ./deploy.sh from the repository root.

The backend goes to Render and the web app to Vercel. Both get the code of
main on GitHub, never the files of this computer, so a local .env file cannot
be uploaded. The secret values go from backend/.env straight to the
settings of the Render service. Vercel gets only the three public values. The
Render API key is asked for, kept in memory, and not saved. No value is printed.
"""

import argparse
import base64
import getpass
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

REPO = Path(__file__).resolve().parents[2]
GITHUB = "https://github.com/backon74/faris"
RENDER = "https://api.render.com/v1"
VERCEL = ["npx", "--yes", "vercel@69"]
SERVICE = "faris-api"
PROJECT = "faris-app"  # the backend accepts https://faris-*.vercel.app
SECRETS = ["DATABASE_URL", "SUPABASE_URL", "ANTHROPIC_API_KEY"]
DEEPINFRA = ["DEEPINFRA_API_KEY"]
CLOUDFLARE = ["CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"]
OPTIONAL = ["ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_EN", "ELEVENLABS_VOICE_AR"]
DEPLOY_MINUTES = 25
POLL_SECONDS = 10


class Stop(Exception):
    """A problem the person can solve. The message says how."""


def say(text: str) -> None:
    print(f"\n\033[1m{text}\033[0m", flush=True)


def is_public_key(key: str) -> bool:
    """True for the Supabase key that browsers may see. The secret key skips
    every access rule of the database, so it must never reach the web app."""
    if key.startswith("sb_publishable_"):
        return True
    try:  # the older keys are tokens that name their role
        payload = key.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["role"] == "anon"
    except (IndexError, KeyError, TypeError, ValueError):
        return False


def clean_domain(text: str) -> str:
    domain = re.sub(r"^https?://", "", text.strip().lower()).split("/")[0].removeprefix("www.")
    if not re.fullmatch(r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", domain):
        raise Stop(f"{text} is not a domain. Example: ./deploy.sh yourdomain.me")
    return domain


def site_names(domain: str) -> list[str]:
    """yourdomain.me also gets www. A subdomain does not."""
    return [domain, f"www.{domain}"] if domain.count(".") == 1 else [domain]


def read_values() -> tuple[dict[str, str], dict[str, str]]:
    backend = dotenv_values(REPO / "backend" / ".env")
    web = dotenv_values(REPO / "web" / ".env.local")
    embeddings = DEEPINFRA if backend.get("DEEPINFRA_API_KEY") else CLOUDFLARE
    secret = {key: backend.get(key) or "" for key in SECRETS + embeddings}
    public = {
        key: web.get(key) or ""
        for key in ("NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY")
    }
    missing = [key for key, value in {**secret, **public}.items() if not value]
    if missing:
        raise Stop(f"Missing: {', '.join(missing)}. Run ./setup.sh first.")
    if re.search(r"localhost|127\.0\.0\.1", secret["DATABASE_URL"] + secret["SUPABASE_URL"]):
        raise Stop("backend/.env points to a database on this computer. Render needs the Supabase project.")
    if not is_public_key(public["NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"]):
        raise Stop(
            "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY in web/.env.local is not the publishable key, so nothing was\n"
            "published. Every visitor can read this value. Delete its line, run ./setup.sh, and paste the key that\n"
            "starts with sb_publishable_ (never sb_secret_)."
        )
    return secret | {key: backend[key] for key in OPTIONAL if backend.get(key)}, public


class Render:
    def __init__(self, key: str, secrets: list[str]):
        self.hidden = [key, *secrets]
        self.http = httpx.Client(base_url=RENDER, headers={"Authorization": f"Bearer {key}"}, timeout=60)

    def call(self, method: str, path: str, **kwargs: object) -> object:
        try:
            response = self.http.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            raise Stop(
                f"Render could not be reached ({type(error).__name__}). Run ./deploy.sh again."
            ) from None
        if response.is_success:
            return response.json() if response.content else {}
        if response.status_code == 401:
            raise Stop("Render did not accept the API key. Copy it again and run ./deploy.sh again.")
        if response.status_code == 402:
            raise Stop(
                "Render wants a payment card on your account before it creates the service. The service stays on\n"
                "the free plan. Add a card at https://dashboard.render.com/billing and run ./deploy.sh again, or\n"
                "create the service by hand: docs/deployment.md, By hand."
            )
        try:
            message = str(response.json().get("message", ""))
        except (ValueError, AttributeError):
            message = ""
        for value in self.hidden:
            message = message.replace(value, "***")
        raise Stop(f"Render answered {response.status_code}. {message[:300]}")

    def owner(self) -> str:
        owners = [item["owner"] for item in self.call("GET", "/owners", params={"limit": 20})]
        if not owners:
            raise Stop("This Render key has no workspace. Create the key again in your own account.")
        if len(owners) == 1:
            return owners[0]["id"]
        for number, owner in enumerate(owners, 1):
            print(f"  {number}. {owner['name']}")
        answer = input("Which Render workspace? Number: ").strip()
        if not answer.isdigit() or not 1 <= int(answer) <= len(owners):
            raise Stop("That is not one of the numbers. Run ./deploy.sh again.")
        return owners[int(answer) - 1]["id"]

    def deploy(self, values: dict[str, str]) -> str:
        """Creates the service, or updates it. Returns its address once it is live."""
        owner = self.owner()
        found = self.call("GET", "/services", params={"name": SERVICE, "ownerId": owner, "limit": 20})
        service = next((item["service"] for item in found if item["service"]["name"] == SERVICE), None)
        if service is None:
            print(f"Creating {SERVICE} on the free plan")
            created = self.call(
                "POST",
                "/services",
                json={
                    "type": "web_service",
                    "name": SERVICE,
                    "ownerId": owner,
                    "repo": GITHUB,
                    "branch": "main",
                    "envVars": [{"key": key, "value": value} for key, value in values.items()],
                    "serviceDetails": {
                        "runtime": "docker",
                        "plan": "free",
                        "region": "frankfurt",
                        "healthCheckPath": "/api/v1/health",
                        "envSpecificDetails": {
                            "dockerfilePath": "./backend/Dockerfile",
                            "dockerContext": ".",
                        },
                    },
                },
            )
            service, deploy_id = created["service"], created.get("deployId")
        else:
            print(f"Updating {SERVICE}")
            for key, value in values.items():
                self.call("PUT", f"/services/{service['id']}/env-vars/{key}", json={"value": value})
            deploy_id = self.call("POST", f"/services/{service['id']}/deploys", json={}).get("id")
        self.wait(service, deploy_id)
        return self.call("GET", f"/services/{service['id']}")["serviceDetails"]["url"].rstrip("/")

    def wait(self, service: dict, deploy_id: str | None) -> None:
        print("Building and starting it. This can take 10 minutes", end="", flush=True)
        end = time.monotonic() + DEPLOY_MINUTES * 60
        while time.monotonic() < end:
            if deploy_id is None:
                newest = self.call("GET", f"/services/{service['id']}/deploys", params={"limit": 1})
                deploy_id = newest[0]["deploy"]["id"] if newest else None
            else:
                status = self.call("GET", f"/services/{service['id']}/deploys/{deploy_id}").get("status", "")
                if status == "live":
                    print(" done")
                    return
                if status in (
                    "build_failed",
                    "update_failed",
                    "pre_deploy_failed",
                    "canceled",
                    "deactivated",
                ):
                    print()
                    raise Stop(
                        f"Render stopped with {status}. The reason is in the logs: {service['dashboardUrl']}"
                    )
            print(".", end="", flush=True)
            time.sleep(POLL_SECONDS)
        print()
        raise Stop(f"Render is still busy. Look at {service['dashboardUrl']}, then run ./deploy.sh again.")


def vercel(*args: str, show: bool = True, check: bool = True) -> subprocess.CompletedProcess:
    """Runs Vercel's own tool. Only public values are ever passed to it."""
    result = subprocess.run(
        [*VERCEL, *args], check=False, cwd=REPO, text=True, stdout=None if show else subprocess.PIPE
    )
    if check and result.returncode:
        raise Stop("Vercel stopped. Its message is above. Solve it and run ./deploy.sh again.")
    return result


def vercel_json(path: str) -> dict | None:
    result = subprocess.run(
        [*VERCEL, "api", path, "--raw"], check=False, cwd=REPO, text=True, capture_output=True
    )
    try:
        return json.loads(result.stdout) if result.returncode == 0 else None
    except ValueError:
        return None


def deploy_web(public: dict[str, str], domain: str | None) -> str:
    """Publishes the web app. Returns its free vercel.app address."""
    if subprocess.run(
        [*VERCEL, "whoami"], check=False, cwd=REPO, capture_output=True, stdin=subprocess.DEVNULL
    ).returncode:
        print("Sign in to Vercel in the browser window that opens.")
        vercel("login")
    if vercel_json(f"/v9/projects/{PROJECT}") is None:
        vercel("project", "create", PROJECT)
    vercel(
        "project",
        "update",
        PROJECT,
        "--framework",
        "nextjs",
        "--root-directory",
        "web",
        "--node-version",
        "22.x",
    )
    pairs = [f"{key}={value}" for key, value in public.items()]
    vercel(
        "env",
        "set",
        *pairs,
        "--project",
        PROJECT,
        "--environment",
        "production",
        "--type",
        "config",
        "--force",
    )
    with tempfile.TemporaryDirectory() as folder:
        # Only what is committed on main. Git-ignored files cannot be in it.
        archive = subprocess.run(["git", "archive", "origin/main"], cwd=REPO, check=True, capture_output=True)
        subprocess.run(["tar", "-x", "-C", folder], input=archive.stdout, check=True)
        vercel("deploy", "--cwd", folder, "--project", PROJECT, "--prod", "--yes")
    names = [
        item["name"] for item in (vercel_json(f"/v9/projects/{PROJECT}/domains") or {}).get("domains", [])
    ]
    if domain:
        for name in site_names(domain):
            if name not in names:
                redirect = [] if name == domain else ["--redirect", domain, "--redirect-status-code", "308"]
                vercel("domains", "add", name, PROJECT, *redirect)
    free = next((name for name in names if name.endswith(".vercel.app")), None)
    if free is None:
        raise Stop(f"The web app is published. Open the project {PROJECT} on vercel.com to see its address.")
    return f"https://{free}"


def get(url: str, seconds: int = 120) -> httpx.Response | None:
    """Tries until the address answers: a free Render service needs a minute to wake up."""
    end = time.monotonic() + seconds
    while True:
        try:
            response = httpx.get(url, timeout=90, follow_redirects=True)
            if response.status_code == 200:
                return response
        except httpx.HTTPError:
            pass
        if time.monotonic() > end:
            return None
        time.sleep(min(5, POLL_SECONDS))


def accepts(api: str, origin: str) -> bool:
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    }
    return httpx.options(f"{api}/chat", headers=headers, timeout=90).headers.get(
        "access-control-allow-origin"
    ) in (origin, "*")


def uses_backend(site: str, page: str, api: str) -> bool:
    """False when the site was built without the address of the backend: it then shows sample answers."""
    scripts = dict.fromkeys(re.findall(r"/_next/static/[^\"'\\ ]+?\.js", page))
    return any(api in httpx.get(site + script, timeout=60).text for script in scripts)


def test_question(api: str) -> str:
    body = {"question": "How can I pay my tuition?", "ui_language": "en"}
    kind = "no answer"
    event = ""
    with httpx.stream("POST", f"{api}/chat", json=body, timeout=120) as response:
        for line in response.iter_lines():
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: ") and event == "final":
                kind = json.loads(line[6:]).get("path") or "no answer"
    return kind


def check(site: str, api: str, names: list[str]) -> bool:
    page = get(site)
    checks = {
        "The backend reaches the database": lambda: get(f"{api}/health/db") is not None,
        "The site opens": lambda: page is not None,
        "The site uses the real backend": lambda: page is not None and uses_backend(site, page.text, api),
        "The backend accepts the site": lambda: all(
            accepts(api, origin) for origin in [site, *(f"https://{name}" for name in names)]
        ),
    }
    passed = True
    for name, run in checks.items():
        try:
            good = run()
        except httpx.HTTPError:
            good = False
        passed = passed and good
        print(f"  {'OK     ' if good else 'FAILED '} {name}")
    if passed:
        try:
            kind = test_question(api)
        except (httpx.HTTPError, ValueError):
            kind = "no answer"
        passed = kind not in ("no answer", "error")
        print(f"  {'OK     ' if passed else 'FAILED '} A real question is answered ({kind})")
    return passed


def main() -> None:
    parser = argparse.ArgumentParser(prog="./deploy.sh", description="Puts Faris online.")
    parser.add_argument("domain", nargs="?", help="your own domain, for example yourdomain.me")
    arguments = parser.parse_args()
    domain = clean_domain(arguments.domain) if arguments.domain else None
    names = site_names(domain) if domain else []

    say("1 of 4  Keys and code")
    secret, public = read_values()
    if subprocess.run(
        ["git", "fetch", "-q", GITHUB, "+main:refs/remotes/origin/main"], check=False, cwd=REPO
    ).returncode:
        raise Stop("GitHub could not be reached. Check your connection.")
    commit = subprocess.run(
        ["git", "log", "-1", "--format=%h %s", "origin/main"],
        check=False,
        cwd=REPO,
        text=True,
        capture_output=True,
    ).stdout.strip()
    print(f"Your keys are complete. This version of main goes online: {commit}")

    say("2 of 4  Backend on Render")
    print("Create a key at https://dashboard.render.com/u/settings#api-keys and paste it here.")
    print("It stays hidden and is not saved.")
    key = getpass.getpass("  Render API key: ").strip()
    if not key:
        raise Stop("A Render key is needed.")
    values = dict(secret)
    if names:
        values["CORS_ORIGINS"] = json.dumps([f"https://{name}" for name in names])
    address = Render(key, list(secret.values())).deploy(values)
    api = f"{address}/api/v1"

    say("3 of 4  Web app on Vercel")
    site = deploy_web({**public, "NEXT_PUBLIC_API_BASE_URL": api}, domain)

    say("4 of 4  Checks")
    good = check(site, api, names)

    say("Faris is online" if good else "Faris is published, but a check failed")
    print(f"  Site:     {site}\n  Staff:    {site}/admin\n  Backend:  {address}")
    if not good:
        print(f"  Logs:     https://dashboard.render.com, service {SERVICE}. Then run ./deploy.sh again.")
    if domain:
        say(f"Your domain {domain}")
        print("Add the DNS records below where you got the domain. It can take some hours to work.")
        for name in names:
            vercel("domains", "verify", name, "--project", PROJECT, "--strict", check=False)
        print(f"Run ./deploy.sh {domain} again at any time to see whether a record is missing.")
    print(
        "\nOn the free plan the backend sleeps after 15 quiet minutes. Open the site a few minutes before a demo."
    )
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    try:
        main()
    except Stop as problem:
        sys.exit(f"\n{problem}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped. Run ./deploy.sh again to continue.")
