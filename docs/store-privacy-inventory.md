# LIFTELY — inventaire de confidentialité pour les stores

**Mise à jour de vérification : 2 janvier 2027.** Les contrôles fournisseurs ont été effectués en lecture seule. Aucun contenu de compte ni secret n'a été lu.

## Vérification opérationnelle du 2 janvier 2027

- Supabase production `liftely` : `ACTIVE_HEALTHY`, PostgreSQL 17.11, région `eu-west-2` (Londres), 11 tables.
- RLS est activé sur les 11 tables. La requête sur `information_schema.role_table_grants` retourne zéro privilège de table pour `anon`, `authenticated` et `service_role`. Aucune policy RLS n'a été créée ou modifiée. Le backend continue d'accéder à PostgreSQL par sa connexion serveur privée ; ne pas exposer les tables via Data API sans concevoir et tester les policies.
- Comptages agrégés SQL (aucune ligne personnelle consultée) : 349 exercices, 2 utilisateurs, 2 sessions, 1 jeton d'action, 2 limites e-mail, 3 limites login, 7 séances, 16 séries, 8 associations séance/exercice, 0 templates, 0 associations de templates.
- Render production `liftely-api` : branche `main`, région Oregon (États-Unis), plan Free. Les noms des variables de responsable, adresse, contact confidentialité, hébergeur, région, fournisseur e-mail, URL publique et accès base de données sont présents. Les noms `LIFTELY_LOG_RETENTION` et `LIFTELY_BACKUP_RETENTION` sont absents au contrôle du 2 janvier ; le template `/privacy` doit donc rester en mode brouillon/noindex.
- Render staging est déployé depuis un commit de novembre 2026 ; le service est actif, mais les logs de requêtes ciblées ne contiennent pas de demandes auth sur la période vérifiée. Le staging n'est pas une preuve de livraison d'e-mail ou de bon fonctionnement sur appareil.
- Une fonction d'export JSON authentifiée `GET /auth/data-export` est ajoutée dans la branche PR #135. Elle exporte le compte, les séances, exercices, séries et templates sans inclure hash de mot de passe ni jetons. L'écran Paramètres propose « Exporter mes données » via la feuille de partage native. Les préférences et mesures locales de profil ne sont pas envoyées au serveur et ne figurent pas dans l'export.
- Suppression du compte dans l'application et demande Web sont déjà implémentées ; le parcours de suppression des données actives est couvert par les tests backend existants.

### Supabase staging — contrôle complémentaire

Le projet `liftely-staging` est `ACTIVE_HEALTHY`, avec deux migrations et 11 tables protégées par RLS, mais toutes les tables sont actuellement vides (0 exercice, 0 compte). Le service Render staging pointe encore vers une branche et un commit de novembre 2026. Ne pas utiliser cet environnement comme recette fonctionnelle complète tant que le catalogue d'exercices et la configuration e-mail n'ont pas été validés. Aucun compte de test ni donnée personnelle n'a été créé pendant cet audit.

## Données traitées

| Donnée | Finalité | Stockage / traitement |
| --- | --- | --- |
| Nom, adresse e-mail, date de création du compte | Création et gestion du compte, vérification d'adresse et récupération | Supabase PostgreSQL, schéma `public`, région `eu-west-2` (Londres) |
| Mot de passe | Authentification | Nouveaux mots de passe hachés avec Argon2id ; les anciens hashes PBKDF2-HMAC-SHA256 sont migrés vers Argon2id après une connexion réussie |
| Jeton de session | Maintenir la connexion | Stockage sécurisé natif / stockage navigateur ; seul le hash SHA-256 est conservé par l'API |
| Jeton d'action e-mail | Vérification, réinitialisation, suppression du compte | Seul le hash SHA-256 est conservé par l'API ; le jeton brut est inclus dans un lien temporaire |
| Identifiants de limitation e-mail/IP | Réduire les abus automatisés | Identifiants hachés dans PostgreSQL, avec durée de conservation limitée par la logique applicative |
| Séances, exercices, charges, répétitions, dates et templates | Suivi d'entraînement, historique et progression | Supabase PostgreSQL, région `eu-west-2` |
| Langue et thème | Restaurer les préférences d'affichage | Stockage local de l'application/navigateur ; non transmis à l'API |
| Mesures de profil (poids, taille, objectif) et photo | Personnalisation du profil | Stockage local de l'appareil selon le code profil ; non transmis à l'API |

## Fournisseurs et régions

- **API :** Render, service `liftely-api`, région Oregon (États-Unis).
- **Base de données :** Supabase PostgreSQL 17.11, région `eu-west-2` (Londres).
- **E-mails transactionnels :** Brevo API via HTTPS. La région de traitement et les conditions contractuelles doivent être vérifiées dans le compte Brevo.
- **Logs :** Render conserve des journaux de service et de requêtes selon les paramètres du compte. La durée exacte n'est pas renseignée dans l'environnement LIFTELY consulté.
- **Sauvegardes :** workflow d'archive chiffrée présent dans le dépôt ; la rétention de l'archive de sauvegarde est documentée à 7 jours dans le suivi opérationnel. La durée des sauvegardes gérées Supabase et une restauration de bout en bout restent à confirmer/tester.
- Aucun SDK d'analytics ou de publicité n'a été identifié dans les dépendances mobiles examinées. Cela ne permet pas de conclure sur les logs techniques des fournisseurs ni sur d'éventuels services activés hors dépôt. Recontrôler le build natif et la configuration des fournisseurs avant soumission.

Le service Render et la base Supabase sont dans des régions différentes. Cela peut augmenter la latence des requêtes, mais ne change pas la région de stockage de la base, qui est Londres.

## Cycle de vie des données

- Un nouveau compte n'est utilisable qu'après confirmation de l'adresse e-mail.
- Les comptes non vérifiés sont supprimés après 7 jours.
- Les liens de vérification expirent après 48 heures ; les liens de réinitialisation après 1 heure ; les liens de suppression après 24 heures. Chaque lien est à usage unique.
- Une réinitialisation de mot de passe révoque les sessions existantes.
- La confirmation de suppression du compte supprime le compte et ses données d'entraînement actives (séances, séries, templates, sessions et jetons d'action).
- Depuis Paramètres, la personne connectée peut exporter les données serveur sous forme JSON ; l'export exclut les secrets d'authentification.
- La durée de conservation des logs Render et des sauvegardes Supabase doit être confirmée dans les paramètres fournisseurs avant publication.

## Points à compléter avant publication

- Confirmer l'identité juridique exacte et l'adresse postale du responsable du traitement.
- Confirmer l'adresse de contact dédiée à la confidentialité.
- Confirmer les contrats de sous-traitance (DPA) et les sous-traitants de Render, Supabase et Brevo, leurs régions et les garanties de transfert hors EEE.
- Définir et renseigner les durées exactes de rétention des journaux et sauvegardes dans Render.
- Confirmer les paramètres de sauvegarde Supabase et réaliser une restauration isolée documentée.
- Vérifier la page publique de confidentialité et la page de suppression de compte.
- Revoir le build natif final et remplir Apple App Privacy et Google Play Data safety avec le mapping réel.

Les formulaires de store doivent refléter les données effectivement traitées par l'application et ses fournisseurs. Ne pas déclarer une rétention précise tant qu'elle n'a pas été vérifiée.

## Liens et références

- Politique de confidentialité : `https://liftely-api.onrender.com/privacy`
- Page de suppression de compte : `https://liftely-api.onrender.com/account-deletion`
- [Apple App Privacy](https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy)
- [Google Play Data safety](https://support.google.com/googleplay/android-developer/answer/10787469)
- [Google Play account deletion](https://support.google.com/googleplay/android-developer/answer/13327111)
- [Render logging](https://render.com/docs/logging)

**Statut :** inventaire technique actualisé, déclarations juridiques/store toujours en brouillon. Ne pas soumettre les formulaires tant que les éléments propriétaires/fournisseurs manquants ne sont pas confirmés.
