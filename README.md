# Cyborgist

Cyborgist is an educational social platform focused on six topics: **Art, Science, Technology, Sports, Philosophy, and Personal Development**. Adult content, pornography, and any sexual or nude imagery are not allowed.

This repository holds the modular Django foundation for the project (Phases C0, C1, C2, C3, and C4). The full phased plan lives in [ROADMAP.md](ROADMAP.md).

## Status

| Phase | Scope | Status |
|-------|-------|--------|
| C0 | Project foundation, landing page, Render-ready settings | Done |
| C1 | Auth & basic profile | Done — sign-up, login/logout, own and public profiles, profile editing |
| C2 | Core feed | Done — posts, optional images, pagination, likes, and content guardrails |
| C3 | Courses (MVP) | Done - courses, ordered lessons, cover images, video embeds, and content guardrails |
| C4 | Sub-brands | Done - polished Carender and Caromputer pages with a "Backed by Cyborgist" footer, plus sub-brand cards on the landing page |
| C5 | Polish + deploy | Planned |

## Tech stack

- Python 3.13 and Django 5.2 LTS
- SQLite for local development (simple, zero-config)
- WhiteNoise for static files in production
- Gunicorn as the production WSGI server on Render
- Pillow for optional post images and course cover uploads (`ImageField`)
- Plain HTML templates and one hand-written CSS file — no frontend framework, no CDN

## Project structure

```text
.
├── cyborgist/          # Project settings, root URLs, WSGI/ASGI entry points
├── core/               # Landing page, about/rules page, sub-brand pages
├── accounts/           # Custom user/profile models, auth forms & views, profile pages
├── feed/               # Core feed: Post/Like models, views, forms, templates, guardrails
├── courses/            # Courses MVP: Course/Lesson models, views, forms, templates, guardrails
├── templates/          # Base template shared by all apps
├── static/css/         # Main stylesheet
├── build.sh            # Render build script
├── render.yaml         # Render Blueprint
├── requirements.txt
├── .env.example
└── ROADMAP.md
```

Each feature lives in its own Django app with its own models, views, URLs, templates, and tests. New phases (follows, comments, search, and so on) should be added as new apps and mounted in `INSTALLED_APPS` and `cyborgist/urls.py` without changing the core.

Carender and Caromputer are sub-brands with polished placeholder pages only. Their codebases are separate and must not be merged into this repository.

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
| `/carender/` | Carender sub-brand page |
| `/caromputer/` | Caromputer sub-brand page |
| `/feed/` | Public feed of the latest posts (20 per page) |
| `/feed/new/` | Create a post (login required) |
| `/feed/<int:pk>/` | Post detail |
| `/feed/<int:pk>/delete/` | Delete a post (POST only, author only) |
| `/feed/<int:pk>/like/` | Like/unlike toggle (POST only, login required) |
| `/courses/` | Public list of published courses (20 per page) |
| `/courses/new/` | Create a course (login required) |
| `/courses/<slug>/` | Course detail and ordered lesson list |
| `/courses/<slug>/edit/` | Edit a course (login required, author or superuser) |
| `/courses/<slug>/delete/` | Delete a course (POST only, author or superuser) |
| `/courses/<slug>/lessons/new/` | Add a lesson to a course (author or superuser) |
| `/courses/<slug>/lessons/<int:pk>/` | Lesson detail with optional video embed or link |
| `/courses/<slug>/lessons/<int:pk>/edit/` | Edit a lesson (author or superuser) |
| `/courses/<slug>/lessons/<int:pk>/delete/` | Delete a lesson (POST only, author or superuser) |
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

## Feed (Phase C2)

The `feed` app provides a minimal public feed for short text posts and optional images.

| URL | Name | Notes |
|-----|------|-------|
| `/feed/` | `feed:list` | Public list of the latest posts, 20 per page, newest first. Each card shows the author link, category badge, body, optional image, date, like count, and a like/unlike button. |
| `/feed/new/` | `feed:create` | Login required. Fields: body (max 1000 characters), category, optional image. Redirects to the new post's detail page with a "Post created." message. |
| `/feed/<int:pk>/` | `feed:detail` | Public single-post view. Authors see a delete button for their own posts. |
| `/feed/<int:pk>/delete/` | `feed:delete` | POST only, login required, author only. Non-authors receive `403`; GET requests receive `405`. Redirects to `/feed/` with a "Post deleted." message. |
| `/feed/<int:pk>/like/` | `feed:like_toggle` | POST only, login required. Toggles the member's like and redirects back to a safe `next`/`Referer` URL, falling back to `/feed/`. GET never toggles a like. |

### Posts, likes, and guardrails

- `Post` belongs to `accounts.User` (`related_name="posts"`), defaults to the `general` category, orders newest first, and uses `ImageField(upload_to="posts/%Y/%m/")` for optional images.
- Allowed categories live in `feed/constants.py` as `POST_CATEGORIES`: Art, Science, Technology, Sports, Philosophy, Personal Development, and General. The same choices are enforced by the model field, and the create form rejects any other value.
- `Like` is unique per user and post via the database constraint `unique_like_per_user_post`. Feed and detail views annotate like counts (`Count("likes")`) and `select_related("author")` to avoid N+1 queries; like state for the signed-in viewer is fetched in one extra query per page.
- `feed/constants.py` also holds a small tuple of banned adult/sexual/nude terms and a helper. `PostForm.clean_body()` rejects matching text (case-insensitive, whole words/phrases) with "This content is not allowed on Cyborgist." This is a lightweight soft guardrail, not full moderation.
- The create page repeats the rule: no adult/sexual/nude content, and lists the six allowed topics. Images are not scanned automatically; the form tells members that forbidden imagery will be removed.
- The old `feed:placeholder` URL name is kept as an alias for `/feed/` so links shipped with earlier-phase core and courses pages keep working without editing those apps.

### Media files

`MEDIA_URL = "/media/"` and `MEDIA_ROOT = BASE_DIR / "media"`; in local development (`DEBUG=True`) Django serves uploaded files from `/media/`, and `media/` is git-ignored. On Render the web disk is ephemeral: uploaded images will **not** persist across redeploys or restarts. That is expected for this demo; durable cloud storage (for example S3) is planned for Phase C5.

## Courses (Phase C3)

The `courses` app provides a working courses MVP: any signed-in member can create a course, add ordered lessons, and optionally attach YouTube or Vimeo video links. Enrollment, payments, and instructor roles are not part of this phase.

| URL | Name | Notes |
|-----|------|-------|
| `/courses/` | `courses:list` | Public list of published courses, 20 per page, newest first. Each card shows title, category, truncated description, optional cover image, author link, and date. Unpublished courses never appear here. |
| `/courses/new/` | `courses:create` | Login required. Fields: title, description (max 3000 characters), category, optional cover image, publish checkbox. Redirects to the new course with a "Course created." message. |
| `/courses/<slug>/` | `courses:detail` | Published courses are public. Unpublished courses are visible only to their creator and superusers; everyone else gets `404`. Shows ordered lessons plus Edit/Add lesson/Delete controls for the creator or a superuser. |
| `/courses/<slug>/edit/` | `courses:edit` | Login required, creator or superuser only. The slug never changes when the title is edited. |
| `/courses/<slug>/delete/` | `courses:delete` | POST only, creator or superuser only. Non-authors get `403`; GET gets `405` (anonymous requests redirect to login). Redirects to `/courses/` with a "Course deleted." message. |
| `/courses/<slug>/lessons/new/` | `courses:lesson_create` | Creator or superuser only. Fields: title, body (max 5000 characters), order, optional video URL. |
| `/courses/<slug>/lessons/<int:pk>/` | `courses:lesson_detail` | Visible when the parent course is published, or to the course creator/superuser. Shows the lesson body and an embedded or linked video. |
| `/courses/<slug>/lessons/<int:pk>/edit/` | `courses:lesson_edit` | Creator or superuser only. |
| `/courses/<slug>/lessons/<int:pk>/delete/` | `courses:lesson_delete` | POST only, creator or superuser only. Redirects to the course page with a "Lesson deleted." message. |

### Models, slugs, and guardrails

- `Course` stores `title`, a unique `slug`, `description`, optional `cover_image` (`courses/%Y/%m/`), a category, `created_by`, `is_published` (default `False`), and timestamps. It orders newest first.
- Slugs are generated from the title on first save, with `-2`, `-3`, and so on appended on collisions. Once set, the slug is never regenerated, so course URLs stay stable even if the title changes.
- Categories reuse the feed's list: `courses/constants.py` re-exports `COURSE_CATEGORIES = POST_CATEGORIES` from `feed.constants`, so the choices stay identical (Art, Science, Technology, Sports, Philosophy, Personal Development, and the `general` fallback).
- `Lesson` belongs to a `Course` (`related_name="lessons"`), stores `title`, `body`, `order` (ascending, then `id`), optional `video_url`, and timestamps.
- The same banned-content matcher from `feed.constants` is applied at form level to `Course.title`, `Course.description`, `Lesson.title`, and `Lesson.body`. Create/edit pages repeat the rule reminder: "No adult/sexual/nude content. Topics: Art, Science, Technology, Sports, Philosophy, Personal Development."
- Video links are embedded in an `<iframe>` only for allowlisted hosts (`youtube.com`, `youtu.be`, `vimeo.com`, including common `www.` subdomains). Common watch/short links are converted to embed player URLs. Every other URL is rendered as a plain link with `target="_blank"` and `rel="noopener noreferrer"`; arbitrary URLs are never auto-embedded. There are no video uploads in this phase.
- The old `courses:placeholder` URL name is kept as an alias for `/courses/` so links shipped with earlier-phase pages keep working without editing those apps.
- Course cover images are stored under the same local `media/` directory as post images and share the ephemeral Render disk caveat above until Phase C5 adds cloud storage.

## Sub-brands (Phase C4)

The Carender (`/carender/`) and Caromputer (`/caromputer/`) placeholder pages have been polished in place: each has a "Coming soon" badge beside its name, a short non-committal introduction, and a "Backed by Cyborgist" footer with a link back to `/`. The landing page now presents both sub-brands as side-by-side cards with a one-line description and an "Explore" link. Carender and Caromputer remain separate projects; only these placeholder pages and links belong in this repository.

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

Tests live next to each app in `tests.py` and cover the landing page, the about/rules page, the Phase C4 sub-brand pages (200 responses, brand names, "Coming soon" badge, one-line description, "Backed by Cyborgist" footer, link back to `/`) and landing sub-brand cards (both names, descriptions, "Explore" links), the user/profile models, the Phase C1 auth flows (sign-up with duplicate email/username and password rules, login with email or username, logout, login-required redirects, profile display, public-profile privacy, profile editing, navigation states), the Phase C2 feed: model defaults/ordering/constraints, empty state, newest-first listing, pagination (20 per page), detail pages, post creation with category/body/banned-content validation, PNG image uploads, author-only POST deletion, like toggling, unique likes across users, redirect safety, and navigation smoke tests, and the Phase C3 courses MVP: slug generation/collisions/stability, Course and Lesson models and ordering, published-only listing and pagination, published/unpublished course and lesson visibility, author/superuser management permissions, create/edit/delete flows with POST-only and `403`/`405` handling, form validation (categories, length limits, banned text in course and lesson fields), PNG cover uploads, video embed host allowlist versus plain links, the `courses:placeholder` alias, and navigation active states. The suite has 266 tests; run it with the command above.

## Deploying to Render

The repository includes a Render Blueprint (`render.yaml`) and `build.sh`:

1. In Render, choose **New → Blueprint** and select this repository.
2. Render reads `render.yaml`, creates the web service, generates `DJANGO_SECRET_KEY`, and sets `DJANGO_DEBUG=False`.
3. The build runs `pip install -r requirements.txt`, `collectstatic`, and `migrate`; the service starts with `gunicorn cyborgist.wsgi:application`.
4. `RENDER_EXTERNAL_HOSTNAME` is detected automatically for `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.

SQLite is fine for the first demo, but Render's free instances have ephemeral disk, so the database resets on redeploy. Uploaded post images and course cover images under `media/` have the same limitation and disappear on redeploy. Moving to a managed Postgres database and persistent/cloud media storage is a deployment-phase task (Phase C5) and does not require changes to application code.

## Content rules

- **Allowed topics:** Art, Science, Technology, Sports, Philosophy, Personal Development.
- **Forbidden:** adult content, pornography, and any sexual or nude imagery, along with any feature that promotes or distributes them.
- **Sub-brands:** Carender and Caromputer are separate projects; only links and polished placeholder pages belong here.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for phases C0–C5 and the later phases.
