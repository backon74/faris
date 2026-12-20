# Put Faris online, step by step

`./setup.sh` prepares the database and the keys. `./deploy.sh` then puts the backend on Render and the web app on Vercel. This follows the hosting in the design contract, Section 1.

**Keys:** paste them only into the scripts, in your own Terminal. What you paste stays hidden. Never send a key in a chat, an email, a screenshot or a GitHub issue.

## 1. Merge the code

Only `main` goes online. Open a pull request for your branch, have it reviewed and merge it.

## 2. Create the accounts

| Account | What to do there | Cost |
|---|---|---|
| [Supabase](https://supabase.com/dashboard) | New project, region Central EU (Frankfurt). Choose a database password with only letters and digits, and keep it | Free plan |
| [Claude Console](https://platform.claude.com) | Add credit under Billing, keep auto-reload off, then create an API key | Prepaid credit |
| [Cloudflare](https://dash.cloudflare.com) | Open Workers AI > Use REST API. Create a Workers AI API token, and copy the Account ID from the same page | Free, no card |
| [DeepInfra](https://deepinfra.com) | Only if you prefer it to Cloudflare: add a balance, then create an API key | Prepaid or card |
| [Render](https://dashboard.render.com) | Sign up, then create an API key in Account Settings | Free plan, may ask for a card |
| [Vercel](https://vercel.com/signup) | Sign up with the Hobby plan | Free |

## 3. Install the programs

[Node 22 or newer](https://nodejs.org) and [Python 3.12 or newer](https://www.python.org/downloads).

## 4. Prepare the database

```bash
git clone https://github.com/backon74/faris && cd faris
./setup.sh
```

It asks for each value, says where to find each one, and checks them. If a key is wrong, delete its line in `backend/.env` and run `./setup.sh` again.

## 5. Change two settings in Supabase

- Authentication > Sign In / Providers > Email: turn off "Confirm email".
- Authentication > Hooks > Customize Access Token: turn on `public.custom_access_token_hook`.

## 6. Publish the facts

```bash
(cd backend && .venv/bin/python -m scripts.check_facts "Your Name")
```

Press `y` for each fact whose Arabic is right. Faris never uses a fact that nobody checked. Commit the changed `data/facts/facts.csv` on a branch afterwards.

## 7. Try it on your computer

Run `./dev.sh`, open http://localhost:3000 and ask a question. Stop it with Ctrl+C.

## 8. Put it online

```bash
./deploy.sh                 # a free address, ending in .vercel.app
./deploy.sh yourdomain.me   # the same, and your own domain
```

1. It asks for the Render API key. The key is not saved.
2. The first time, a browser window opens to sign in to Vercel.
3. It waits until both are ready, then checks the database, the site, the connection between them, and one real question.
4. At the end it prints the address of the site.

Run it again at any time to publish the newest version of `main`.

## 9. Add your own domain

1. Get a free domain with the [GitHub Student Developer Pack](https://education.github.com/pack).
2. Run `./deploy.sh yourdomain.me`. At the end it prints the DNS records.
3. Add these records in the DNS settings of the shop where you got the domain, and delete the parking records that are there. For the name `yourdomain.me`, most shops want `@`. For `www.yourdomain.me`, they want `www`.
4. The domain can need some hours. The `.vercel.app` address works in the meantime.

## 10. Give yourself the staff dashboard

Create an account on the site, then run:

```bash
./setup.sh --admin you@mail.com
```

Sign out, sign in again, and open `/admin`.

## Before a demo

- Open the site a few minutes earlier and ask one question. On the free plan, Render sleeps after 15 quiet minutes and needs about a minute to wake up.
- Supabase pauses free projects that are not used for some days. If the database does not answer, open the project in the Supabase dashboard and restore it.
- Check the credit left in the Claude Console. Guests can ask without an account and there is no limit on how often, so share the address only with people you know.

## How the keys are protected

- They are only in `backend/.env` and `web/.env.local`, which git ignores, and in the settings of the Render service.
- `./deploy.sh` sends only code that is already on GitHub, so it cannot upload a local `.env` file. Vercel gets only the three public values.
- It refuses to publish when the secret Supabase key was pasted in place of the publishable one.
- `./setup.sh` turns on a check that stops a commit with a key in it (`.githooks/pre-commit`).

**If a key leaks anyway:** delete it on the website it came from first, because removing it from the code is not enough. Then create a new one, delete the old line in `backend/.env`, and run `./setup.sh` and `./deploy.sh` again.

## By hand

Use this when `./deploy.sh` cannot create something.

**Render:** New > Web Service > Public Git repository, with the address of this repository.

- Language Docker, branch `main`, region Frankfurt, instance type Free. Leave the root directory empty.
- Dockerfile path `./backend/Dockerfile`, health check path `/api/v1/health`.
- Environment: copy `DATABASE_URL`, `SUPABASE_URL`, `ANTHROPIC_API_KEY`, `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` (or `DEEPINFRA_API_KEY`) from `backend/.env`. With your own domain, add `CORS_ORIGINS` with `["https://yourdomain.me","https://www.yourdomain.me"]`.

**Vercel:** Add New > Project, and import the repository.

- Root directory `web`. The project name must start with `faris-`, because the backend accepts only those addresses.
- Environment: copy the two `NEXT_PUBLIC_SUPABASE_` values from `web/.env.local`, and add `NEXT_PUBLIC_API_BASE_URL` with `https://<your Render address>/api/v1`. Without it, the site shows sample answers. After changing a value, deploy again.
- Settings > Domains: add your domain and copy the DNS records.
