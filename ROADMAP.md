# Cyborgist - Initial Phased Roadmap

*(Expandable - Last updated: December 2026 - C0-C11 complete; C5 public Render deployment deferred)*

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

## Post-Roadmap / Future Phases

These are candidates after the initial C0-C11 roadmap; none are scheduled yet.

- **Password reset:** token-based reset flow with email delivery (requires email backend).
- **Moderation and user reporting:** report forms, moderation queue, user blocking/muting, image review workflow.
- **Comment threading and likes:** replies/nesting, comment likes, optional edit history.
- **Notification preferences:** per-member controls for follows, likes, comments, and email/push delivery settings.
- **Email notifications:** verification, password reset, and optional activity digests via an email provider.
- **Search ranking and highlighting:** relevance ordering, result excerpts/highlighting, suggestions, saved searches/history.
- **Real payments (Stripe?):** paid support tiers or course checkout, webhooks, receipts, and instructor payouts.
- **Media storage (S3/Cloudinary):** durable cloud storage for post images and course covers that survives Render redeploys.
- **Render deployment:** run the human steps in [DEPLOY.md](DEPLOY.md) to publish the live demo on Render's free tier and replace the placeholder URL in README.
- **Two-factor authentication (2FA):** optional TOTP/backup codes for account security.
- **Real-time notifications/websockets:** live badge updates and background delivery workers.

## Rules for All Phases

- Keep apps separated and focused.
- Write tests for every new feature.
- Prefer simple, readable code over premature optimization.
- Never add adult content or related features.
- Do not merge Carender or Caromputer codebases.
- Always leave the architecture open for future expansion.
