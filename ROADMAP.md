# Cyborgist – Initial Phased Roadmap

*(Expandable – Last updated: December 2026 — C0–C5 complete)*

**Temporary name:** Cyborgist  
**Short-term goal:** Have a working demo online on Render by the end of Dey (January).  
**Content scope:** Art, Science, Technology, Sports, Philosophy, and Personal Development only.  
**Explicitly forbidden:** Adult content, pornography, or any sexual/nude imagery.

## Vision & Architecture Principles

Cyborgist is planned as a combined platform that will gradually incorporate selected features from Twitter (short posts & discussions), Telegram (community feel), Instagram (visual posts), and YouTube (educational video/courses).

Because the feature set can become large over time, the codebase **must stay modular from day one**. Every major part (accounts, feed, courses, notifications, etc.) should live in its own Django app so new phases can be added without rewriting the core.

Carender and Caromputer are treated only as sub-brands. They will have simple placeholder pages and links. Their existing codebases must **not** be merged into this project.

## Near-term Phases (Priority) — Complete

All six near-term phases are complete and deployed-ready. The only remaining step is the human deployment described in [DEPLOY.md](DEPLOY.md).

| Phase | Title | Main Goal | Visible Result | Status |
|-------|-------|-----------|----------------|--------|
| **C0** | Project Foundation | Clean modular Django skeleton + Render-ready settings | Repo runs locally, basic landing page | Complete |
| **C1** | Auth & Basic Profile | Registration, login, logout, simple profile | Users can create accounts | Complete |
| **C2** | Core Feed | Text + image posts, basic like system | Main feed works | Complete |
| **C3** | Courses (MVP) | Course model + list & detail pages (no real payment yet) | Courses can be created and viewed | Complete |
| **C4** | Sub-brands | Simple pages for Carender and Caromputer | Sub-brands are visible and linked | Complete |
| **C5** | Polish + Deploy | Basic UI cleanup + prepare for Render deploy | Deploy-ready; public demo after human follows DEPLOY.md | Complete (deploy-ready) |

### C5 completion notes

- Light UI polish: consistent button variants, typography/spacing, and 375px mobile stacking for navigation, feed, course cards, forms, and sub-brand pages.
- Custom `templates/404.html` and `templates/500.html` pages extending `base.html`, each with a home link.
- Deferred polish: 5 MB image/cover guard, like-toggle race safety, `youtube-nocookie.com` + `player.vimeo.com` embed support, lazy/fullscreen iframes.
- Production settings: env-driven `DEBUG`, required strong `SECRET_KEY`, Render hostname support, HTTPS/HSTS/cookie security, `check --deploy` clean with `DEBUG=False`, `collectstatic` verified.
- Render Blueprint (`render.yaml`, free `cyborgist` web service) and `build.sh` verified; `DEPLOY.md` added; README updated with Live Demo placeholder and Known Limitations.
- Out of scope for C5 (kept for later): comments, follows, search, notifications, payments, instructor roles, email, cloud media storage, real deployment (human step).

## Later Phases (After first online version)

- **C6** – Follow system
- **C7** – Comments + simple notifications
- **C8** – Search
- **C9** – Instructor dashboard (course upload)
- **C10** – Payment placeholders
- **C11** – UI/UX & mobile improvements
- Additional phases can be added freely thanks to the modular structure.

## Rules for All Phases

- Keep apps separated and focused.
- Write tests for every new feature.
- Prefer simple, readable code over premature optimization.
- Never add adult content or related features.
- Do not merge Carender or Caromputer codebases.
- Always leave the architecture open for future expansion.
