# LIFTELY — finalisation et checklist de lancement

**État au 2 janvier 2027 — mise à jour après les travaux de finalisation.**

## Résumé

- **18/66 tâches cochées** (27,3 %) ; **48 tâches restent ouvertes**.
- La tâche #27 (inscription/connexion) a été rouverte : l'inscription Android a récemment retourné `fetch failed`. Un timeout d'authentification de 90 secondes et un message réseau traduit sont ajoutés dans la PR #136 ; il faut encore vérifier le parcours sur appareil.
- Le site vitrine est en ligne sur Render. Les trois captures ont été vérifiées par comparaison Base64 avec les trois fichiers sources et sont intégrées dans le HTML publié. Les tâches site #54, #55 et #56 sont cochées ; l'hébergement gratuit et l'URL Render sont choisis (#58), sans domaine personnalisé.
- La PR #138 porte les corrections de timezone, l'édition/suppression de séances terminées, l'export JSON RGPD, les listings store en quatre langues et cette checklist. Les trois workflows CI ont réussi sur le même contenu applicatif ; les vérifications sont relancées sur le HEAD documentaire final. La recette sur appareil reste nécessaire pour l'authentification Android et iOS.
- La conformité juridique/store reste en brouillon. Les variables de rétention des logs et sauvegardes ne sont pas présentes sur le service Render production et les DPA/garanties fournisseurs doivent être confirmés.
- Aucune migration Supabase, écriture de données de production, modification de secret, fusion dans `main` ou déploiement API production n'a été exécuté.

## PR et branches

| Élément | État | Lien |
|---|---|---|
| PR #132 — refonte visuelle et galerie | Fusionnée dans la branche candidate | https://github.com/skandergat/app-musculation/pull/132 |
| PR #121 — migration Expo SDK 58 vers main | Ouverte ; 5 checks verts sur le HEAD contrôlé | https://github.com/skandergat/app-musculation/pull/121 |
| PR #134 — dossier de reprise/audit précédent | Supersédée par le dossier de finalisation | https://github.com/skandergat/app-musculation/pull/134 |
| PR #135 — premier correctif release blockers | Supersédée | https://github.com/skandergat/app-musculation/pull/135 |
| PR #136 — finalisation, GDPR export et correctifs | Supersédée par #138 | https://github.com/skandergat/app-musculation/pull/136 |
| PR #137 — relance CI intermédiaire | Supersédée par #138 | https://github.com/skandergat/app-musculation/pull/137 |
| PR #138 — validation finale | Ouverte ; CI relancée sur le HEAD documentaire | https://github.com/skandergat/app-musculation/pull/138 |

Branche cible : `chore/expo-sdk-58-upgrade`. Branche de travail actuelle : `work/liftely-release-final-20270102`. La branche `main` n'est pas modifiée.

## Site web et Render

- Site public : https://liftely-site.onrender.com/
- Dernier déploiement : `89a6dddbbb8e6d172183bc049fc8381b47fec2d4`, état `live` le 2 janvier 2027 à 16:17:32 UTC.
- Service Render site : `srv-dck0r0e1egvs73d5jgg0`, branche `site/liftely-landing`, racine `website/`, auto-deploy actif.
- Les trois captures `liftely-reference-login.jpg`, `liftely-reference-dashboard.jpg` et `liftely-reference-workout.jpg` sont intégrées dans `website/index.html` en data URI ; leur contenu Base64 a été comparé aux fichiers sources.
- Le pied de page du site contient maintenant des liens vers la politique de confidentialité (explicitement marquée préliminaire), la suppression de compte et le contact.
- Les badges App Store / Google Play restent « bientôt disponible » : aucun lien de téléchargement réel n'existe tant que les fiches ne sont pas publiées.
- Contact affiché : `hello@liftely.app`, adresse provisoire à confirmer avant communication officielle.

## API, base de données et fournisseurs

| Élément | Valeur |
|---|---|
| Dépôt | https://github.com/skandergat/app-musculation |
| API production | https://liftely-api.onrender.com |
| Health production | https://liftely-api.onrender.com/health |
| Catalogue exercices | https://liftely-api.onrender.com/exercices |
| API staging | https://liftely-api-staging.onrender.com |
| Health staging | https://liftely-api-staging.onrender.com/health |
| Politique de confidentialité | https://liftely-api.onrender.com/privacy |
| Suppression de compte | https://liftely-api.onrender.com/account-deletion |
| E-mail de contact provisoire | hello@liftely.app |
| Expéditeur transactionnel Brevo vérifié | skande.app@gmail.com |
| EAS owner | skanderbali2026 |
| EAS project ID | bc5dd394-30a7-4786-a37d-7716b072dfbb |
| Bundle ID iOS / package Android | com.liftely.app |

### Render

- API production `liftely-api` : service `srv-datfsp5g1s2s7397nfe0`, branche `main`, région Oregon (États-Unis), plan Free.
- API staging `liftely-api-staging` : service `srv-dbs5nbmc6qcc7388b550`, branche `chore/staging-supabase-bootstrap`, plan Free. Le dernier déploiement observé utilise le commit `9b34ea2b8e526f86df6e841dd403cd76aede80eb` de novembre 2026 ; aucun log d'inscription/connexion n'a été trouvé dans la période contrôlée. Le service Free peut s'endormir après inactivité.
- Les noms des variables de responsable, adresse, contact confidentialité, hébergeur, région, e-mail, base de données et secrets sont présents en production ; leurs valeurs secrètes n'ont pas été lues ni copiées.
- Les variables `LIFTELY_LOG_RETENTION` et `LIFTELY_BACKUP_RETENTION` sont absentes du service Render production.

### Supabase staging

- Projet `liftely-staging`, ref `ybwvfprbpilijbzbujiw`, état `ACTIVE_HEALTHY`, PostgreSQL, région à confirmer dans le dashboard.
- Deux migrations appliquées : `staging_initial_schema_and_lockdown` et `harden_rls_default_privileges`.
- Les 11 tables sont présentes et RLS activé, mais les tables sont actuellement vides, y compris `exercices` (0 ligne). Le staging n'est donc pas prêt pour une recette fonctionnelle complète avant l'import contrôlé du catalogue d'exercices et la vérification de la configuration e-mail.

### Supabase production

- Projet `liftely`, ref `hzeggvylikhxpktbznqf`, état `ACTIVE_HEALTHY`, PostgreSQL 17.11, région Londres `eu-west-2`.
- Contrôle SQL agrégé en lecture seule du 2 janvier : 349 exercices, 2 utilisateurs, 2 sessions, 7 séances, 16 séries, 8 associations séance/exercice, 0 template et 0 association de template.
- RLS activé sur les 11 tables ; zéro privilège de table accordé à `anon`, `authenticated` et `service_role` dans `information_schema.role_table_grants`. Aucune policy ou grant n'a été modifié.
- Le backend utilise la connexion PostgreSQL serveur ; ne pas exposer les tables directement via la Data API sans concevoir et tester le modèle de policies.

## Correctifs dans la PR #136

### Inscription / connexion Android

- Auth requests utilisent maintenant un timeout de 90 secondes au lieu du timeout générique de 8 secondes.
- Les erreurs réseau de type `fetch failed` sont converties en message traduit FR/EN/AR/DE.
- Hypothèse prioritaire : démarrage à froid du service Render Free. Les logs consultés ne prouvent pas encore cette cause ; le parcours doit être retesté sur appareil Android après intégration du correctif dans le backend de staging.

### Dates historiques

- Les timestamps Flask historiques sans suffixe de fuseau sont interprétés comme UTC, puis formatés dans le fuseau local du téléphone.
- Le correctif est appliqué à l'historique, au profil et à la progression.
- Un test automatisé couvre les timestamps naïfs UTC, le suffixe Z et un offset explicite.

### Séances terminées

- Endpoint `PUT /seances/<id>/historique` : mise à jour atomique des poids/répétitions, validation des valeurs, contrôle que toutes les séries appartiennent à la séance et que la séance appartient à l'utilisateur connecté.
- Endpoint `DELETE /seances/<id>` : suppression d'une séance terminée et de ses lignes dépendantes, uniquement pour son propriétaire.
- L'écran Historique ajoute les actions Modifier, Enregistrer et Supprimer avec confirmation avant suppression.
- Les tests smoke vérifient la modification, la suppression, le refus d'un autre compte, le refus d'une séance active et les IDs de séries invalides.

### RGPD — export des données

- Endpoint authentifié `GET /auth/data-export` : compte, séances, exercices, séries et modèles, sans hash de mot de passe ni jetons.
- Réponse marquée `Cache-Control: no-store`.
- Paramètres ajoute « Exporter mes données » via la feuille de partage native.
- Le test d'isolation vérifie que chaque compte n'exporte que ses propres données.
- Les mesures de profil, photo, langue et thème sont stockées localement et ne sont pas envoyées à l'API ; elles ne figurent donc pas dans l'export serveur.

### Confidentialité et stores

- La page modèle `backend/templates/privacy.html` documente l'export et les droits des personnes, avec une date de mise à jour au 2 janvier 2027.
- L'inventaire de données et le mapping store sont mis à jour dans `docs/store-privacy-inventory.md` et `docs/STORE_PRIVACY_DECLARATIONS_DRAFT.md`.
- Les listings App Store / Google Play sont préparés en FR, EN, AR et DE ; le script valide les limites de caractères. Les tâches de préparation #49 et #50 sont cochées comme brouillons prêts ; la validation propriétaire, les captures finales, la politique et les formulaires Data Safety restent requis avant soumission.
- La page `/privacy` reste volontairement en brouillon/noindex jusqu'à confirmation des durées de rétention, des informations juridiques, des contrats DPA et des paramètres fournisseurs.
- Le responsable doit confirmer l'identité juridique, l'adresse postale, le contact confidentialité, les DPA/garanties de transfert de Render, Supabase et Brevo, les durées réelles de conservation et les réponses finales Apple/Google.

## Fichiers importants

### Mobile
- `mobile/src/context/AuthContext.tsx` — authentification et session.
- `mobile/src/config/api.ts` — URL API et timeout.
- `mobile/src/utils/date.ts` — parsing UTC des dates API.
- `mobile/src/app/(app)/historique.tsx` — historique, édition et suppression.
- `mobile/src/app/(app)/profil.tsx` et `progression.tsx` — affichage local des dates.
- `mobile/src/app/(app)/parametres.tsx` — export des données, confidentialité et suppression.
- `mobile/src/context/I18nContext.tsx` — traductions FR/EN/AR/DE.
- `mobile/eas.json`, `mobile/app.json` — profils et identifiants EAS.

### Backend
- `backend/app.py` — routes Flask, export, édition et suppression de séance.
- `backend/db_compat.py` — adaptateur SQLite/PostgreSQL.
- `backend/postgres_schema.sql` et `supabase/migrations/` — schéma/migrations.
- `backend/account_isolation_smoke.py` — tests d'isolation, export et séances terminées.
- `backend/templates/privacy.html` et `account_deletion.html` — pages publiques.

### Site et store
- `website/index.html` — site public, galerie, roadmap, footer légal.
- `docs/store-metadata-draft.json` — listings store FR/EN/AR/DE.
- `docs/store-privacy-inventory.md` — inventaire de données et fournisseurs.
- `docs/STORE_PRIVACY_DECLARATIONS_DRAFT.md` — mapping provisoire Apple/Google.
- `docs/STORE_SCREENSHOT_AND_PROMO_BRIEF.md` — captures requises et storyboard promo.

## Checklist officielle des 66 tâches

**27 cochées / 39 restantes.** Les tâches cochées correspondent aux validations historiques conservées et aux travaux site effectivement publiés. #27 est décochée à nouveau car l'inscription Android doit encore être validée.

- [ ] **#1** Résoudre le problème DNS et réseau du PC
- [x] **#2** Vérifier l'accès à Render et Supabase
- [x] **#3** Vérifier le backend de production (/health)
- [x] **#4** Vérifier le fonctionnement de l'API exercices
- [x] **#5** Vérifier la connexion mobile au backend
- [x] **#6** Finaliser la vérification TypeScript
- [x] **#7** Vérifier Expo Doctor et les dépendances
- [ ] **#8** Contrôler les modifications récentes des fichiers Expo
- [x] **#9** Finaliser le thème sombre selon la palette de référence
- [x] **#10** Finaliser le thème clair blanc et vert
- [ ] **#11** Harmoniser le design de toutes les pages
- [ ] **#12** Vérifier la navigation et les onglets
- [x] **#13** Vérifier les traductions FR, EN, AR et DE
- [ ] **#14** Vérifier le support RTL en arabe
- [x] **#15** Vérifier les 349 exercices de la base complète
- [ ] **#16** Contrôler les catégories musculation et calisthenics
- [ ] **#17** Vérifier les fiches exercices et leurs instructions
- [ ] **#18** Vérifier la recherche et les filtres d'exercices
- [x] **#19** Tester la création d'une séance
- [x] **#20** Tester l'ajout et la suppression d'exercices dans une séance
- [ ] **#21** Tester les séries, répétitions, charges et temps de repos
- [x] **#22** Vérifier l'enregistrement des séances terminées
- [x] **#23** Vérifier l'historique et les statistiques
- [ ] **#24** Vérifier les programmes et modèles d'entraînement
- [x] **#25** Vérifier la synchronisation et la persistance des données
- [ ] **#26** Vérifier l'état du timer et décider de son maintien ou retrait
- [ ] **#27** Tester l'inscription et la connexion
- [ ] **#28** Tester la réinitialisation du mot de passe
- [ ] **#29** Vérifier les emails transactionnels
- [ ] **#30** Tester la déconnexion et l'expiration des sessions
- [x] **#31** Vérifier la persistance de la connexion après redémarrage
- [ ] **#32** Tester les erreurs réseau et la reprise de connexion
- [ ] **#33** Vérifier les écrans de chargement, d'erreur et les écrans vides
- [ ] **#34** Tester l'application sur iPhone et différentes tailles d'écran
- [ ] **#35** Auditer les routes backend et les autorisations
- [ ] **#36** Vérifier le stockage des mots de passe et des tokens
- [x] **#37** Vérifier la suppression des comptes et des données personnelles
- [x] **#38** Contrôler les dépendances et les vulnérabilités
- [ ] **#39** Vérifier les logs et la gestion des erreurs
- [ ] **#40** Vérifier les migrations et la cohérence des bases de données
- [ ] **#41** Vérifier les sauvegardes et la restauration
- [ ] **#42** Tester le parcours utilisateur complet
- [ ] **#43** Vérifier la stabilité et les crashs
- [ ] **#44** Finaliser l'icône et le branding
- [ ] **#45** Finaliser le splash screen
- [x] **#46** Configurer la version et les numéros de build
- [ ] **#47** Vérifier les permissions iOS et Android
- [ ] **#48** Préparer la politique de confidentialité et les éléments RGPD
- [x] **#49** Préparer la fiche App Store
- [x] **#50** Préparer la fiche Google Play Store
- [ ] **#51** Générer les builds de production iOS et Android
- [x] **#52** Tester les builds hors Expo Go
- [ ] **#53** Préparer et effectuer la publication sur les stores
- [x] **#54** Finaliser la maquette du site web LIFTELY
- [x] **#55** Créer le site vitrine
- [x] **#56** Présenter les fonctionnalités et captures d'écran de l'application
- [ ] **#57** Ajouter les liens de téléchargement, le contact et la politique de confidentialité
- [x] **#58** Trouver un hébergement gratuit et une URL courte et professionnelle
- [ ] **#59** Finaliser le storyboard de la vidéo promotionnelle IA
- [ ] **#60** Générer les clips promotionnels
- [ ] **#61** Assurer la cohérence visuelle entre les clips
- [ ] **#62** Intégrer l'application réelle et le branding dans la vidéo
- [ ] **#63** Assembler automatiquement les clips et le son avec des outils gratuits
- [ ] **#64** Finaliser la vidéo pour les réseaux sociaux
- [x] **#65** Effectuer un dernier audit global
- [ ] **#66** Préparer le lancement officiel de LIFTELY

## Prochaines étapes bloquantes

1. Obtenir une CI verte sur PR #136 ; corriger toute régression.
2. Intégrer le backend de la PR dans un staging réellement déployé, puis reproduire et vérifier inscription/connexion sur Android.
3. Vérifier dates, édition et suppression des séances sur Android.
4. Finaliser les valeurs de rétention logs/sauvegardes, DPA, coordonnées juridiques et politique publique ; garder la page en noindex jusque-là.
5. Obtenir un iPhone pour la recette iOS réelle.
6. Finaliser icône/branding, splash screen, permissions et screenshots stores sur les builds release.
7. Préparer les builds de production et la publication uniquement après la validation propriétaire et les tests appareils.

**Sécurité opérationnelle :** aucun mot de passe, token, DSN, clé Brevo/Supabase, secret EAS ou code MFA n'est inclus dans ce fichier.
