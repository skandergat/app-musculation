# LIFTELY — inventaire de confidentialité pour les stores

**Mise à jour de vérification : 2 janvier 2027.** Les contrôles fournisseurs ont été effectués en lecture seule. Aucun contenu de compte ni secret n'a été lu.

## Vérification opérationnelle du 2 janvier 2027

- Supabase production `liftely` : `ACTIVE_HEALTHY`, PostgreSQL 17.11, région `eu-west-2` (Londres), 11 tables.
- RLS est activé sur les 11 tables. La requête sur `information_schema.role_table_grants` retourne zéro privilège de table pour `anon`, `authenticated` et `service_role`. Aucune policy RLS n'a été créée ou modifiée. Le backend continue d'accéder à PostgreSQL par sa connexion serveur privée ; ne pas exposer les tables via Data API sans concevoir et tester les policies.
- Comptages agrégés SQL (aucune ligne personnelle consultée) : 349 exercices, 2 utilisateurs, 2 sessions, 1 jeton d'action, 2 limites e-mail, 3 limites login, 7 séances, 16 séries, 8 associations séance/exercice, 0 templates, 0 associations de templates.
- Render production `liftely-api` : branche `main`, région Oregon (États-Unis), instance Free et workspace Hobby. Les variables de responsable, adresse, contact confidentialité, hébergeur, région, fournisseur e-mail et URL publique sont configurées par nom. `LIFTELY_LOG_RETENTION` et `LIFTELY_BACKUP_RETENTION` ne sont pas définies dans Render ; le code fournit désormais des valeurs par défaut factuelles issues des offres fournisseurs. La page reste noindex tant que `LIFTELY_PRIVACY_APPROVED=true` n'a pas été explicitement validé par le responsable.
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
- **Sauvegardes externalisées :** GitHub Actions (runner hébergé GitHub, dump PostgreSQL temporairement en clair pendant l'exécution, artefact final chiffré AES-256/GPG). Dépôt public ; les lecteurs du dépôt peuvent télécharger l'artefact chiffré. Le DPA GitHub et la liste de sous-traitants doivent être vérifiés pour le compte et le service utilisés.
- **Logs :** La durée des journaux Render dépend du plan du workspace : Hobby 7 jours, Pro 14 jours, Scale/Enterprise 30 jours. Le compute du service est Free mais le plan du workspace n'est pas exposé par l'accès de lecture disponible ; il doit être confirmé dans le Dashboard. Les journaux sont stockés dans la région du service (Oregon). Supabase Free conserve les logs du projet 1 jour en standard ; la documentation prévoit une réduction à 1 heure en état dégradé après dépassement du quota de requêtes de logs. Les empreintes anti-abus applicatives e-mail/IP sont purgées après 24 heures.
- **Sauvegardes :** Supabase Free ne fournit pas de sauvegardes gérées téléchargeables. Le workflow GitHub Actions réalise un dump PostgreSQL quotidien, le valide, le chiffre en AES-256/GPG et conserve l'artefact 7 jours. Exécution de production #53288417811 réussie le 2 janvier 2027 ; artefact observé avec expiration le 9 janvier à 11:05 UTC. Le dépôt GitHub est public : l'artefact est téléchargeable par les lecteurs du dépôt sous forme chiffrée. Le workflow ne remplace pas un test de restauration complet ; aucun exercice de restauration isolé n'est attesté.
- Aucun SDK d'analytics ou de publicité n'a été identifié dans les dépendances mobiles examinées. Cela ne permet pas de conclure sur les logs techniques des fournisseurs ni sur d'éventuels services activés hors dépôt. Recontrôler le build natif et la configuration des fournisseurs avant soumission.

Le service Render et la base Supabase sont dans des régions différentes. Cela peut augmenter la latence des requêtes, mais ne change pas la région de stockage de la base, qui est Londres.

## Cycle de vie des données

- Un nouveau compte n'est utilisable qu'après confirmation de l'adresse e-mail.
- Les comptes non vérifiés sont supprimés après 7 jours.
- Les liens de vérification expirent après 48 heures ; les liens de réinitialisation après 1 heure ; les liens de suppression après 24 heures. Chaque lien est à usage unique.
- Une réinitialisation de mot de passe révoque les sessions existantes.
- La confirmation de suppression du compte supprime le compte et ses données d'entraînement actives (séances, séries, templates, sessions et jetons d'action).
- Depuis Paramètres, la personne connectée peut exporter les données serveur sous forme JSON ; l'export exclut les secrets d'authentification.
- Les durées des logs Render, des logs Supabase et des archives GitHub Actions sont maintenant documentées dans `docs/GDPR_PROCESSORS_RETENTION_AND_TRANSFERS.md`. La rétention des journaux internes des fournisseurs, des dossiers de support et des données de compte fournisseur reste soumise à leurs politiques propres.

## Points à compléter avant publication

- Confirmer l'identité juridique exacte et l'adresse postale du responsable du traitement.
- Confirmer l'adresse de contact dédiée à la confidentialité.
- Vérifier dans chaque compte l'entité contractante, l'applicabilité et la version des DPA Render, Supabase, Brevo et GitHub, ainsi que les listes de sous-traitants et garanties de transfert hors EEE. Les textes publics sont répertoriés dans `docs/GDPR_PROCESSORS_RETENTION_AND_TRANSFERS.md`.
- Réaliser une restauration isolée documentée et vérifier la conservation d'une copie chiffrée hors site privée.
- Confirmer dans le compte GitHub la rétention des logs d'exécution et la bonne protection des artefacts du dépôt public.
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
