# LIFTELY — dossier de reprise, audit et état des tâches

**Date de référence : 2 janvier 2027**  
**Dépôt :** https://github.com/skandergat/app-musculation  
**Branche de travail mobile :** `chore/expo-sdk-58-upgrade`  
**Branche de ce dossier :** `docs/liftely-handover-audit-20270102`  
**Confidentialité :** ce document contient des identifiants de ressources et des URL, jamais de mots de passe, clés API, tokens, DSN ou secrets.

> Les statuts « vérifié » sont liés aux preuves indiquées et à leur date. Les points non vérifiés ne doivent pas être considérés comme terminés.

## 1. Résumé exécutif

- Le site public Render `liftely-site` est configuré sur la branche `site/liftely-landing`, racine `website/`. Le déploiement Render le plus récent est **Live** : commit `2df07f12094077cdb49629ceb11550bace6d725d`, terminé le 2 janvier 2027 à 12:59:20 UTC.
- La page `website/index.html` publiée contient une galerie de trois captures intégrées comme images JPEG encodées en data URI (Base64). Les trois éléments ont un texte alternatif et une légende. Il n'y a pas de fichiers séparés `website/assets/` sur la branche du site : les images sont embarquées dans le HTML.
- La PR mobile/visuelle **#132** est fusionnée dans `chore/expo-sdk-58-upgrade` au commit `ff2e2a95017401b6c0ac72d020f8524a45ac5ce2`. Elle comprend l'accueil, la séance, la progression, les écrans d'authentification et les références visuelles, sans modification backend ni SQL.
- La PR **#121** qui propose la migration SDK 58 vers `main` est encore ouverte. Ne pas confondre branche de développement et branche de production : `main` reste la branche de production.
- Validations rapportées et/ou vérifiées le 2 janvier : Expo Doctor 20/20, TypeScript sans erreur, audit npm 0 vulnérabilité après correctifs, export Expo iOS/Android/Web réussi, CI du commit #132 verte sur les cinq checks retournés. Cela ne remplace pas l'acceptation sur appareils iOS/Android.
- Tests Android manuels : historique et données affichées corrects, recherche d'exercices fonctionnelle, profil et paramètres validés. Modification et suppression d'une séance terminée restent non disponibles ou défectueuses. Un décalage d'une journée sur certaines dates historiques est à diagnostiquer.
- Un problème de connexion/inscription Android `fetch failed` a été signalé et reste à investiguer. Ne pas marquer le parcours inscription comme validé sur cette seule base.
- La checklist officielle comporte 66 tâches. Le dernier état retrouvé indique 15 tâches cochées et 51 restantes. Les intitulés originaux complets n'ont pas été retrouvés dans les éléments consultables au moment de la rédaction ; ils ne sont volontairement pas reconstitués par invention. Les identifiants cochés sont listés en section 12.

## 2. Liens et consoles

| Élément | URL |
|---|---|
| Dépôt GitHub | https://github.com/skandergat/app-musculation |
| GitHub Actions | https://github.com/skandergat/app-musculation/actions |
| PR #121 — migration Expo SDK 58 | https://github.com/skandergat/app-musculation/pull/121 |
| PR #132 — refonte visuelle et références | https://github.com/skandergat/app-musculation/pull/132 |
| Site public | https://liftely-site.onrender.com/ |
| Console Render | https://dashboard.render.com |
| Site Render `liftely-site` | https://dashboard.render.com/static/srv-dck0r0e1egvs73d5jgg0 |
| API production | https://liftely-api.onrender.com |
| Santé API production | https://liftely-api.onrender.com/health |
| Catalogue API production | https://liftely-api.onrender.com/exercices |
| API staging | https://liftely-api-staging.onrender.com |
| Santé API staging | https://liftely-api-staging.onrender.com/health |
| Service API production Render | https://dashboard.render.com/web/srv-datfsp5g1s2s7397nfe0 |
| Service API staging Render | https://dashboard.render.com/web/srv-dbs5nbmc6qcc7388b550 |
| Supabase organisation | https://supabase.com/dashboard/org/zytzwinmdtkzyttdtyuc |
| Supabase projet LIFTELY | https://supabase.com/dashboard/project/hzeggvylikhxpktbznqf |
| Contact affiché sur le site | mailto:hello@liftely.app |

**Important — e-mail :** `hello@liftely.app` est explicitement marqué comme adresse provisoire dans le site. Ne pas la présenter comme boîte opérationnelle tant que le propriétaire n'a pas confirmé la réception, l'accès et la gestion du domaine. L'expéditeur transactionnel Brevo est une configuration distincte ; son adresse effective doit être vérifiée dans le compte Brevo/Render, sans recopier de secret.

## 3. Hébergement et configuration observée

### Render

| Service | ID | Branche | Racine | Région / plan | Auto-deploy |
|---|---|---|---|---|---|
| `liftely-site` | `srv-dck0r0e1egvs73d5jgg0` | `site/liftely-landing` | `website` | Static site | Oui, à chaque commit |
| `liftely-api` | `srv-datfsp5g1s2s7397nfe0` | `main` | `backend/` | Oregon / Free | Oui, après checks |
| `liftely-api-staging` | `srv-dbs5nbmc6qcc7388b550` | `chore/staging-supabase-bootstrap` | racine dépôt | Frankfurt / Free | Non |

Le site utilise `website/index.html`, `website/robots.txt` et `website/sitemap.xml`, sans étape de build, avec `publishPath: .`. L'auto-deploy est actif ; un commit poussé sur `site/liftely-landing` déclenche le déploiement automatiquement. Le dernier déploiement observé est Live.

API production : build `pip install -r requirements.txt` dans `backend/`, start `gunicorn --bind 0.0.0.0:$PORT app:app`, health check `/health`.  
API staging : build `pip install -r backend/requirements.txt`, start `gunicorn --chdir backend --bind 0.0.0.0:$PORT app:app`, health check `/health`.

### Supabase

- Projet : `liftely`, ref `hzeggvylikhxpktbznqf`.
- PostgreSQL 17.x, région Londres (`eu-west-2`) d'après les documents d'exploitation.
- API Render production en Oregon : latence inter-région à prendre en compte.
- Le plan Free n'inclut pas les sauvegardes quotidiennes automatiques ni PITR payant. Le statut réel des sauvegardes et la dernière restauration doivent être vérifiés avant une opération risquée.

## 4. Architecture et cartographie du code

Architecture : application Expo / React Native / TypeScript → API Flask en HTTPS avec Bearer token → PostgreSQL Supabase en production ou SQLite local. Le mobile ne doit pas appeler directement la Supabase Data API. L'authentification est implémentée dans Flask et n'est pas Supabase Auth.

### Mobile — chemins principaux

- `mobile/src/app/_layout.tsx` : providers, garde d'authentification et navigation.
- `mobile/src/app/(auth)/connexion.tsx`, `inscription.tsx`, `mot-de-passe-oublie.tsx` : authentification.
- `mobile/src/app/(app)/index.tsx` : accueil / catalogue.
- `mobile/src/app/(app)/seance.tsx` : séance active et séries.
- `mobile/src/app/(app)/historique.tsx` : historique.
- `mobile/src/app/(app)/progression.tsx` : progression.
- `mobile/src/app/(app)/templates.tsx` : modèles.
- `mobile/src/app/(app)/profil.tsx` : profil.
- `mobile/src/app/(app)/parametres.tsx` : paramètres.
- `mobile/src/context/AuthContext.tsx` : session, login, inscription, logout, suppression.
- `mobile/src/context/I18nContext.tsx` : FR / EN / DE / AR.
- `mobile/src/context/ColorSchemeContext.tsx` : thème clair/sombre.
- `mobile/src/config/api.ts` : choix et validation de l'URL API, timeout réseau.
- `mobile/src/constants/theme.ts` : tokens visuels.
- `mobile/eas.json` : profils development, preview, production.

### Backend — chemins principaux

- `backend/app.py` : API Flask, routes, authentification, logique métier, e-mails, pages publiques.
- `backend/db_compat.py` : adaptateur SQLite / PostgreSQL.
- `backend/postgres_schema.sql` : schéma PostgreSQL.
- `backend/migration_preflight.py` et `backend/migrate_sqlite_to_postgres.py` : migration contrôlée.
- `backend/account_lifecycle_smoke.py`, `account_isolation_smoke.py`, `security_smoke.py`, `postgres_integration_smoke.py` : tests et smoke checks.
- `backend/templates/privacy.html`, `account_deletion.html` : pages publiques.
- `supabase/migrations/` : migrations SQL versionnées.
- `.github/workflows/` : CI, CodeQL, sauvegardes, tests PostgreSQL, smoke production.

### Versions mobile observées sur la branche SDK 58

Expo `~58.1.5`, Expo Router `~58.1.2`, React Native `0.88.2`, React `19.3.0`, TypeScript `~6.0.3`. Les versions exactes à utiliser sont celles de `mobile/package.json` et `mobile/package-lock.json` sur la branche visée.

## 5. Configuration API / EAS

Le projet EAS est déjà lié dans `mobile/app.json` : owner `skanderbali2026`, project ID `bc5dd394-30a7-4786-a37d-7716b072dfbb`. Les identifiants natifs configurés dans `mobile/app.json` sont iOS bundle ID et Android package `com.liftely.app`. Ces identifiants sont déjà écrits dans le candidat SDK 58 ; conserver la maîtrise du compte EAS et des credentials Apple/Google au niveau du propriétaire.\n\nDans `mobile/eas.json` au moment de l'audit :

- development → `https://liftely-api-staging.onrender.com`
- preview → `https://liftely-api-staging.onrender.com`
- production → `https://liftely-api.onrender.com`

Le module `mobile/src/config/api.ts` impose HTTPS aux URL configurées, refuse une URL de production pour une build preview et exige l'URL officielle en production. En local, le fallback est `127.0.0.1:5001` ou l'hôte Expo détecté. Timeout réseau par défaut : 8 secondes.

Aucun DSN, mot de passe, token, secret EAS, clé Brevo ou clé Supabase n'est inclus ici. Les noms de variables sont documentés dans `backend/.env.example`, `docs/ENVIRONMENT_AND_ACCESS_MATRIX.md` et les paramètres Render. Les variables publiques `EXPO_PUBLIC_*` sont incorporées au bundle et ne doivent jamais contenir de secrets.

## 6. Site web — galerie, captures et déploiement

### Résultat confirmé

- Le fichier publié est `website/index.html`.
- La section galerie utilise l'ancre `#screens`.
- Trois figures sont présentes : connexion/accueil, tableau de bord, entraînement/activité.
- Les images sont encodées directement dans les attributs `src` au format `data:image/jpeg;base64,...`. Une comparaison Base64 normalisée a confirmé que les trois images embarquées correspondent octet pour octet aux trois fichiers sources `liftely-reference-login.jpg`, `liftely-reference-dashboard.jpg` et `liftely-reference-workout.jpg` présents dans `website/assets/` sur la branche de développement. Cela évite les erreurs de chemin d'assets sur le site et rend le HTML autonome, mais augmente sa taille et rend la maintenance des images moins pratique.
- Chaque image a un attribut `alt`, un chargement `lazy`, une légende et un texte expliquant qu'il s'agit de références de design, pas nécessairement de captures de fonctionnalités déjà disponibles.
- La page intègre aussi la roadmap interactive, la section stores « bientôt disponible » et le contact provisoire.
- Render confirme le déploiement `dep-dcsf980jo6nc73cb3br0` en état `live`, commit `2df07f12094077cdb49629ceb11550bace6d725d`.

### Contrôle restant recommandé

Ouvrir le site sur desktop et mobile, cliquer sur les liens de navigation `#screens`, `#roadmap`, `#availability`, vérifier les trois images, les filtres roadmap, les liens App Store/Google Play (qui sont des badges « bientôt », pas des liens de téléchargement), le contact mailto, le rendu clavier et la console navigateur. L'outil Render a confirmé le statut du déploiement, mais un contrôle visuel manuel dans un vrai navigateur reste nécessaire.

## 7. État de la migration et CI

- PR #132 : fusionnée dans `chore/expo-sdk-58-upgrade`, commit de merge `ff2e2a95017401b6c0ac72d020f8524a45ac5ce2`.
- PR #121 : branche `chore/expo-sdk-58-upgrade` vers `main`, toujours ouverte au moment de la vérification.
- Les cinq checks renvoyés pour le commit #132 étaient terminés avec succès, notamment `mobile-validate`, `postgres-adapter` et CodeQL. Les cinq checks du HEAD PR #121 (`ff2e2a9`) sont également terminés avec succès : `validate`, `mobile-validate`, `postgres-adapter`, `CodeQL` et `Analyze source code`.
- Validations rapportées le 2 janvier : `npx.cmd tsc --noEmit` sans erreur ; `expo install --check` à jour ; Expo Doctor 20/20 ; `npm audit` 0 vulnérabilité ; `expo export --platform all` réussi avec 22 routes statiques Web, bundles Hermes iOS/Android.
- Ces validations ne démontrent pas à elles seules la stabilité sur appareils physiques, ni l'acceptation Apple/Google.

## 8. Audit A à Z — constats et risques

### A. Produit et périmètre

LIFTELY vise le suivi de musculation et calisthenics : catalogue, séances, séries, historique, progression, templates, profil, paramètres, langues et thème. Le timer n'est pas à réintroduire dans le périmètre sans nouvelle décision produit. Les paiements, abonnements et fonctions premium ne sont pas attestés comme livrés.

### B. Mobile / UX

**Points positifs :** SDK 58, Expo Router, types, séparation auth/app, SecureStore natif, thèmes et traductions, contrôles d'environnement API, tests de validation et build Android preview réussi.

**Bloquants / à corriger :**
1. Inscription / connexion Android : erreur réseau `fetch failed` à reproduire et diagnostiquer avec logs non sensibles, URL effectivement embarquée, DNS/TLS, disponibilité API et gestion de timeout.
2. Modification/suppression de séances terminées : l'absence est confirmée dans le code actuel, pas seulement sur l'appareil. Les routes PUT/DELETE des séries exigent `seances.date_fin IS NULL`; annuler une séance supprime uniquement une séance active ; aucune route dédiée ne permet de modifier ou supprimer une séance déjà terminée et l'écran historique n'expose pas ces actions. Il s'agit donc d'une fonctionnalité non implémentée / d'une règle backend explicite, pas d'un bug de réseau. Décider si elle entre dans le MVP.
3. Dates historiques : le backend écrit des timestamps sans fuseau via `datetime.now().isoformat()` et l'écran historique les parse avec `new Date(iso)` avant formatage local. Ce contrat timezone-naïve est ambigu et peut expliquer un décalage de jour autour de minuit. Standardiser le stockage en UTC timezone-aware (ou distinguer les dates civiles des instants) puis tester fuseaux, minuit et DST.
4. iOS : aucune validation manuelle iPhone équivalente confirmée. Un build preview Android a été téléchargé et installé pour les essais manuels du 2 janvier ; cela ne constitue pas encore une validation iOS ni une recette complète.
5. Langues : faire une revue complète FR/EN/AR/DE, en particulier RTL arabe, textes longs, libellés natifs et écrans auth.
6. Accessibilité : revue contrastes, VoiceOver/TalkBack, tailles de police, labels, focus, zones tactiles et clavier.
7. Réseau : tester offline, reprise après veille, API Render en cold start, timeouts, retries et erreurs 4xx/5xx.

### C. Backend / API

L'API Flask est monolithique dans `backend/app.py`. L'architecture est simple à opérer mais la taille du fichier augmente le coût de revue et le risque de régression. Garder les validations et tests d'isolation avant toute modularisation.

Contrôles à conserver : routes privées en Bearer token, propriété des ressources par utilisateur, validation numérique, limites de requêtes, CORS allowlist, HTTPS, hash de mots de passe Argon2id pour les nouveaux comptes, migration des hashes PBKDF2 historiques, hash des jetons stockés. Refaire une revue des routes sensibles et des cas IDOR/BOLA avant lancement public.

### D. Base de données / migrations

Production PostgreSQL via Supabase, staging séparé. Ne jamais exécuter de test destructif ou d'import sur production. Toute migration SQL doit être relue, sauvegardée, exécutée sur environnement isolé et accompagnée d'un rollback documenté. Vérifier les migrations réellement appliquées, les contraintes, index, droits et RLS avec un accès read-only. Ne pas conclure que les backups sont opérationnels à partir de la seule présence du workflow.

### E. Sécurité

Points à maintenir : aucun secret dans Git ou bundle mobile ; rotation des clés à la moindre suspicion ; MFA fournisseurs ; droits minimaux ; audit des logs ; tests inter-comptes ; sécurité des pages publiques et des liens d'action e-mail. Vérifier la configuration de CORS en production et les en-têtes HTTP. Examiner le stockage Web du token face au risque XSS avant d'ouvrir l'application Web à des comptes réels.

### F. E-mails

Le backend prend en charge Brevo Transactional API HTTPS et un fallback SMTP TLS. Le probe sandbox vérifie l'acceptation API mais ne prouve pas la livraison d'un message. À faire : vérifier expéditeur/domaines SPF-DKIM-DMARC, envoyer un message réel autorisé vers une boîte de test, contrôler les liens de vérification/reset/suppression et les limites anti-abus. L'adresse de contact du site est provisoire.

### G. Site / SEO

Le site est servi par Render Static Site. La page inclut canonical, métadonnées Open Graph, robots, sitemap, roadmap interactive et galerie. Contrôler le contenu réel, le rendu mobile, les liens, le poids du HTML (Base64 images), les titres/alt, les erreurs console, le SEO indexation et la cohérence des mentions légales. Ne pas promettre une disponibilité store tant que les fiches ne sont pas publiées.

### H. CI/CD et dépendances

CI du commit de fusion #132 : cinq checks verts. Audit npm 0 vulnérabilité sur le worktree validé le 2 janvier. Rejouer les validations sur chaque nouveau HEAD et vérifier que les PR dépendances ne sont pas fusionnées automatiquement. Surveiller les versions Expo/RN, overrides npm et correctifs transitifs. L'état npm 0 vulnérabilité ne remplace pas pip-audit, CodeQL ni une revue manuelle.

### I. Confidentialité / conformité / stores

La page de confidentialité et les déclarations store restent des brouillons tant que l'identité du responsable, adresse postale, contact, bases légales, durées de conservation, sous-traitants, transferts, sauvegardes et logs ne sont pas confirmés. Finaliser Apple App Privacy et Google Play Data Safety à partir du build et des flux réels. Publier une politique finale et un parcours de suppression conforme. Ne pas inventer d'informations juridiques.

### J. Release / exploitation

Avant lancement : confirmer la propriété et l'accès au projet EAS déjà lié, vérifier les credentials et comptes Apple/Google, produire les builds release, compléter les tests physiques iOS/Android, vérifier version/build number et notes de version, contrôler les secrets production, smoke test post-déploiement, monitoring, procédure rollback, comptes de démo review si requis et plan de réponse aux incidents.

## 9. Problèmes connus prioritaires

| Priorité | Sujet | État |
|---|---|---|
| P0 | Erreur `fetch failed` inscription/connexion Android | À diagnostiquer |
| P1 | Fuseau horaire / date historique décalée | À diagnostiquer et tester |
| P1 | Modifier/supprimer une séance terminée | Non implémenté / bloqué par les garde-fous backend ; décision produit requise |
| P1 | Validation iOS sur appareil réel | Non attestée |
| P1 | Validation complète FR/EN/AR/DE et RTL | Non attestée |
| P1 | Confidentialité / données stores / identité juridique | Brouillons, validation propriétaire requise |
| P1 | E-mail réel Brevo | Sandbox seulement confirmé dans les documents ; livraison à tester |
| P1 | Backups et restauration PostgreSQL | Vérifier le dernier succès et tester restauration isolée |
| P2 | Poids et maintenance des images Base64 de la galerie | Fonctionnel ; optimisation possible |
| P2 | Contact hello@liftely.app | Adresse provisoire à confirmer |

## 10. Commandes développeur — Windows PowerShell

Depuis le dépôt :

```powershell
Set-Location "C:\Users\sgatt\Desktop\app-musculation"
git status --short --branch
git fetch origin
git switch chore/expo-sdk-58-upgrade
git pull --ff-only
```

Validation mobile :

```powershell
Set-Location ".\mobile"
npm ci
npx.cmd tsc --noEmit
npx.cmd expo install --check
npx.cmd expo-doctor
npm audit
npx.cmd expo export --platform all
```

Validation backend (utiliser l'environnement virtuel du dépôt, ne jamais fournir de DSN production aux tests) :

```powershell
Set-Location "..\backend"
python -m unittest discover -v
```

Ne pas lancer de migration, reset, purge, restore, build de production ou déploiement API sans examiner les cibles et les variables actives.

## 11. Règles de sécurité opérationnelle

1. Aucun secret, token, DSN, clé Brevo/Supabase, mot de passe, code MFA ou certificat privé dans ce document, Git, issues ou logs.
2. Les tests destructifs utilisent exclusivement SQLite local ou PostgreSQL staging isolé avec données synthétiques.
3. Une restauration se teste d'abord sur une base isolée ; ne jamais écraser la production.
4. Vérifier la branche et le service Render ciblés avant tout déploiement.
5. Le site Render déploie automatiquement depuis `site/liftely-landing`; l'API production déploie depuis `main`.
6. Ne pas fusionner PR #121 tant que les checks requis et l'acceptation sur appareils ne sont pas passés.
7. Les IDs EAS, Apple/Google, l'identité juridique et les déclarations stores appartiennent au propriétaire et doivent être confirmés.

## 12. Checklist officielle — état retrouvé au 2 janvier 2027

**Bilan mémorisé : 15/66 cochées ; 51/66 restantes.**  
Tâches cochées : **#2, #3, #4, #5, #6, #7, #13, #19, #20, #22, #25, #27, #31, #38, #52**.

Les intitulés originaux des 66 tâches n'ont pas été retrouvés dans le contexte exploitable. Pour préserver l'intégrité de la checklist, cette section ne fabrique pas de nouveaux intitulés. L'état par numéro est :

- [ ] #1
- [x] #2
- [x] #3
- [x] #4
- [x] #5
- [x] #6
- [x] #7
- [ ] #8
- [ ] #9
- [ ] #10
- [ ] #11
- [ ] #12
- [x] #13
- [ ] #14
- [ ] #15
- [ ] #16
- [ ] #17
- [ ] #18
- [x] #19
- [x] #20
- [ ] #21
- [x] #22
- [ ] #23
- [ ] #24
- [x] #25
- [ ] #26
- [x] #27
- [ ] #28
- [ ] #29
- [ ] #30
- [x] #31
- [ ] #32
- [ ] #33
- [ ] #34
- [ ] #35
- [ ] #36
- [ ] #37
- [x] #38
- [ ] #39
- [ ] #40
- [ ] #41
- [ ] #42
- [ ] #43
- [ ] #44
- [ ] #45
- [ ] #46
- [ ] #47
- [ ] #48
- [ ] #49
- [ ] #50
- [ ] #51
- [x] #52
- [ ] #53
- [ ] #54
- [ ] #55
- [ ] #56
- [ ] #57
- [ ] #58
- [ ] #59
- [ ] #60
- [ ] #61
- [ ] #62
- [ ] #63
- [ ] #64
- [ ] #65
- [ ] #66

### Éléments récents à prendre en compte dans la prochaine mise à jour

- SDK 58 : contrôles locaux TypeScript, Expo install check, Expo Doctor, audit npm et export multi-plateforme rapportés verts.
- Android : build preview réussi et installation/test manuel effectué ; ne pas assimiler le build à une validation fonctionnelle totale.
- Parcours vérifiés : historique et données, recherche d'exercices, profil, paramètres.
- Parcours encore ouverts : inscription/connexion (fetch failed), modification/suppression séance terminée, fuseau horaire, validation iOS, revue langues et thèmes.
- Les statuts cochés ci-dessus sont conservés tels que retrouvés ; ne pas cocher d'autres numéros sans correspondance explicite avec l'intitulé original et une preuve.

## 13. Sources internes de référence

- `docs/PROJECT_MASTER_DOSSIER.md` — architecture, API, données et cartographie.
- `docs/DEVELOPER_HANDOVER.md` — reprise développeur.
- `docs/ENVIRONMENT_AND_ACCESS_MATRIX.md` — noms des variables et accès fournisseurs (aucune valeur secrète).
- `docs/SECURITY_AND_PRIVACY.md` — menaces, contrôles et limites.
- `docs/OPERATIONS_RUNBOOK.md` — exploitation, sauvegardes et déploiement.
- `docs/RELEASE_AND_EAS.md` — builds et publication.
- `docs/RELEASE_READINESS_2026-12-20.md` — gates de release et QA.
- `docs/STORE_PRIVACY_DECLARATIONS_DRAFT.md` — brouillon de confidentialité stores.
- `website/index.html` — page publique et galerie.
- `mobile/eas.json`, `mobile/src/config/api.ts` — séparation des environnements.

**Fin du dossier.** Réviser ce document à chaque changement significatif de branche, service, URL, fournisseur, statut de release ou checklist.
