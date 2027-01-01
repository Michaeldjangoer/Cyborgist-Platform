# Cyborgist - Initial Phased Roadmap

*(Expandable - Last updated: January 2027 - C0-C11, C12a, and C12d complete; C5 public Render deployment deferred)*

**Temporary name:** Cyborgist

**Short-term goal:** Have a working demo online on Render by the end of December 2026 (January at the latest). The app is deploy-ready; public deployment is deferred until the human deploy steps in [DEPLOY.md](DEPLOY.md) are run.

**Content scope:** Art, Science, Technology, Sports, Philosophy, and Personal Development only.

**Explicitly forbidden:** Adult content, pornography, or any sexual/nude imagery.

## Vision & Architecture Principles

Cyborgist is planned as a combined platform that will gradually incorporate selected features from Twitter (short posts & discussions), Telegram (community feel), Instagram (visual posts), and YouTube (educational video/courses).

Because the feature set can become large over time, the codebase **must stay modular from day one**. Every major part (accounts, feed, courses, notifications, etc.) should live in its own Django app so new phases can be added without rewriting the core.

Carender and Caromputer are treated only as sub-brands. They will have simple placeholder pages and links. Their existing codebases must **not** be merged into this project.

## Near-term Phases (Priority) - Complete

All six near-term phases are complete and deploy-ready. The only remaining step is the human deployment described in [DEPLOY.md](DEPLOY.md), which is deferred for now.

| Phase | Title | Main Goal | Visible Result | Status |
|-------|-------|-----------|----------------|--------|
| **C0** | Project Foundation | Clean modular Django skeleton + Render-ready settings | Repo runs locally, basic landing page | Complete |
| **C1** | Auth & Basic Profile | Registration, login, logout, simple profile | Users can create accounts | Complete |
| **C2** | Core Feed | Text + image posts, basic like system | Main feed works | Complete |
| **C3** | Courses (MVP) | Course model + list & detail pages (no real payment yet) | Courses can be created and viewed | Complete |
| **C4** | Sub-brands | Simple pages for Carender and Caromputer | Sub-brands are visible and linked | Complete |
| **C5** | Polish + Deploy | Basic UI cleanup + prepare for Render deploy | Deploy-ready; public demo after human follows DEPLOY.md | Complete (deploy-ready; public Render deployment deferred) |

### C5 completion notes

- Light UI polish: consistent button variants, typography/spacing, and 375px mobile stacking for navigation, feed, course cards, forms, and sub-brand pages.
- Custom `templates/404.html` and `templates/500.html` pages extending `base.html`, each with a home link.
- Deferred polish: 5 MB image/cover guard, like-toggle race safety, `youtube-nocookie.com` + `player.vimeo.com` embed support, lazy/fullscreen iframes.
- Production settings: env-driven `DEBUG`, required strong `SECRET_KEY`, Render hostname support, HTTPS/HSTS/cookie security, `check --deploy` clean with `DEBUG=False`, `collectstatic` verified.
- Render Blueprint (`render.yaml`, free `cyborgist` web service) and `build.sh` verified; `DEPLOY.md` added; README updated with Live Demo placeholder and Known Limitations.
- Out of scope for C5 (kept for later): comments, follows, search, notifications, payments, instructor roles, email, cloud media storage, real deployment (human step).

## Later Phases (C6-C11) - Complete

All later initial phases are complete. C6-C11 added features without changing the modular app structure.

| Phase | Title | Main Goal | Visible Result | Status |
|-------|-------|-----------|----------------|--------|
| **C6** | Follow System | One-way follows between members | Follow/unfollow, follower/following lists, following feed | Complete |
| **C7** | Comments + Notifications | Comments on posts and in-app notifications | Comment create/edit/delete, unread badges, notification list | Complete |
| **C8** | Search | Public search across posts, courses, and members | Search page with All/Posts/Courses/Users tabs and pagination | Complete |
| **C9** | Instructor Dashboard | Instructor role and course creation gate | Dashboard for own courses, become-instructor flow | Complete |
| **C10** | Support Page | Static support page (placeholder only, no payments) | Free tier, coming-soon tiers, FAQ, footer link, landing CTA | Complete |
| **C11** | UI/UX Polish | Mobile responsiveness, accessibility, consistency, CSS cleanup, docs, tests | 375px audit fixes, mobile nav toggle, skip link/focus/contrast, consistent dates and empty states, updated README/ROADMAP | Complete |

### C11 completion notes

- No new models, migrations, views, URLs, apps, or packages; feature behavior is unchanged.
- Mobile responsiveness: audited public and signed-in pages at 375px; fixed horizontal overflow, touch targets (44px minimum where practical), form alignment, and nav wrapping.
- Mobile navigation: 44px Menu toggle up to 680px with tiny vanilla `static/js/nav.js`; `aria-expanded`/`aria-label` synced, closes on link click and Escape; JS-disabled fallback shows wrapped links.
- Accessibility: skip link first in body, `<main id="main-content">`, visible `:focus-visible` outline, WCAG AA contrast fix for `--ink-faint`, matching form help/error IDs, meaningful image `alt`, `aria-label` on icon-only controls, reduced-motion preserved.
- Consistency and UX: `"F j, Y"` dates everywhere, clear active feed/search tabs, shared empty states, search query summary ("Results for '...'"), HTML "Back to top" links on long pages, consistent buttons/pagination/messages.
- CSS cleanup and organization: documented top-level sections (base, components, pages, responsive); removed confirmed unused legacy empty-state classes; no palette redesign and no frameworks/CDN.
- Documentation and tests: README C11 section and honest Known Limitations; ROADMAP updated; 23 new C11 regression tests (531 total).

## Extended Phases (C12+)

| Phase | Title | Main Goal | Visible Result | Status |
|-------|-------|-----------|----------------|--------|
| **C12a** | Password Reset | Email-based password reset flow using Django built-in auth views | Users can recover forgotten passwords | Complete |
| **C12d** | Comment Likes | Like/unlike comments, consistent with post likes | Comments get lightweight reactions | Complete |
| **C12b** | Moderation System | User reporting + staff review queue + content hiding | Public content can be moderated | Complete |
| **C12c** | Comment Threading | Nested replies to comments (2 levels max) | Discussions become readable | Complete |
| **C12e** | Notification Preferences | Per-user toggles for follow/like/comment notifications | Users control notification noise | Planned |
| **C12f** | Cloud Media Storage | Move uploaded images from local filesystem to cloud storage | Images survive redeploys | Planned |
| **C12g** | Search Ranking + Highlighting | Relevance scoring + match highlighting in search results | Search results become more useful | Planned |

**Deferred from initial roadmap:**
| Phase | Title | Status |
|-------|-------|--------|
| **C5-deploy** | Deploy to Render | Deferred — deploy when ready |

### C12a completion notes

- Built-in Django auth views (`PasswordResetView`, `PasswordResetDoneView`, `PasswordResetConfirmView`, `PasswordResetCompleteView`) wired under `/accounts/password-reset/`; no custom reset logic.
- Four page templates and two plain-text email templates added; login page links to the reset form; `done/` and `complete/` routes are ordered before the `<uidb64>/<token>/` route.
- Environment-driven email settings added: console backend by default locally, `DJANGO_EMAIL_BACKEND`/`DJANGO_DEFAULT_FROM_EMAIL` and optional SMTP variables (documented in `.env.example`), no hardcoded credentials.
- Reset lookups work case-insensitively on the unique email field; unknown/inactive emails get the same confirmation without sending mail; invalid or expired links show a request-new-link message; tokens are single-use.
- No new models, migrations, apps, or packages. 20 new tests added (551 total); README updated with password reset docs, config, and revised limitations.

### Phase Details

**C12a — Password Reset (Complete)**
- **Goal:** Users who forget their password can recover via email-based reset link.
- **Scope:**
  - Django built-in password reset views (`PasswordResetView`, `PasswordResetDoneView`, `PasswordResetConfirmView`, `PasswordResetCompleteView`)
  - 4 page templates (request form, "check your email" confirmation, set-new-password form, success page)
  - 2 email templates (subject + body, plain text + optional HTML)
  - URL pattern under `/accounts/password-reset/`
  - "Forgot password?" link on login page
  - Local dev: console email backend (`django.core.mail.backends.console.EmailBackend`) — reset link appears in terminal
  - Env-var switch for real SMTP (documented for future deploy)
  - Rate limiting: not required this phase (note as future polish)
- **Tests:** 20 implemented (551 total) — form validation, view redirects, token generation, email rendering, invalid token handling
- **Risk:** Low (Django's built-in auth views do 90% of the work)
- **Known Limitations after:** No rate limiting on reset attempts; no email verification on signup (separate concern)

**C12d — Comment Likes (Complete)**
- **Goal:** Lightweight reactions on comments, consistent with post likes.
- **Scope (implemented):**
  - `CommentLike` model in `feed`: `comment` FK (`related_name="likes"`), `user` FK (`related_name="comment_likes"`), `created_at`, unique constraint (one like per user per comment)
  - Like/unlike button on each comment in post detail (signed-in users), like count visible to all
  - Like count annotation and liked-comment ID preload on post detail (no N+1); feed card comment counts unchanged
  - POST-only toggle at `/feed/comments/<comment_pk>/like/` (`feed:comment_like_toggle`), race-safe via `transaction.atomic()` + `IntegrityError`, redirect to `#comment-<id>`
  - No Django messages and no notifications for comment likes (intentional lightweight choice)
- **Tests:** 23 added (574 total) - model constraint/str, toggle/auth/404/405/race, template/context, N+1/query shape, no notification, integration
- **Risk:** Low (same pattern as C2 post likes)
- **Known Limitations after:** No like notifications for comments (future polish); no comment-like aggregate on feed cards

**C12b — Moderation System (Complete)**
- **Goal:** Users can report content; staff can review and hide/delete.
- **Scope (implemented):**
  - New app `moderation`
  - `Report` model: reporter FK, content_type/content_id target, reason, status (pending/resolved/dismissed), timestamps, resolver fields, unique pending report per reporter+target
  - `is_hidden` boolean field added to `Post`, `Comment`, `Course`, `Lesson` (migrations in `feed` and `courses`)
  - Report form at `/moderation/report/<type>/<id>/` (login required) with duplicate-pending guard and validation
  - Report links on post detail, comment row, course detail, lesson detail (logged-in users)
  - Moderation queue at `/moderation/` (staff/superuser only) with pending/resolved/dismissed/all filters and pagination
  - Actions: Hide content, Dismiss report, Delete content (confirm + POST)
  - Hidden content rules: hidden posts/courses excluded from feed/following/course list/search; hidden post/course/lesson direct URLs 404 for non-author/non-staff; author/staff can view with "[Hidden by moderator]" badge; hidden comments omitted for normal viewers and shown as placeholder to author/staff/post-author context; dashboard shows `[Hidden]` badge
- **Tests:** 38 added (612 total) - model/constraint, submission/permissions/validation, template links, queue/actions, visibility rules, end-to-end report->hide
- **Risk:** Medium (touched feed/courses/search visibility filters and templates)
- **Known Limitations after:** No auto-moderation, no user suspension/bans, no appeal process, no moderator notifications

**C12c — Comment Threading (Complete)**
- **Goal:** Nested replies to comments (2 levels max - top-level comment + replies).
- **Scope (implemented):**
  - Added `parent` self-FK to `Comment` (`feed/migrations/0005_comment_parent.py`)
  - New POST-only endpoint `/feed/<post_pk>/comments/<parent_pk>/reply/` with login/404/hidden-parent/reply-to-reply validation
  - Threaded post-detail rendering: top-level comments oldest-first, replies indented oldest-first; comment count includes replies
  - Inline always-visible reply form under top-level comments for logged-in users; "Log in to reply" for anonymous users
  - Reply notifications: parent comment author notified (`comment` verb, "replied to your comment"), self-reply skipped
  - Deleting a top-level comment cascades to replies
- **Tests:** 28 added (640 total) - model/cascade, reply creation/validation, templates, counts, deletes, query stability, notifications, reply likes
- **Risk:** Medium (template/context/query changes)
- **Known Limitations after:** Max 2 levels; no reply pagination/load-more; no edit history

**C12e — Notification Preferences**
- **Goal:** Users control which notification types they receive.
- **Scope:**
  - `NotificationPreference` model in `notifications` app: `user` FK, `notify_on_follow`, `notify_on_like`, `notify_on_comment` (all booleans, default True)
  - Settings page at `/notifications/settings/` with checkboxes
  - `notify()` service checks preference before creating notification
  - Link to settings from notifications list page
- **Tests:** ~20 — model defaults, toggle behavior, notify() respects preferences, self-notification still skipped
- **Risk:** Low (small model, small view, small template)
- **Known Limitations after:** No per-user mute for specific users; no digest / batch options

**C12f — Cloud Media Storage**
- **Goal:** Move uploaded images from local `media/` to permanent cloud storage (Cloudinary free tier or AWS S3 free tier).
- **Scope:**
  - Add `django-storages` + `boto3` (S3) or `cloudinary` (Cloudinary) to requirements
  - Configure `DEFAULT_FILE_STORAGE` to use cloud backend when env vars present; fall back to local filesystem for local dev
  - Env vars for credentials (documented in `.env.example`)
  - Migration: existing local images can start fresh (no migration required for demo)
  - Documentation in `README.md` + `DEPLOY.md`
- **Tests:** ~10 (mostly mocked — don't hit real cloud storage in tests)
- **Risk:** Medium-High (requires external account setup; could break locally if misconfigured)
- **Recommended ordering:** Do this AFTER deployment decision (C5-deploy) — local dev doesn't need it
- **Known Limitations after:** Free tier has storage/bandwidth limits; no CDN optimization

**C12g — Search Ranking + Highlighting**
- **Goal:** Better search UX — highlight matched text, sort by relevance.
- **Scope:**
  - Highlight helper: wrap matched substrings in `<mark>` (safe — HTML-escape the query before matching)
  - Relevance scoring: title match > body match; exact match > partial
  - Update search views to use relevance ordering where applicable
  - Preserve existing `icontains` fallback for simple queries
- **Tests:** ~15 — highlight output, relevance ordering, special char safety
- **Risk:** Low (pure view/template logic)
- **Known Limitations after:** No fuzzy matching; no semantic search; no full-text index

### Recommended Order

1. **C12a (Password Reset)** — Complete; biggest real-world gap; low risk; fixes Known Limitation
2. **C12d (Comment Likes)** — Complete (small, consistent with post-like pattern)
3. **C12b (Moderation System)** — Complete (reporting + staff queue + hidden-content enforcement)
4. **C12c (Comment Threading)** — Complete (2-level replies, notifications, cascade delete)
5. **C12e (Notification Preferences)** — reduces notification noise; small
6. **C12g (Search Ranking + Highlighting)** — UX improvement; low priority
7. **C12f (Cloud Media Storage)** — defer until deploy decision

### Rules for Extended Phases

Same rules as C0–C11 apply:

- Keep apps separated and focused.
- Write tests for every new feature.
- Prefer simple, readable code over premature optimization.
- Never add adult content or related features.
- Do not merge Carender or Caromputer codebases.
- Always leave the architecture open for future expansion.
- Deployment to Render remains deferred until explicitly requested.
- Every phase is shipped locally first; deploy is a separate decision.

## Rules for All Phases

- Keep apps separated and focused.
- Write tests for every new feature.
- Prefer simple, readable code over premature optimization.
- Never add adult content or related features.
- Do not merge Carender or Caromputer codebases.
- Always leave the architecture open for future expansion.
