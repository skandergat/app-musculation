# LIFTELY — brouillon de déclarations de confidentialité pour les stores

**Statut : brouillon de travail uniquement — validation propriétaire/fournisseurs obligatoire avant soumission.** Ce document n'est pas une déclaration juridique finale et ne doit pas être copié tel quel dans App Store Connect ou Play Console sans vérifier la configuration réelle de l'hébergement, des journaux, sauvegardes et e-mails.

Référence technique : inventaire `docs/store-privacy-inventory.md`, template public `backend/templates/privacy.html`, code Flask `backend/app.py`, contexte d'auth mobile `mobile/src/context/AuthContext.tsx` et dépendances mobiles sur la branche SDK 58.

## Données que l'application collecte ou traite dans son fonctionnement

| Catégorie | Exemples connus du code | Finalité | Reliée au compte ? | À déclarer / vérifier |
|---|---|---|---|---|
| Coordonnées / informations personnelles | Nom, adresse e-mail, date de création | Création et administration du compte, vérification e-mail, récupération | Oui | Apple : Contact Info / Name et Email. Google : Personal info / Name et Email address |
| Identifiants | Hash de mot de passe, ID utilisateur, hash de session/action | Authentification, sécurité, maintien de session, liens à usage unique | Oui | Apple : User ID et Authentication Information selon les définitions du formulaire. Google : Personal info / User IDs et App activity / Other actions selon mapping final |
| Données de fitness / entraînement | Exercices, séances, séries, poids, répétitions, dates, templates, historique/progression | Fonction principale de suivi d'entraînement | Oui | Apple : Health & Fitness / Fitness selon classification officielle. Google : Health and fitness / Fitness information. Confirmer les définitions et les questions exactes des formulaires |
| Données de sécurité / anti-abus | Hash d'e-mail et d'IP pour limitation de requêtes ; sessions et dates d'expiration | Prévention des abus, protection de l'authentification | Potentiellement | Vérifier les journaux Render et les catégories « diagnostics », « device or other IDs » ou « app activity » des stores. Le code de limitation ne suffit pas à décrire tous les logs fournisseurs |
| Préférences locales | Langue et thème | Personnalisation et restauration de l'interface | Non transmises à l'API selon le code examiné | Probablement pas à déclarer comme données collectées par le serveur ; vérifier les exigences de plateforme |
| Données de diagnostic / analytics / publicité | Aucun SDK analytics ou publicité repéré dans les dépendances mobile examinées | — | — | Ne pas déclarer « aucun » avant de vérifier le build, les services Render/Supabase/Brevo et les bibliothèques natives finales |

## Mise à jour technique — 2 janvier 2027

- Un export JSON authentifié est intégré dans la PR #139, fusionnée dans la branche candidate : `GET /auth/data-export` et action « Exporter mes données » dans Paramètres. Il inclut le compte, les séances, les exercices, les séries et les templates ; il exclut les hashes de mots de passe et les jetons. Les préférences et mesures de profil stockées localement ne sont pas transmises à l'API et ne sont pas incluses.
- La suppression de compte active est déjà implémentée côté app/API et le parcours de suppression des données est testé en CI.
- Contrôle Supabase production en lecture seule : projet `ACTIVE_HEALTHY`, 11 tables avec RLS activé, zéro privilège de table accordé aux rôles `anon`, `authenticated`, `service_role`, aucun changement de policy/grant effectué. Comptages agrégés : 2 utilisateurs, 7 séances, 16 séries, 349 exercices.
- Contrôle des noms de variables Render production : variables de responsable, adresse, contact, hébergeur, région et fournisseur e-mail présentes ; `LIFTELY_LOG_RETENTION` et `LIFTELY_BACKUP_RETENTION` absentes. Le template `/privacy` conserve son avertissement et son `noindex` tant que ces durées réelles ne sont pas documentées et renseignées.

## Réponses provisoires — questions de principe

- **Publicité ciblée / tracking inter-apps :** aucun SDK de publicité ou de tracking repéré dans les dépendances mobiles examinées. Réponse provisoire « non », à revalider sur le build final et les services tiers.
- **Analytics :** aucun SDK analytics repéré dans les dépendances mobiles examinées. Ne pas conclure que les fournisseurs d'hébergement ne collectent aucun journal technique.
- **Compte et données d'entraînement reliés à l'identité :** oui, les données sont associées à l'utilisateur et stockées dans la base de l'application.
- **Mot de passe en clair :** le code ne le stocke pas ; les mots de passe sont hachés (Argon2id pour les nouveaux comptes, migration des hashes legacy PBKDF2 après connexion).
- **Jetons :** la base conserve des empreintes SHA-256 de sessions et jetons d'action, pas les jetons bruts.
- **Suppression :** l'application et le parcours Web permettent de demander/supprimer le compte. La suppression des données actives est testée en CI ; la durée de présence dans les sauvegardes doit être déclarée séparément après confirmation de la configuration fournisseur.

## Vérifications requises avant de remplir les formulaires

- [ ] Confirmer dans Render les journaux activés, leur contenu et leur durée de conservation ; inclure l'éventuel IP, user-agent, URL et erreurs.
- [ ] Confirmer dans Supabase la région effective, backups/PITR, rétention, accès opérateurs, DPA et sous-traitants.
- [ ] Confirmer dans Brevo le contenu des e-mails, la région de traitement, la rétention des logs et les conditions contractuelles.
- [ ] Rechercher dans le build final tout SDK analytics, crash reporting, publicité, attribution ou tracking ajouté.
- [ ] Décrire précisément les catégories de données, leur finalité, leur association au compte et le caractère facultatif/obligatoire dans Apple App Privacy.
- [ ] Renseigner toutes les catégories et finalités Google Play Data Safety, les transferts vers des tiers, le chiffrement en transit et la suppression de données.
- [ ] Confirmer l'adresse de contact confidentialité, l'identité juridique, l'adresse postale, l'URL de politique publiée et l'URL de suppression.
- [ ] Faire valider les réponses finales par le responsable du traitement et vérifier qu'elles correspondent au build envoyé aux stores.

## Liens officiels de référence

- Apple App Privacy : https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy/
- Google Play Data safety : https://support.google.com/googleplay/android-developer/answer/10787469
- Google Play suppression de compte : https://support.google.com/googleplay/android-developer/answer/13327111

**Règle :** ne pas inventer une durée de rétention, une région fournisseur, un transfert international, une certification, un contact ou une réponse store. Quand la preuve manque, garder la question ouverte et documenter la vérification à faire.
