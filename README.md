# Cyborgist

Cyborgist is an educational social platform focused on six topics: **Art, Science, Technology, Sports, Philosophy, and Personal Development**. Adult content, pornography, and any sexual or nude imagery are not allowed.

This repository holds the modular Django foundation for the project (Phases C0-C11, C12a, and C12d complete; public Render deployment is deferred). The full phased plan lives in [ROADMAP.md](ROADMAP.md).

## Live Demo

**Not deployed yet.** The planned URL is **https://cyborgist.onrender.com** *(placeholder - replace with the real URL after the first Render deploy)*.

Render deployment is deferred; the app is deploy-ready. When ready to go live, follow [DEPLOY.md](DEPLOY.md). On Render's free tier the database and uploaded images reset on every redeploy or restart; see [Known Limitations](#known-limitations).

## Status

| Phase | Scope | Status |
|-------|-------|--------|
| C0 | Project foundation, landing page, Render-ready settings | Done |
| C1 | Auth & basic profile | Done — sign-up, login/logout, own and public profiles, profile editing |
| C2 | Core feed | Done — posts, optional images, pagination, likes, and content guardrails |
| C3 | Courses (MVP) | Done — courses, ordered lessons, cover images, video embeds, and content guardrails |
| C4 | Sub-brands | Done — Carender and Caromputer pages with a "Backed by Cyborgist" footer, plus sub-brand cards on the landing page |
| C5 | Polish + deploy prep | Done (deploy-ready) - UI polish, custom 404/500 pages, production security settings, Render config verification, and DEPLOY.md; public Render deployment deferred |
| C6 | Follow system | Done — follow/unfollow toggle, follower and following lists, profile counts, and a personal following feed |
| C7a | Comments | Done — comments on posts with create/edit/delete permissions, guardrails, and comment counts on feed cards |
| C7b | Notifications | Done — in-app follow/like/comment notifications, unread badges, mark-read actions, and a notifications list |
| C8 | Search | Done - public search across posts, published courses, and members with type tabs, pagination, and a nav link |
| C9 | Instructor Dashboard | Done - `is_instructor` role, gated course creation, instructor dashboard, become-instructor flow, and conditional Dashboard nav link |
| C10 | Support page | Done - static support page with tier placeholders, FAQ, footer link, and landing CTA; no payments |
| C11 | UI/UX polish | Done - mobile responsiveness and navigation, accessibility (skip link, focus styles, contrast, labels and errors), consistent dates/empty states/buttons, CSS cleanup, docs, and regression tests |
| C12a | Password reset | Done - built-in Django password reset views, four templates, plain-text reset email, console backend locally, and env-driven SMTP configuration for later |
| C12d | Comment likes | Done - like/unlike on comments, like counts on post detail, and race-safe toggles with no notifications |
| C12b | Moderation system | Done - user content reports, staff moderation queue, hide/dismiss/delete actions, and hidden-content visibility rules |

## Tech stack

- Python 3.13 and Django 5.2 LTS
- SQLite for local development (simple, zero-config; also used by the free Render demo)
- WhiteNoise for static files in production
- Gunicorn as the production WSGI server on Render
- Pillow for optional post images and course cover uploads (`ImageField`, 5 MB maximum)
- Plain HTML templates, one hand-written CSS file, and one tiny vanilla JS file (`static/js/nav.js`) for the mobile nav toggle - no frontend framework, no CDN

## Project structure

```text
.
├── cyborgist/          # Project settings, root URLs, WSGI/ASGI entry points
├── core/               # Landing page, about/rules page, support page, sub-brand pages
├── accounts/           # Custom user/profile models, auth forms & views, profile pages
├── feed/               # Core feed: Post/Comment/Like models, views, forms, templates, guardrails
├── courses/            # Courses MVP: Course/Lesson models, views, forms, templates, guardrails
├── social/             # Follow system: Follow model, services, views, templates, tests
├── notifications/      # In-app notifications: Notification model, services, views, templates, tests
├── search/             # Public search: query form, view, templates, tests (model-free)
├── templates/          # Base template, custom 404/500 pages
├── static/css/         # Main stylesheet
├── static/js/          # Tiny vanilla mobile navigation toggle
├── build.sh            # Render build script
├── render.yaml         # Render Blueprint
├── DEPLOY.md           # Step-by-step Render deployment guide
├── requirements.txt
├── .env.example
└── ROADMAP.md
```

Each feature lives in its own Django app with its own models, views, URLs, templates, and tests. New phases (recommendations, and so on) should be added as new apps and mounted in `INSTALLED_APPS` and `cyborgist/urls.py` without changing the core.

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
| `/` | Landing page: overview, allowed topics, live modules, sub-brand links |
| `/about/` | About Cyborgist and the community content rules |
| `/support/` | Static support page with placeholder tiers and FAQ (no payments yet) |
| `/carender/` | Carender sub-brand page |
| `/caromputer/` | Caromputer sub-brand page |
| `/feed/` | Public feed of the latest posts (20 per page) |
| `/feed/following/` | Personal feed of posts from members you follow (login required, 20 per page) |
| `/feed/new/` | Create a post (login required) |
| `/feed/<int:pk>/` | Post detail |
| `/feed/<int:pk>/delete/` | Delete a post (POST only, author only) |
| `/feed/<int:pk>/like/` | Like/unlike toggle (POST only, login required) |
| `/feed/<int:post_pk>/comments/new/` | Add a comment to a post (POST only, login required) |
| `/feed/<int:post_pk>/comments/<int:comment_pk>/edit/` | Edit a comment (author or superuser) |
| `/feed/<int:post_pk>/comments/<int:comment_pk>/delete/` | Delete a comment (POST only; comment author, post author, or superuser) |
| `/feed/comments/<int:comment_pk>/like/` | Like/unlike a comment (POST only, login required) |
| `/feed/<int:post_pk>/comments/<int:parent_pk>/reply/` | Reply to a top-level comment (POST only, login required) |
| `/moderation/report/<type>/<id>/` | Report a post/comment/course/lesson (login required) |
| `/moderation/` | Staff moderation queue (staff/superuser) |
| `/moderation/<id>/hide/` | Hide reported content and resolve report (POST, staff) |
| `/moderation/<id>/dismiss/` | Dismiss report (POST, staff) |
| `/moderation/<id>/delete/` | Delete reported content and resolve report (GET confirm + POST, staff) |
| `/courses/` | Public list of published courses (20 per page) |
| `/courses/new/` | Create a course (login required, instructor or superuser only; others go to `/dashboard/become-instructor/`) |
| `/dashboard/` | Instructor dashboard: own courses, stats, create/edit/delete links (login required, instructor or superuser) |
| `/dashboard/become-instructor/` | Enable the instructor role on your account (login required; one POST button) |
| `/courses/<slug>/` | Course detail and ordered lesson list |
| `/courses/<slug>/edit/` | Edit a course (login required, author or superuser) |
| `/courses/<slug>/delete/` | Delete a course (POST only, author or superuser) |
| `/courses/<slug>/lessons/new/` | Add a lesson to a course (author or superuser) |
| `/courses/<slug>/lessons/<int:pk>/` | Lesson detail with optional video embed or link |
| `/courses/<slug>/lessons/<int:pk>/edit/` | Edit a lesson (author or superuser) |
| `/courses/<slug>/lessons/<int:pk>/delete/` | Delete a lesson (POST only, author or superuser) |
| `/social/follow/<username>/` | Follow/unfollow toggle (POST only, login required) |
| `/social/followers/<username>/` | Public list of members who follow a profile (20 per page) |
| `/social/following/<username>/` | Public list of members a profile follows (20 per page) |
| `/notifications/` | Signed-in member's notifications, newest first (20 per page) |
| `/notifications/<int:pk>/read/` | Mark one notification as read (POST only, login required) |
| `/notifications/mark-all-read/` | Mark all of the member's unread notifications as read (POST only, login required) |
| `/search/` | Public search across posts, published courses, and members (`all`, `posts`, `courses`, `users` tabs) |
| `/accounts/signup/` | Create an account |
| `/accounts/login/` | Login with email or username |
| `/accounts/logout/` | Logout (POST only) |
| `/accounts/password-reset/` | Request a password reset link by email |
| `/accounts/password-reset/done/` | "Check your email" confirmation |
| `/accounts/password-reset/<uidb64>/<token>/` | Password reset link from the email |
| `/accounts/password-reset/complete/` | Password reset success page |
| `/accounts/profile/` | Own profile (login required) |
| `/accounts/profile/edit/` | Edit own username and bio (login required) |
| `/accounts/u/<username>/` | Public profile (never shows email) |
| `/admin/` | Django admin |

## Auth (Phases C1 and C12a)

Authentication uses Django's built-in `django.contrib.auth` views and forms with custom templates. Since Phase C12a, members can request a password reset email; there are still no third-party auth packages, social login, or email verification at sign-up.

### How the user model works

The custom `accounts.User` keeps Django's default `USERNAME_FIELD = "username"` and adds a **unique, private email**. The username is therefore required at sign-up: it is the public handle and the profile URL (`/accounts/u/<username>/`). Emails are stored in lowercase and must be unique regardless of case. Usernames may not contain `@`, which keeps usernames and emails unambiguous.

Login accepts **either an email address or a username** plus password. `EmailOrUsernameAuthenticationForm` resolves an email to its username and then hands off to Django's normal `ModelBackend`.

### URLs

| URL | Name | Notes |
|-----|------|-------|
| `/accounts/signup/` | `accounts:signup` | Custom `SignUpView` + `SignUpForm` (email, username, password1, password2). Auto-logs in, creates the `Profile` via signal, redirects to `/accounts/profile/` |
| `/accounts/login/` | `accounts:login` | Built-in `LoginView` with `EmailOrUsernameAuthenticationForm`; redirects to `/accounts/profile/` by default |
| `/accounts/logout/` | `accounts:logout` | Built-in `LogoutView`; POST only (CSRF protected), redirects to `/` |
| `/accounts/password-reset/` | `accounts:password_reset` | Built-in `PasswordResetView`; accepts an email address and sends a reset link if an active account matches (case-insensitively) |
| `/accounts/password-reset/done/` | `accounts:password_reset_done` | Built-in `PasswordResetDoneView`; always shows "Check your email" so account existence is not revealed |
| `/accounts/password-reset/<uidb64>/<token>/` | `accounts:password_reset_confirm` | Built-in `PasswordResetConfirmView`; validates the token, then redirects to a token-free URL showing the new-password form. Invalid or expired links show a request-new-link message |
| `/accounts/password-reset/complete/` | `accounts:password_reset_complete` | Built-in `PasswordResetCompleteView`; confirms the password was set and links to login |
| `/accounts/profile/` | `accounts:profile` | Own profile: username, email, bio, joined date (`LoginRequiredMixin`) |
| `/accounts/profile/edit/` | `accounts:profile_edit` | Edit username and bio (`LoginRequiredMixin`) |
| `/accounts/u/<username>/` | `accounts:profile_public` | Public profile: username, bio, joined date only; email is never shown |

Settings: `LOGIN_URL = "/accounts/login/"`, `LOGIN_REDIRECT_URL = "/accounts/profile/"`, `LOGOUT_REDIRECT_URL = "/"`.

Profile data lives on `accounts.Profile` (`display_name`, `bio` up to 500 characters, timestamps); a profile is created automatically for every new user. The base navigation switches between "Sign up / Login" and "Profile / Logout" depending on whether the visitor is signed in. Logout is a POST form because Django 5's `LogoutView` rejects GET requests.

### Password reset (Phase C12a)

Password reset uses Django's built-in auth views and `PasswordResetForm` with no custom reset logic. The login page links to "Forgot your password?", and the four templates in `accounts/templates/accounts/` extend `base.html` using the existing auth form styles. The email templates live in `accounts/templates/accounts/emails/`: a single-line subject and a plain-text body containing the reset link.

Notable behavior:

- A valid email for an active account sends one message; unknown, inactive, or malformed emails never reveal whether an account exists (`done/` renders the same confirmation either way, and malformed input shows a normal form error).
- Password reset lookups use the unique email field case-insensitively.
- The `done/` and `complete/` URL patterns are declared before the `<uidb64>/<token>/` pattern so those literal paths are not captured as reset tokens.
- Reset links are single-use: after a successful password change the old link is invalid, and the new-password form is shown at a token-free `set-password/` URL.
- Password validation uses Django's configured validators (minimum length, common password, numeric-only, and similarity checks).
- **Local development:** the default email backend is Django's console backend, so reset emails (including the link) are printed in the `runserver` terminal. No mail server is required.
- **Future SMTP:** set `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` plus `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `EMAIL_USE_TLS` when a real mail provider is configured. Credentials are read only from environment variables and are never committed. See [.env.example](.env.example).
- Rate limiting on reset requests is not included in this phase.

## Feed (Phase C2)

The `feed` app provides a minimal public feed for short text posts and optional images.

| URL | Name | Notes |
|-----|------|-------|
| `/feed/` | `feed:list` | Public list of the latest posts, 20 per page, newest first. Each card shows the author link, category badge, body, optional image, date, like count, and a like/unlike button. Signed-in members also see "All" and "Following" tabs. |
| `/feed/following/` | `feed:following` | Login required. Personal feed of posts from followed members, 20 per page, newest first, using the same post card. |
| `/feed/new/` | `feed:create` | Login required. Fields: body (max 1000 characters), category, optional image. Redirects to the new post's detail page with a "Post created." message. |
| `/feed/<int:pk>/` | `feed:detail` | Public single-post view. Authors see a delete button for their own posts. |
| `/feed/<int:pk>/delete/` | `feed:delete` | POST only, login required, author only. Non-authors receive `403`; GET requests receive `405`. Redirects to `/feed/` with a "Post deleted." message. |
| `/feed/<int:pk>/like/` | `feed:like_toggle` | POST only, login required. Toggles the member's like and redirects back to a safe `next`/`Referer` URL, falling back to `/feed/`. GET never toggles a like. |

### Posts, likes, and guardrails

- `Post` belongs to `accounts.User` (`related_name="posts"`), defaults to the `general` category, orders newest first, and uses `ImageField(upload_to="posts/%Y/%m/")` for optional images.
- Allowed categories live in `feed/constants.py` as `POST_CATEGORIES`: Art, Science, Technology, Sports, Philosophy, Personal Development, and General. The same choices are enforced by the model field, and the create form rejects any other value.
- `Like` is unique per user and post via the database constraint `unique_like_per_user_post`. Feed and detail views annotate like counts (`Count("likes")`) and `select_related("author")` to avoid N+1 queries; like state for the signed-in viewer is fetched in one extra query per page. A like create is wrapped in `transaction.atomic()`; if a concurrent request inserts the same like first, the `IntegrityError` is treated as "already liked" and the request redirects normally instead of returning a 500.
- `feed/constants.py` also holds a small tuple of banned adult/sexual/nude terms and a helper. `PostForm.clean_body()` rejects matching text (case-insensitive, whole words/phrases) with "This content is not allowed on Cyborgist." This is a lightweight soft guardrail, not full moderation.
- The create page repeats the rule: no adult/sexual/nude content, and lists the six allowed topics. Images are not scanned automatically; the form tells members that forbidden imagery will be removed. Optional images larger than 5 MB are rejected with a friendly validation message.
- The old `feed:placeholder` URL name is kept as an alias for `/feed/` so links shipped with earlier-phase core and courses pages keep working without editing those apps.

### Media files

`MEDIA_URL = "/media/"` and `MEDIA_ROOT = BASE_DIR / "media"`; in local development (`DEBUG=True`) Django serves uploaded files from `/media/`, and `media/` is git-ignored. On Render the web disk is ephemeral: uploaded images will **not** persist across redeploys or restarts. That is expected for this demo; durable cloud storage (for example S3) is future work after the first online version.

## Courses (Phase C3)

The `courses` app provides a working courses MVP: signed-in members can add ordered lessons and optionally attach YouTube or Vimeo video links. Since Phase C9, creating a new course requires the instructor role; any signed-in member can enable it for free at `/dashboard/become-instructor/`. Enrollment and payments are not part of these phases.

| URL | Name | Notes |
|-----|------|-------|
| `/courses/` | `courses:list` | Public list of published courses, 20 per page, newest first. Each card shows title, category, truncated description, optional cover image, author link, and date. Unpublished courses never appear here. |
| `/courses/new/` | `courses:create` | Login required, instructor or superuser only. Non-instructors are redirected to `/dashboard/become-instructor/` with "You need to become an instructor to create courses. It's free." Fields: title, description (max 3000 characters), category, optional cover image, publish checkbox. Redirects to the new course with a "Course created." message. |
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
- Video links are embedded in an `<iframe>` only for allowlisted hosts (`youtube.com`, `youtube-nocookie.com`, `youtu.be`, `vimeo.com`, `player.vimeo.com`, including common subdomains). Common watch/short/embed links are converted to privacy-friendly embed player URLs (for example `youtube-nocookie.com/embed/<id>` and `player.vimeo.com/video/<id>`). Embeds use `loading="lazy"` and `allowfullscreen`. Every other URL is rendered as a plain link with `target="_blank"` and `rel="noopener noreferrer"`; arbitrary URLs are never auto-embedded. There are no video uploads in this phase.
- The old `courses:placeholder` URL name is kept as an alias for `/courses/` so links shipped with earlier-phase pages keep working without editing those apps.
- Course cover images are stored under the same local `media/` directory as post images, are limited to 5 MB with a friendly validation message, and share the ephemeral Render disk caveat above until a cloud storage backend is added in a future phase.

## Sub-brands (Phase C4)

The Carender (`/carender/`) and Caromputer (`/caromputer/`) placeholder pages have been polished in place: each has a "Coming soon" badge beside its name, a short non-committal introduction, and a "Backed by Cyborgist" footer with a link back to `/`. The landing page now presents both sub-brands as side-by-side cards with a one-line description and an "Explore" link. Carender and Caromputer remain separate projects; only these placeholder pages and links belong in this repository.

## Follow System (Phase C6)

The `social` app adds one-way follows between members without changing `accounts.User` (no methods are added to the user model). Follow data lives in `Follow`, and all mutations go through small helpers in `social/services.py`.

| URL | Name | Notes |
|-----|------|-------|
| `/social/follow/<username>/` | `social:follow_toggle` | POST only, login required. Toggles the signed-in member's follow of another member and redirects back to a safe `next`/`Referer` URL, falling back to the target's public profile. GET returns `405`; unknown usernames return `404`; self-follows redirect back with "You cannot follow yourself." and create no row. |
| `/social/followers/<username>/` | `social:followers_list` | Public paginated list (20 per page) of members following the profile. Shows initials avatars, profile links, and Follow/Unfollow buttons for signed-in viewers on other members' rows. Empty state: "No followers yet." |
| `/social/following/<username>/` | `social:following_list` | Public paginated list (20 per page) of members the profile follows, with the same row layout and buttons. Empty state: "Not following anyone yet." |
| `/feed/following/` | `feed:following` | Login required. Personal feed of posts by members the signed-in user follows, newest first, 20 per page, reusing the same post card. Excludes the user's own posts and unfollowed authors. Empty state links back to `/feed/`. |

### Model, services, and UI

- `Follow` links `follower` (`related_name="following_set"`) and `following` (`related_name="followers_set"`) to `accounts.User` with `on_delete=CASCADE`, a `created_at` timestamp, newest-first ordering, a unique `(follower, following)` constraint (`unique_follow_pair`), and a database check constraint against self-follows (`no_self_follow`).
- `social/services.py` holds `is_following`, `follow` (idempotent create; raises on self-follow), `unfollow` (idempotent delete), `toggle_follow` (returns the new state), `followers_count`, and `following_count`. Admins can browse follows in Django admin.
- Public profiles (`/accounts/u/<username>/`) and the signed-in member's own profile show follower/following counts linking to the two list pages. Public profiles show a Follow/Unfollow POST button to signed-in visitors other than the profile owner; it is hidden for anonymous visitors and on one's own profile. No follow button appears on the private profile page.
- The feed has plain-link "All" and "Following" tabs; "Following" is shown only to signed-in members. `/feed/` itself is unchanged for anonymous and signed-in readers.
- Follows are immediate and one-way. Follow requests, notifications, mutual-follow features, blocking, muting, and rate limiting are intentionally out of scope for this phase.

## Comments (Phase C7a)

Comments live in the existing `feed` app so they stay attached to posts. A post shows its comments oldest first on the post detail page, and feed cards display both like and comment counts.

| URL | Name | Notes |
|-----|------|-------|
| `/feed/<int:post_pk>/comments/new/` | `feed:comment_create` | POST only, login required. Valid comments redirect to the post detail with a `#comment-<id>` anchor and a "Comment posted." message. Invalid input re-renders the post detail with errors. |
| `/feed/<int:post_pk>/comments/<int:comment_pk>/edit/` | `feed:comment_edit` | GET shows a pre-filled form; POST saves. Login required; only the comment author or a superuser may edit, otherwise `403`. Redirects back to the comment anchor. |
| `/feed/<int:post_pk>/comments/<int:comment_pk>/delete/` | `feed:comment_delete` | POST only. Login required; the comment author, the post author (moderating their own post), or a superuser may delete. GET returns `405`; unrelated members get `403`. Redirects to the post detail with a "Comment deleted." message. |

### Model, form, and UI

- `Comment` belongs to `Post` (`related_name="comments"`) and `accounts.User` (`related_name="comments"`), stores `body`, has `created_at` and `updated_at` timestamps, and orders oldest first (`created_at`, `id`). Deleting a post or author cascades its comments.
- `CommentForm` exposes only `body`, limits it to 1000 characters, strips empty submissions, and reuses the banned-content helper from `feed/constants.py` (same message as posts: "This content is not allowed on Cyborgist.").
- The post detail page shows "Comments (N)", each comment's author link, timestamp, body, `id="comment-<pk>"` anchor, like count, and a Like/Unlike toggle for signed-in members. Edit/Delete controls remain available to permitted members. Signed-in members see an "Add a comment" form; anonymous visitors see "Log in to comment." with a login link. With no comments it shows "No comments yet."
- Feed and following-feed views annotate `like_count` and `comment_count` with `distinct=True` counts in one query, so post cards show accurate "N likes · N comments" stats linking to the post detail without N+1 queries.
- Comment threading/replies, comment likes, and edit history are intentionally out of scope for this phase.

## Comment Likes (Phase C12d)

Comment likes add lightweight reactions to comments, following the same toggle pattern as post likes.

- **Toggle:** signed-in members POST to `/feed/comments/<comment_id>/like/` (`feed:comment_like_toggle`). If the member has not liked the comment, a `CommentLike` row is created; if they already liked it, the row is deleted.
- **Race safety:** the toggle handles concurrent duplicate inserts with `transaction.atomic()` + `IntegrityError`, so a rapid double POST does not create duplicates or return a 500.
- **Redirect:** the toggle redirects back to the post detail page at `#comment-<id>` so the user lands on the comment they reacted to.
- **Permissions:** login is required (anonymous POST redirects to login), GET returns 405, missing comments return 404, and self-likes are allowed.
- **No notifications:** comment likes are intentionally lightweight and do not create notifications. This keeps the C7b notification model unchanged.
- **No N+1:** the post detail view annotates each comment with `like_count` and loads the current user's liked comment IDs for that post in one query, so rendering comments stays flat as comment count grows. Feed cards remain unchanged (comment count only, no comment-like aggregate).

## Notifications (Phase C7b)

The new `notifications` app provides in-app notifications when another member follows you, likes your post, or comments on your post. Delivery is in-app only; there are no emails, push notifications, websockets, or background workers.

| URL | Name | Notes |
|-----|------|-------|
| `/notifications/` | `notifications:list` | Login required. Lists the signed-in member's notifications newest first, 20 per page. Each row shows the actor, message, timestamp, a link to the target, and "Mark as read" when unread. Unread rows are visually distinct. "Mark all as read" appears at the top when there is unread activity. Empty state: "No notifications yet." |
| `/notifications/<int:pk>/read/` | `notifications:mark_read` | POST only, login required. Marks one of the member's own notifications as read and redirects back to the list. Other members' notifications return `404`; GET returns `405`. |
| `/notifications/mark-all-read/` | `notifications:mark_all_read` | POST only, login required. Marks all unread notifications for the signed-in member as read and redirects back to the list. GET returns `405`. |

### Model, services, wiring, and badge

- `Notification` stores `recipient` (`related_name="notifications"`), `actor` (`related_name="acted_notifications"`), a `verb` choice of `follow`, `like`, or `comment`, a `target_url` (up to 500 characters, no generic foreign key), a `message` (up to 300 characters), `is_read`, and `created_at`; it orders newest first. Deleting either user cascades their notifications.
- `notifications/services.py` holds `notify(recipient, actor, verb, target_url, message)` (returns `None` and skips self-notifications), `unread_count(user)`, `mark_read(notification)`, and `mark_all_read(user)`. Duplicate notifications are allowed for now; deduplication is future polish.
- Wiring uses explicit service calls rather than signals: `social.services.follow()` notifies the followed member only when a new follow row is created; the new-like branch of the feed like toggle notifies the post author; comment creation notifies the post author with a `#comment-<id>` target. Unliking, unfollowing, comment edits, and comment deletes neither create nor remove historical notifications.
- The logged-in navigation includes a "Notifications" link with an unread count such as "Notifications (3)" when there is unread activity, hidden at zero. Anonymous visitors do not see the link. The count comes from `notifications.context_processors.unread_notifications` (one count query per request) registered in the project template settings.
- Notification preferences, deletion, grouping, pagination beyond 20 rows, email/push delivery, and real-time updates are out of scope for this phase.

## Search (Phase C8)

The new `search` app adds simple public search across feed posts, published courses, and members. It has no models and no migrations; it only queries data owned by the existing apps. Anonymous and signed-in visitors can both use it, and a "Search" link is always visible in the main navigation.

| URL | Name | Notes |
|-----|------|-------|
| `/search/` | `search:home` | GET only. `q` is the search query and `type` is one of `all` (default), `posts`, `courses`, or `users`. Empty or whitespace-only `q` shows the hint "Search for posts, courses, or people." with no results. |

### Behavior and query rules

- `q` is stripped of surrounding whitespace and capped at 100 characters. Longer queries are rejected with the form error "Search query must be 100 characters or fewer." and show no results.
- An unknown or missing `type` is treated as `all`. All searches use Django `Q` objects and `icontains` lookups, so matching is case-insensitive and SQL-injection-safe (including queries containing quotes, `%`, underscores, or SQL fragments).
- **Posts:** matches `Post.body` and orders newest first. Results reuse the feed's `_post_card.html`, including like/comment counts and the signed-in visitor's like state.
- **Courses:** matches `Course.title` or `Course.description` and orders newest first. Only published courses are ever included; unpublished courses never appear in search, even for their author or a superuser.
- **Users:** matches `User.username` or the related `Profile.bio` and orders by username ascending. Each row has an initials avatar, a link to `/accounts/u/<username>/`, and the member's follower count.
- The `all` tab shows up to 5 posts, 5 courses, and 5 users with per-section counts, plus a "See all N results" link for any section with more than 5 matches. It has no pagination controls.
- The `posts`, `courses`, and `users` tabs paginate results 20 per page with Previous/Next and page-number links that preserve `q` and `type`. Out-of-range or non-numeric page numbers return `404`.
- Type tabs and the search form preserve the current query; the form keeps the active tab in a hidden `type` field. Empty result sets use "No results for '<q>'. Try a different search."
- Search suggestions/autocomplete, saved searches, history, analytics, ranking beyond newest/username order, fuzzy matching, and highlighting are out of scope for this phase. Comments, lessons, and notifications are not searched.

## Instructor Dashboard (Phase C9)

Phase C9 adds an instructor role to `accounts.User` and a dashboard for members who teach. Course creation is gated on the role, while editing and deleting existing courses and lessons is unchanged: their author or a superuser can still manage them, even if the author is not currently an instructor.

| URL | Name | Notes |
|-----|------|-------|
| `/dashboard/` | `courses:dashboard` | Login required. Non-instructors are redirected to `/dashboard/become-instructor/` with "You need to become an instructor to create courses. It's free." Instructors and superusers see "Instructor Dashboard", quick stats (`X courses · Y lessons · Z published`), a "Create new course" button, and only their own courses (published and drafts, newest first) with title link, category, Published/Draft badge, lesson count, last-updated time, Edit button, and a POST-only Delete form styled as a link. Empty state: "You haven't created any courses yet. Create your first course." with a "Create course" button. The course query uses `select_related("created_by")` and a `Count("lessons")` annotation to avoid N+1 queries. |
| `/dashboard/become-instructor/` | `courses:become_instructor` | Login required. GET explains the role and shows a single POST button, "Become an instructor". POST sets `is_instructor=True`, saves, and redirects to `/dashboard/` with "You're now an instructor. Create your first course." Instructors and superusers are redirected straight to `/dashboard/`. |

### Role, migrations, and navigation

- `accounts.User.is_instructor` is a `BooleanField(default=False)` added by schema migration `accounts/0002_user_is_instructor.py`. A separate data migration, `accounts/0003_backfill_instructors.py`, marks existing superusers and existing course authors (`courses_created`) as instructors; it is reversible as a no-op because the field is additive.
- `User.save()` automatically keeps superusers in the instructor role: saving a superuser with `is_instructor=False` sets it to `True` (including when `update_fields` is passed, where `"is_instructor"` is added).
- The course list page shows "New course" to signed-in instructors/superusers, "Become an instructor" to signed-in non-instructors, and the existing "Login to create" button to anonymous visitors.
- The main navigation shows a "Dashboard" link only to signed-in instructors/superusers. It is active on `/dashboard/` and `/dashboard/become-instructor/`.
- No new app or package was added. Enrollment, a student role, analytics, admin approval, revenue features, and public instructor profile pages are out of scope for this phase.


## Moderation (Phase C12b)

The `moderation` app adds lightweight community reporting and staff review.

- **Reports:** signed-in members can report a post, comment, course, or lesson with a short reason (max 500 chars). Duplicate pending reports by the same user for the same target are blocked; users can report again after a report is resolved or dismissed. Self-reports are allowed.
- **Queue:** staff/superusers review reports at `/moderation/` with Pending/Resolved/Dismissed/All filters and pagination. Each report shows reporter, target type/id, preview, reason, status, and resolver metadata.
- **Actions:** staff can Hide content, Dismiss a report, or Delete content (with confirmation). Hide/delete resolve the report and record `resolved_by`/`resolved_at`.
- **Visibility rules:** hidden posts/courses are excluded from public feed/course/search listings. Hidden post/course/lesson direct URLs return 404 for non-author/non-staff users; authors and staff can still open them and see a "[Hidden by moderator]" badge. Hidden comments are omitted for normal viewers on visible posts, while authors/staff/post authors see a placeholder on accessible detail pages. Instructors see a `[Hidden]` badge on hidden courses in their dashboard.
- **No extras yet:** no user bans/suspensions, no auto-hide thresholds, no moderator notifications, no appeals workflow.


## Comment Threading (Phase C12c)

The feed now supports **2-level comment threading** on post detail pages.

- **Structure:** top-level comments (`parent=None`) can have replies (`parent=<top-level comment>`). Reply-to-reply is rejected (max 2 levels).
- **Reply form:** signed-in users see an always-visible inline reply form under each top-level comment (no JS toggle). Replies do not have a reply form.
- **Anonymous users:** see a "Log in to reply" link under top-level comments.
- **Validation:** replies reuse the comment form rules (required, max 1000 chars, banned-content guardrails). Replies to hidden parent comments return 404.
- **Notifications:** replying notifies the parent comment author (if different from the replier) with verb `comment` and message "<username> replied to your comment", linking to `#comment-<reply_id>`. Self-replies do not notify. The post author is not separately notified by a reply unless they are the parent comment author.
- **Counts/visibility:** "Comments (N)" on post detail counts top-level comments + replies. Feed card comment counts include replies. Hidden-comment visibility rules still apply to replies.
- **Delete behavior:** deleting a top-level comment cascades to its replies (Django FK cascade). Deleting a reply removes only that reply.

## Support (Phase C10)

Phase C10 adds a static support page at `/support/` (URL name `core:support`) in the existing `core` app. It is public, has no models, forms, or migrations, and does not integrate any payment provider.

| URL | Name | Notes |
|-----|------|-------|
| `/support/` | `core:support` | Public static page. Shows the "Support Cyborgist" heading, the current Free tier, Supporter and Instructor cards marked "Coming soon" with disabled buttons, a short FAQ, and a note that all content is free during the current phase. |

- The page is a placeholder only: no payment SDKs, payment models, checkout forms, or premium gating are included.
- The site footer includes a "Support Cyborgist" link (not in the main navigation), marked active on `/support/`.
- The landing page includes a small "Support Cyborgist →" footer link to `/support/`.
- No pricing, dates, or payment features are promised; the copy stays intentionally non-committal.

## UI/UX Polish (Phase C11)

Phase C11 was a polish-only pass over every page at 375px. It added no models, migrations, views, URLs, apps, or packages, and did not change feature behavior.

- **Mobile responsiveness:** audited the landing page, feed (list, following, detail, create), courses (list, detail, lesson, forms), dashboard/become-instructor, profiles, follow lists, notifications, all search tabs, support, about, auth pages, and error pages at 375px. Fixed horizontal overflow, cramped touch targets (raised controls to at least 44px where practical), form alignment, long-word wrapping, and navigation wrapping.
- **Mobile navigation:** on screens up to 680px the primary navigation collapses behind a 44px "Menu" button when JavaScript is available. `static/js/nav.js` is tiny vanilla JS; it keeps `aria-expanded`, `aria-label`, and button text in sync, closes the menu when a link is clicked or Escape is pressed, and returns focus to the button on Escape. Without JavaScript the toggle stays hidden and the nav links wrap inline as before.
- **Accessibility:** `templates/base.html` now starts the body with `<a href="#main-content" class="skip-link">Skip to content</a>` and wraps page content in `<main id="main-content">`. The skip link is hidden until focused. All controls get a visible `:focus-visible` 2px outline with 2px offset (accent-bright on dark cards), form focus outlines are no longer removed, and `--ink-faint` was darkened to `#5f6a73` so muted text meets WCAG AA on light surfaces. Form templates output help/error IDs that match Django's `aria-describedby`; images keep meaningful `alt` text; icon-only controls have `aria-label`; reduced-motion support is preserved.
- **Visual consistency:** standardized button variants, disabled states, pagination disabled states, active feed/search tabs, empty states (shared `.empty-state` / `.empty-state-compact`), flash messages, and the dashboard delete control. Removed two unused legacy empty-state classes after confirming no template used them.
- **UX:** all templates use one date format, `"F j, Y"` (for example, "December 31, 2025"), with no relative times. The search page announces `Results for '<query>'`. Feed, following, courses, and search results include a pure-HTML "Back to top" link (`href="#top"`).
- **CSS organization:** `static/css/main.css` keeps its existing rules and palette but is documented at the top with sections for base, components, pages, and responsive styles; section comments and the responsive block were consolidated. No external CSS, JS framework, or CDN was introduced.

## Configuration

Settings are read from environment variables. See [.env.example](.env.example) for a template. The project does not load `.env` files itself; export the variables in your shell or set them in the hosting dashboard.

| Variable | Default | Purpose |
|----------|---------|---------|
| `DJANGO_DEBUG` | `True` | Set to `False` in production |
| `DJANGO_SECRET_KEY` | insecure dev key | Required when `DJANGO_DEBUG=False`; must be set to a secret value |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma-separated hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | empty | Comma-separated origins, e.g. `https://example.com` |
| `DJANGO_SECURE_SSL_REDIRECT` | `True` when `DEBUG=False` | Redirect HTTP to HTTPS |
| `DJANGO_SESSION_COOKIE_SECURE` | `True` when `DEBUG=False` | Send session cookie over HTTPS only |
| `DJANGO_CSRF_COOKIE_SECURE` | `True` when `DEBUG=False` | Send CSRF cookie over HTTPS only |
| `RENDER_EXTERNAL_HOSTNAME` | set by Render | Added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` automatically |
| `DJANGO_EMAIL_BACKEND` | `django.core.mail.backends.console.EmailBackend` | Email backend. The default prints reset emails to the terminal in local development; set an SMTP backend when a real mail provider is available |
| `DJANGO_DEFAULT_FROM_EMAIL` | `Cyborgist <noreply@cyborgist.local>` | Sender address for reset emails |
| `EMAIL_HOST` | empty | SMTP host; only used with an SMTP backend |
| `EMAIL_PORT` | `25` | SMTP port; only used with an SMTP backend |
| `EMAIL_HOST_USER` | empty | SMTP username; only used with an SMTP backend |
| `EMAIL_HOST_PASSWORD` | empty | SMTP password; only used with an SMTP backend. Never commit a real value |
| `EMAIL_USE_TLS` | `False` | Enable TLS for SMTP; only used with an SMTP backend |

When `DJANGO_DEBUG=False` the app refuses to start without a non-default `DJANGO_SECRET_KEY`, enables HTTPS redirect, secure cookies, and one-year HSTS (`SECURE_HSTS_SECONDS = 31536000`, include subdomains, preload), and trusts Render's `X-Forwarded-Proto: https` header via `SECURE_PROXY_SSL_HEADER`. `manage.py check --deploy` passes with `DEBUG=False` and a strong secret.

No environment variables are needed for local email: without overrides, password reset messages are printed to the console. SMTP settings are inert until `DJANGO_EMAIL_BACKEND` is switched to an SMTP backend.

## Running tests

```bash
python manage.py test
```

Tests live next to each app in `tests.py` and cover the landing page, the about/rules page, the Phase C4 sub-brand pages (200 responses, brand names, "Coming soon" badge, one-line description, "Backed by Cyborgist" footer, link back to `/`) and landing sub-brand cards (both names, descriptions, "Explore" links), the user/profile models, the Phase C1 auth flows (sign-up with duplicate email/username and password rules, login with email or username, logout, login-required redirects, profile display, public-profile privacy, profile editing, navigation states), the Phase C2 feed: model defaults/ordering/constraints, empty state, newest-first listing, pagination (20 per page), detail pages, post creation with category/body/banned-content validation, PNG image uploads, 5 MB image rejection, author-only POST deletion, like toggling, like race safety (double POST / unique constraint conflict), unique likes across users, redirect safety, and navigation smoke tests, the Phase C3 courses MVP: slug generation/collisions/stability, Course and Lesson models and ordering, published-only listing and pagination, published/unpublished course and lesson visibility, author/superuser management permissions, create/edit/delete flows with POST-only and `403`/`405` handling, form validation (categories, length limits, banned text in course and lesson fields), PNG cover uploads, 5 MB cover rejection, video embed host allowlist (including `youtube-nocookie.com` and `player.vimeo.com`) versus plain links, lazy/fullscreen iframe attributes, the `courses:placeholder` alias, and navigation active states, plus the Phase C5 custom 404/500 pages, the `check --deploy` clean run, and the placeholder profile/landing text updates, plus the Phase C6 follow system: Follow model constraints and ordering, follow service helpers, POST-only toggle behavior (login redirect, 404, 405, self-follow message, safe redirects), follower/following lists with pagination and empty states, the following feed with pagination and query efficiency, profile counts and Follow/Unfollow buttons, and the All/Following feed tabs, plus the Phase C7a comments: model ordering and cascades, form guardrails, comment creation with invalid re-render, author/superuser editing, moderation deletion permissions, detail-page comment controls and empty states, and feed-card comment counts without N+1 queries, plus the Phase C7b notifications: model fields/ordering/cascades, notification services and self-notification skipping, mark-read and mark-all-read behavior, explicit wiring for follow/like/comment (unlike/unfollow retain history, no duplicates on repeat follow, no self-notifications), notifications list rendering/pagination/empty state/ownership, mark-read and mark-all-read POST-only views and redirects, nav badge counts and hidden zero state, target URLs per verb, and the single-query context processor, plus the Phase C8 search: query parsing (trimming, empty hints, 100-character rejection error, invalid/missing type fallback, GET-only), post/course/user matching and ordering, published-only course visibility for anonymous/author/superuser viewers, user bio search and follower counts, all-view top-five sections and conditional "See all" links, type tabs preserving the query, search form prefill and hidden active tab, pagination links preserving `q`/`type`, page 2 results and 404 handling for invalid pages, nav Search link visibility and active state, and safety checks for special characters, script tags, and SQL injection attempts, plus the Phase C9 instructor role: `is_instructor` defaults, superuser auto-instructor save hook (including `update_fields`), data migration backfill for superusers and existing course authors, instructor-only course creation gate with redirect and message, course-list CTA branching, dashboard stats/own-course listing/ordering/empty state/query efficiency, become-instructor flow, Dashboard nav visibility and active state, unchanged author management of existing courses and lessons, and unchanged search/feed/published-course visibility, plus the Phase C10 support page: anonymous access at `/support/`, heading and intro copy, all three tier cards and descriptions, current Free tier without a button, two disabled "Coming soon" buttons, no payment form or payment SDK references, FAQ contents, bottom free-access note, footer support link and active state, landing-page footer CTA, and absence of the Support link from the main navigation, plus the Phase C11 polish checks: skip link and main landmark on public pages, single `h1`/main smoke tests on public and authenticated pages, accessible names for icon-only controls, matching form label/help/error IDs, search error alert wiring, `alt` text on every template image, accessible button names, active feed tabs, escaped search query summary, shared empty-state component, back-to-top anchors, pagination landmark and disabled states, consistent `F j, Y` dates across feed/comments/courses/search/notifications/dashboard, absence of relative-time filters, focus-visible/skip-link/reduced-motion CSS structure, WCAG AA contrast for light-background text tokens, 44px touch-target styles, JS/no-JS mobile nav CSS and script behavior, stylesheet section documentation and self-containment, removal of legacy empty-state classes, and unchanged follow/like/comment interactions, plus the Phase C12a password reset checks: login page reset link, reset form/done/complete pages, reset email delivery and single-line subject, case-insensitive email lookup, unknown/inactive/invalid email behavior, token-free redirect and valid reset form, successful password change and login with the new password, mismatched/weak password rejection, invalid token/uid and token reuse handling, no password change on GET, and one main landmark on reset pages, plus the Phase C12d comment-like checks: model creation/constraint/str, anonymous redirect, GET 405, 404, like/unlike toggle and anchor redirect, duplicate toggle safety, race-condition IntegrityError handling, no Django messages, no notification creation, logged-in/anonymous template rendering, liked/unliked button state, self-like, per-comment count rendering, invalid-comment rerender state preservation, flat query count as comments grow, comment like_count annotation, unchanged feed-card comment counts, and a full like/unlike integration flow, plus the Phase C12b moderation checks: report model/constraint/str, hidden-field defaults, login/404/validation for report submission, duplicate-pending-report handling, self-report, report links visibility, staff-only moderation queue and filters/pagination, hide/dismiss/delete actions with permissions/method checks, hidden-content visibility rules across feed/course/lesson/search/dashboard, and an end-to-end report-to-hide flow. plus the Phase C12c comment threading checks: parent/reply model defaults and related_name, cascade deletes (parent and post), reply creation auth/404/405/validation/hidden-parent/reply-to-reply rejection/anchor redirect, threaded template rendering and indentation, always-visible reply form for logged-in users on top-level comments only, anonymous login-to-reply link, comment counts including replies (detail and feed card), reply delete behavior, flat query count as replies grow, reply notifications (parent author notified, self-reply skipped, no double post-author notify), and liking replies. The suite has 640 tests; run it with the command above.

## Deploying to Render

Follow [DEPLOY.md](DEPLOY.md) for the human step-by-step guide. In short, the repository includes a Render Blueprint (`render.yaml`) and `build.sh`:

1. In Render, choose **New + → Blueprint** and select **only** the `Michaeldjangoer/Cyborgist-Platform` repository. This creates a brand-new free web service named `cyborgist`; do not edit any existing Render service.
2. Render reads `render.yaml`, creates the web service, generates `DJANGO_SECRET_KEY`, sets `DJANGO_DEBUG=False`, and supplies `DJANGO_ALLOWED_HOSTS` from the service's own `RENDER_EXTERNAL_HOSTNAME`.
3. The build runs `pip install -r requirements.txt`, `collectstatic --no-input`, and `migrate --no-input`; the service starts with `gunicorn cyborgist.wsgi:application`.
4. `RENDER_EXTERNAL_HOSTNAME` is detected automatically for `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
5. After the first deploy, the expected URL is <https://cyborgist.onrender.com>; replace the placeholder in [Live Demo](#live-demo) with the real URL.

SQLite is fine for the first demo, but Render's free instances have ephemeral disk, so the database resets on redeploy. Uploaded post images and course cover images under `media/` have the same limitation and disappear on redeploy. Moving to a managed Postgres database and persistent/cloud media storage is future work after the first online version and does not require changes to application code.

## Known Limitations

- **Render deployment is deferred:** the app is deploy-ready, but no public demo is live yet. The URL above is a placeholder; follow [DEPLOY.md](DEPLOY.md) when ready. On Render's free tier the SQLite database would be ephemeral and reset on redeploy or restart.
- **Local-only media:** post images and course covers are stored on the local `media/` filesystem (served by Django in development). There is no S3, Cloudinary, or other cloud storage backend yet, so uploads do not survive a Render redeploy.
- **Limited email:** password reset messages are the only emails sent. There is no email verification at sign-up, notification email, or digest. In local development reset messages print to the terminal via the console backend; real delivery requires configuring an SMTP backend and credentials.
- **No 2FA or reset rate limiting:** there is no two-factor authentication, and password reset requests are not rate limited yet.
- **No real payments:** the support page is a placeholder only; courses are free to view, and there is no checkout, enrollment, subscription billing, or instructor payout flow.
- **No moderation or user reporting:** the banned-content matcher in `feed/constants.py` is a lightweight word/phrase guardrail, not full moderation. Uploaded images are not scanned automatically, and there is no reporting flow, review queue, user blocking, or muting.
- **2-level comment threading:** top-level comments can have replies (one level deep). Reply-to-reply is blocked. Comment likes are supported on comments and replies. Deleting a top-level comment cascades to its replies; deletion is permanent.
- **No notification preferences:** notifications are in-app only for follows, likes, and comments; there are no email/push deliveries, preferences, digests, deletion, or grouping, and duplicate notifications are allowed.
- **No realtime/websockets:** there are no websockets, background workers, or live updates; pages refresh with normal requests.
- **Simple `icontains` search:** search covers post bodies, published course titles/descriptions, usernames, and profile bios using case-insensitive `icontains` lookups only. There is no ranking, relevance tuning, highlighting, fuzzy matching, autocomplete, saved searches, history, or analytics.
- **Follows are basic:** follow/unfollow is immediate; follow requests, blocking, muting, and rate limiting are not included yet.
- **Not included yet:** recommendations, instructor public profiles/analytics, enrollment, and real cloud media storage are future work (see [ROADMAP.md](ROADMAP.md)).

## Content rules

- **Allowed topics:** Art, Science, Technology, Sports, Philosophy, Personal Development.
- **Forbidden:** adult content, pornography, and any sexual or nude imagery, along with any feature that promotes or distributes them.
- **Sub-brands:** Carender and Caromputer are separate projects; only links and polished placeholder pages belong here.

## Roadmap

See [ROADMAP.md](ROADMAP.md) for phases C0-C11 (complete; public Render deployment deferred) and the extended C12+ phases (C12a complete; the remaining phases are planned).
