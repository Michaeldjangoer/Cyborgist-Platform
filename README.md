# Cyborgist

Cyborgist is an educational social platform focused on six topics: **Art, Science, Technology, Sports, Philosophy, and Personal Development**. Adult content, pornography, and any sexual or nude imagery are not allowed.

This repository holds the modular Django foundation for the project (Phases C0 and C1). The full phased plan lives in [ROADMAP.md](ROADMAP.md).

## Status

| Phase | Scope | Status |
|-------|-------|--------|
| C0 | Project foundation, landing page, Render-ready settings | Done |
| C1 | Auth & basic profile | Done — sign-up, login/logout, own and public profiles, profile editing |
| C2 | Core feed | Planned — placeholder page only |
| C3 | Courses (MVP) | Planned — placeholder page only |
| C4 | Sub-brands | Placeholder pages for Carender and Caromputer are in place |
| C5 | Polish + deploy | Planned |

## Tech stack

- Python 3.13 and Django 5.2 LTS
- SQLite for local development (simple, zero-config)
- WhiteNoise for static files in production
- Gunicorn as the production WSGI server on Render
- Plain HTML templates and one hand-written CSS file — no frontend framework, no CDN

## Project structure

```text
.
├── cyborgist/          # Project settings, root URLs, WSGI/ASGI entry points
├── core/               # Landing page, about/rules page, sub-brand placeholders
├── accounts/           # Custom user/profile models, auth forms & views, profile pages
├── feed/               # Placeholder app for the feed module (C2)
├── courses/            # Placeholder app for the courses module (C3)
├── templates/          # Base template shared by all apps
├── static/css/         # Main stylesheet
├── build.sh            # Render build script
├── render.yaml         # Render Blueprint
├── requirements.txt
├── .env.example
└── ROADMAP.md
```

Each feature lives in its own Django app with its own models, views, URLs, templates, and tests. New phases (follows, comments, search, and so on) should be added as new apps and mounted in `INSTALLED_APPS` and `cyborgist/urls.py` without changing the core.

Carender and Caromputer are sub-brands with placeholder pages only. Their codebases are separate and must not be merged into this repository.

## Getting started

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. No environment variables are needed for local development; the default settings use `DEBUG=True` and SQLite.

To use the Django admin, create a superuser and visit <http://127.0.0.1:8000/admin/>:

```bash
python manage.py createsuperuser
```

## Routes

| URL | Page |
|-----|------|
| `/` | Landing page: overview, allowed topics, planned modules, sub-brand links |
| `/about/` | About Cyborgist and the community content rules |
| `/carender/` | Carender sub-brand placeholder |
| `/caromputer/` | Caromputer sub-brand placeholder |
| `/feed/` | Feed placeholder (Phase C2) |
| `/courses/` | Courses placeholder (Phase C3) |
| `/accounts/signup/` | Create an account |
| `/accounts/login/` | Login with email or username |
| `/accounts/logout/` | Logout (POST only) |
| `/accounts/profile/` | Own profile (login required) |
| `/accounts/profile/edit/` | Edit own username and bio (login required) |
| `/accounts/u/<username>/` | Public profile (never shows email) |
| `/admin/` | Django admin |

## Auth (Phase C1)

Authentication uses Django's built-in `django.contrib.auth` views and forms with custom templates. No third-party auth packages, social login, email verification, or password reset emails are included yet.

### How the user model works

The custom `accounts.User` keeps Django's default `USERNAME_FIELD = "username"` and adds a **unique, private email**. The username is therefore required at sign-up: it is the public handle and the profile URL (`/accounts/u/<username>/`). Emails are stored in lowercase and must be unique regardless of case. Usernames may not contain `@`, which keeps usernames and emails unambiguous.

Login accepts **either an email address or a username** plus password. `EmailOrUsernameAuthenticationForm` resolves an email to its username and then hands off to Django's normal `ModelBackend`.

### URLs

| URL | Name | Notes |
|-----|------|-------|
| `/accounts/signup/` | `accounts:signup` | Custom `SignUpView` + `SignUpForm` (email, username, password1, password2). Auto-logs in, creates the `Profile` via signal, redirects to `/accounts/profile/` |
| `/accounts/login/` | `accounts:login` | Built-in `LoginView` with `EmailOrUsernameAuthenticationForm`; redirects to `/accounts/profile/` by default |
| `/accounts/logout/` | `accounts:logout` | Built-in `LogoutView`; POST only (CSRF protected), redirects to `/` |
| `/accounts/profile/` | `accounts:profile` | Own profile: username, email, bio, joined date (`LoginRequiredMixin`) |
| `/accounts/profile/edit/` | `accounts:profile_edit` | Edit username and bio (`LoginRequiredMixin`) |
| `/accounts/u/<username>/` | `accounts:profile_public` | Public profile: username, bio, joined date only; email is never shown |

Settings: `LOGIN_URL = "/accounts/login/"`, `LOGIN_REDIRECT_URL = "/accounts/profile/"`, `LOGOUT_REDIRECT_URL = "/"`.

Profile data lives on `accounts.Profile` (`display_name`, `bio` up to 500 characters, timestamps); a profile is created automatically for every new user. The base navigation switches between "Sign up / Login" and "Profile / Logout" depending on whether the visitor is signed in. Logout is a POST form because Django 5's `LogoutView` rejects GET requests.

## Configuration

Settings are read from environment variables. See [.env.example](.env.example) for a template. The project does not load `.env` files itself; export the variables in your shell or set them in the hosting dashboard.

| Variable | Default | Purpose |
|----------|---------|---------|
| `DJANGO_DEBUG` | `True` | Set to `False` in production |
| `DJANGO_SECRET_KEY` | insecure dev key | Required when `DJANGO_DEBUG=False` |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma-separated hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | empty | Comma-separated origins, e.g. `https://example.com` |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` when `DEBUG=False` | Redirect HTTP to HTTPS |
| `DJANGO_SESSION_COOKIE_SECURE` | `True` when `DEBUG=False` | Send session cookie over HTTPS only |
| `DJANGO_CSRF_COOKIE_SECURE` | `True` when `DEBUG=False` | Send CSRF cookie over HTTPS only |
| `RENDER_EXTERNAL_HOSTNAME` | set by Render | Added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` automatically |

When `DJANGO_DEBUG=False`, the app refuses to start with the insecure development secret key.

## Running tests

```bash
python manage.py test
```

Tests live next to each app in `tests.py` and cover the landing page, the about/rules page, both sub-brand placeholders, the feed and courses placeholders, the user/profile models, and the Phase C1 auth flows: sign-up (including duplicate email/username and password rules), login with email or username, logout, login-required redirects, profile display, public-profile privacy, profile editing, and the navigation states.

## Deploying to Render

The repository includes a Render Blueprint (`render.yaml`) and `build.sh`:

1. In Render, choose **New → Blueprint** and select this repository.
2. Render reads `render.yaml`, creates the web service, generates `DJANGO_SECRET_KEY`, and sets `DJANGO_DEBUG=False`.
3. The build runs `pip install -r requirements.txt`, `collectstatic`, and `migrate`; the service starts with `gunicorn cyborgist.wsgi:application`.
4. `RENDER_EXTERNAL_HOSTNAME` is detected automatically for `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.

SQLite is fine for the first demo, but Render's free instances have ephemeral disk, so the database resets on redeploy. Moving to a managed Postgres database is a deployment-phase task and does not require changes to application code.

## Content rules

- **Allowed topics:** Art, Science, Technology, Sports, Philosophy, Personal Development.
- **Forbidden:** adult content, pornography, and any sexual or nude imagery, along with any feature that promotes or distributes them.
- **Sub-brands:** Carender and Caromputer are separate projects; only links and placeholder pages belong here.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for phases C0–C5 and the later phases.
