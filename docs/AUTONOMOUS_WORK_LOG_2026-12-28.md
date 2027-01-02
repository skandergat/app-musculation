# LIFTELY — journal des travaux autonomes
Date : 28 décembre 2026
Branche : `chore/expo-sdk-58-upgrade`
PR : #121 (brouillon, non fusionnée)
Ce journal sépare les modifications réellement poussées, les contrôles en cours et les blocages qui exigent le propriétaire ou un appareil réel.

## Modifications poussées dans cette session

- `README.md` : clarifie que `main` reste SDK 57, que la migration SDK 58 est isolée dans la branche release et que PR #121 n'est pas encore validée. Corrige le tableau des technologies en distinguant les versions de main et de la branche candidate. Ajoute les garde-fous de publication.
- `docs/RELEASE_AND_EAS.md` : actualise le guide pour SDK 58 / React Native 0.88 / React 19.3, décrit le statut brouillon de PR #121 et ajoute les exigences CI/vulnérabilités avant builds.
- Ce journal : centralise l'état et les limites de vérification pour éviter de déclarer les tâches terminées sans preuve.
- `mobile/src/config/api.ts` : ajoute une validation d'URL absolue HTTPS pour les builds production/preview, au lieu de vérifier uniquement le préfixe de chaîne.
- `mobile/scripts/check-preview-api-isolation.cjs` : renforce le contrôle statique sur la validation URL et les garde-fous preview.
- 10 écrans mobiles (auth, accueil, séance, historique, progression, templates, profil, paramètres) : remplace le bleu d'accent `#0A84FF` par le vert LIFTELY `#15803D` et les fonds de thème clair `#F5F5F7` par blanc. Le thème sombre reste proche du graphite/noir déjà en place.
- `docs/store-metadata-draft.json` : prépare les textes localisés FR/EN Apple App Store et Google Play (titre, sous-titre, mots-clés, description, texte promo) sans claims non confirmés.
- `mobile/scripts/check-store-metadata.cjs` + `check:store-metadata` : contrôle les limites de caractères Apple/Google ; intégré à CI. Les 16 champs vérifiés restent dans leurs limites.
- `docs/STORE_PRIVACY_DECLARATIONS_DRAFT.md` : prépare une cartographie provisoire des données/finalités pour App Privacy et Data Safety, avec les questions fournisseurs/légales ouvertes clairement marquées.
- `docs/STORE_SCREENSHOT_AND_PROMO_BRIEF.md` : prépare un storyboard de 6 captures store + un promo vertical de 20 secondes FR/EN, en exigeant de vraies captures du build et en interdisant les features inventées.
- `docs/store-privacy-inventory.md` : rafraîchit la date de revue code et explicite que les détails de rétention, logs et sauvegardes fournisseur restent à confirmer.
- `docs/RELEASE_READINESS_2026-12-20.md` : actualise le statut CI vert et les nouveaux livrables store/privacy ; sépare la preuve CI des tests natifs et de la conformité finale.
- `mobile/src/config/api.ts` : corrige l'extraction de l'adresse LAN IPv6 d'Expo (les URI `[IPv6]:port` conservaient auparavant un crochet final incorrect dans le host local).
- `mobile/scripts/test-api-config.cjs` + `test:api-config` : ajoute des tests d'exécution sur URL dev LAN IPv4/IPv6, preview staging, production, URL manquante, HTTP non sécurisé, URL relative et interdiction de preview vers production ; intégré à CI. Les CI ont révélé deux attentes de test trop spécifiques/incorrectes : IPv6 doit être bracketé dans l'URL, et le guard production déclenche d'abord le message générique d'URL manquante en preview. Les assertions ont été corrigées pour refléter le comportement réel fail-closed, sans changer la règle de sécurité.
- `.github/workflows/sdk58-dependency-refresh.yml` : restreint le workflow de refresh des dépendances à un lancement manuel, pour éviter qu'un changement de manifeste déclenche un auto-refresh/commit à chaque push.
- `mobile/package.json` et `mobile/package-lock.json` : alignés automatiquement par `npx expo install --fix` sur les versions compatibles SDK 58 (Expo 58.1.5, React Native 0.88.2, Expo Router 58.1.2, Expo UI 58.2.1, Screens 4.31.0, Worklets 0.13.3 et packages Expo associés). La mise à jour a été générée sur un runner GitHub, contrôlée et poussée sur cette branche.
- Workflow temporaire contrôlé `.github/workflows/sdk58-dependency-refresh.yml` : utilise `npm audit fix` sans `--force`, `expo install --fix`, Expo Doctor, traductions, lint et TypeScript ; ne touche qu'au manifeste et lockfile de la branche candidate. Il commit seulement si ces deux fichiers changent.

## Vérifications faites via GitHub / fournisseurs

- PR #121 toujours ouverte, brouillon et non fusionnée.
- La branche candidate contient la migration SDK 58 et la configuration EAS dev/preview/production.
- Le profil EAS preview ne contient pas l'URL de production ; le code exige une URL de staging dédiée et rejette le host production.
- Render : services API production, API staging et site vitrine existants ; aucune configuration ou déploiement Render n'a été modifié.
- Supabase : audit en lecture seule, RLS actif sur 11 tables ; aucun test destructif ni migration exécutée.
- CI du commit pré-correction : traductions, isolation preview, lint et TypeScript verts ; Expo Doctor a échoué avec 13 versions de packages SDK 58 non alignées. Tests backend/sécurité/compte et intégration PostgreSQL verts ; CodeQL vert.
- Workflow de refresh après `npm audit fix` et `expo install --fix` : Expo Doctor, traductions, lint et TypeScript ont tous réussi avant le push automatique du manifeste/lockfile. Les checks complets sur le nouveau HEAD doivent encore être confirmés ; GitHub a renvoyé `action_required` pour les runs lancés par le bot.
- Audit antérieur (26 décembre) : TypeScript, lint, traduction, isolation preview et export Web annoncés verts ; Expo Doctor signalait des incompatibilités de versions SDK 58 ; audit npm signalait 1 critique transitif, 1 modérée et 2 faibles. Ces résultats sont historiques et doivent être reconfirmés sur le HEAD actuel.

## Prochaines tâches autonomes à traiter

1. Lire les résultats CI récents et logs exacts, puis corriger les échecs reproductibles sur la branche.
2. Auditer les dépendances SDK 58 et traiter les vulnérabilités sans downgrade forcé ni mise à jour aveugle.
3. Ajouter/renforcer des tests ciblés pour la configuration API, l'isolation preview, l'auth mobile et les états d'erreur, puis exécuter CI.
4. Revoir les écrans et composants pour les bugs de logique, accessibilité et cohérence thème/langues ; modifier le code lorsque la correction est étayée.
5. Mettre à jour la documentation technique à partir des résultats effectivement obtenus.

## Blocages non exécutables de façon autonome

- Choix et vérification de propriété des bundle IDs iOS / package Android.
- Création ou liaison d'un projet EAS dans le compte du propriétaire et credentials Apple/Google.
- Build natif de production, installation et tests de parcours sur iPhone/Android réels.
- Déclarations juridiques RGPD / App Privacy / Data Safety et confirmation des durées fournisseurs.
- Soumission aux stores, acceptation des contrats et publication.
- Déploiement Render, modification Supabase, migration ou opération destructive en production : hors périmètre sans autorisation explicite distincte.

## Règle de statut

Une tâche ne devient « terminée » que si le changement est poussé et/ou le contrôle est réellement exécuté avec un résultat observable. Documentation, préparation et tests simulés ne valent pas validation sur appareils ou conformité juridique.
