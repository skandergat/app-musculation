# LIFTELY — Release readiness & execution plan
Updated: 20 December 2026
Target branch: chore/expo-sdk-58-upgrade
Status: working release plan; not a certification or device-test report.

## Verified repository facts
- Expo SDK 58 migration is on `chore/expo-sdk-58-upgrade`, currently two commits ahead of `main`; draft PR #121 proposes it.
- Mobile is Expo Router / React Native / TypeScript. App areas include auth, workout session, exercise catalog, history, progression, templates, profile, settings, language and theme.
- API is Flask; production uses PostgreSQL via Supabase, API hosted on Render. App uses API rather than direct Supabase Data API.
- EAS has development, preview and production profiles; production API is explicitly configured. Preview intentionally requires a separate staging API and fails closed if missing or set to production.
- Privacy page template and account deletion web route exist, but the page explicitly stays incomplete/noindex until legal and provider retention details are configured.
- Store bundle IDs and EAS project ID are deliberately not selected; owner must choose and control these.
- No current SDK58 PR CI result or native device/build/store review result has been confirmed in this release pass.

## Release gates — must pass before public submission
1. **Code / CI:** PR #121 checks green; dependency install from lockfile; lint, TypeScript, translation check, preview-isolation test, Expo Doctor; backend tests and PostgreSQL CI; CodeQL/security checks; inspect any warnings and known issues.
2. **API / staging:** provision an isolated staging API and database with synthetic/test data only; configure EAS Preview API URL; verify account creation, email verification, login, reset, session expiry, workout CRUD, history, progression, templates, profile and account deletion. Never use production for destructive tests.
3. **Native builds / device QA:** choose confirmed permanent iOS bundle ID and Android package; link owner-controlled EAS project; confirm Apple/Google credentials; produce development/preview builds; install on real iPhone and Android; check deep links, email links, keyboard, safe areas, permissions, offline/error states, audio timer, image picker, persistence, app resume and fresh install.
4. **Privacy / legal:** identify controller and postal address; provide privacy contact; verify Render/Supabase/Brevo locations, DPA/subprocessor and transfer terms, service log and backup retention; confirm legal basis and rights process; publish complete privacy policy and account deletion web page; ensure in-app deletion; reconcile actual data flows with Apple App Privacy and Google Data Safety. Do not publish legal placeholders or guess answers.
5. **Store assets:** final name, subtitle, descriptions, keywords, support URL/email, privacy URL, age rating, screenshots for required device sizes, icon, feature claims and localization.
6. **Release operation:** version/build numbers, release notes, production environment secrets, production smoke tests, monitoring/log review, rollback procedure, reviewer demo credentials/instructions if required, submit builds, respond to reviewer requests, staged rollout and post-release crash/feedback monitoring.

## Functional QA matrix
- Install / first launch / splash / navigation / app resume
- Register, email verification, resend verification, login/logout, reset password
- Token persistence, expiry, invalid token, network timeout, server error
- Catalog load, search/filter if present, exercise selection and ordering
- Start / edit / finish / cancel workout; series and values persist correctly
- Timer and audio notification behavior; app background/foreground and device silent/audio modes
- History and progression consistency after session completion
- Template create/edit/start/delete; template changes must not mutate active/past sessions
- Profile fields and image picker permissions; data persists after restart
- FR/EN/AR/DE text, RTL layout for Arabic, theme light/dark
- Account deletion confirmation, API deletion and web deletion path
- No cross-account data exposure; no production data in preview
- Accessibility basics: labels, contrast, font scaling, touch targets
- Test slow/no internet, sleeping Render Free service, retry behavior and clear errors
- Verify no secret, token, personal data or database dump in logs/repository

## Store description draft — French
LIFTELY vous aide à suivre vos entraînements de musculation et de calisthenics.
Organisez vos séances, enregistrez vos exercices et vos séries, retrouvez votre historique et consultez vos données de progression. Créez des modèles de séances pour retrouver plus facilement votre routine.
Une interface pensée pour suivre votre entraînement, avec plusieurs langues et un choix de thème.
Les fonctionnalités disponibles dépendent de la version de l’application.

## Store description draft — English
LIFTELY helps you track your strength training and calisthenics workouts.
Organize your sessions, record exercises and sets, review your workout history, and follow your training data over time. Create workout templates to make your routine easier to reuse.
A workout-tracking experience with multiple languages and light or dark appearance.
Available features may vary by app version.

## Owner decisions / inputs required
- Legal controller name, postal address and privacy contact
- Confirmed app name/branding and permanent bundle/package IDs
- Apple Developer and Google Play developer accounts, owner-controlled credentials
- EAS project under owner account and chosen release channels
- Public support and privacy URLs
- Confirm real provider data locations, retention, backup behavior and terms
- Real devices and time for end-to-end acceptance
- Store screenshots and final approval of public claims

## Working estimates (not a promise)
- CI/code stabilization: 3–6 focused hours, assuming no major failures
- Staging setup and API checks: 4–8 hours, depending on owner access and hosting choice
- Native builds + real-device QA: 8–14 hours, plus build queue / device availability
- Privacy and store declarations: 4–8 hours, excluding legal decisions
- Store assets, copy and submission prep: 4–7 hours
- Regression/fixes/reviewer response reserve: 6–12 hours
Total: roughly 29–55 hours of hands-on work; store review time is separate and variable.

## Safety boundaries
- Do not merge SDK migration until checks and review pass.
- Do not run destructive tests against production.
- Do not invent legal identity, provider retention, privacy declarations or credentials.
- Do not create paid resources or submit apps without explicit owner approval.
- Treat this document as a checklist; boxes are not completed unless evidence is recorded.
