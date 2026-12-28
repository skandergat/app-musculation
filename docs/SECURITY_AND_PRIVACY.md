# Sécurité et confidentialité

## Actifs et menaces
Actifs : comptes, e-mails, hash de mots de passe, jetons, historiques d'entraînement, base PostgreSQL, clés fournisseurs et sauvegardes. Menaces : prise de compte, accès horizontal IDOR/BOLA, fuite de secrets, erreurs de migration, dépendances compromises et sauvegardes/logs non chiffrés.

## Contrôles identifiés
- Hash mot de passe : Argon2id est utilisé pour les nouvelles inscriptions et réinitialisations (m=19 456 KiB, t=2, p=1). Les nouveaux mots de passe doivent contenir 15 à 256 caractères. Les hashes PBKDF2-HMAC-SHA256 historiques (200 000 tours) restent vérifiables et sont migrés automatiquement après une connexion réussie. La version de rollback PR #86 sait lire les deux formats. Ne jamais rollback vers une version antérieure à #86 après activation des écritures Argon2id.
- Hash SHA-256 des jetons d'action et de session persistés.
- Jetons d'action temporaires et à usage unique.
- Stockage mobile natif SecureStore ; stockage local Web à évaluer face au risque XSS.
- Rate limits login/e-mail avec tables dédiées.
- Vérification de propriété des séances/templates.
- Validation stricte des valeurs numériques et taille de requête limitée.
- CORS par allowlist, en-têtes HTTP de sécurité et HTTPS production.
- CI : cycle de vie compte, isolation, sécurité, PostgreSQL, lint, TypeScript et export.

## Supabase
RLS actif sur 11 tables. Après la migration `20261113114438`, aucun grant direct de table, séquence ou fonction publique ne subsiste pour `anon`, `authenticated` ou `service_role` ; les trois rôles ne peuvent pas lire `public.exercices`. Le client mobile ne doit pas accéder à la Data API ; le backend utilise `LIFTELY_DATABASE_URL`. Le signal `rls_enabled_no_policy` est informatif dans ce modèle : ne pas ajouter de policies permissives pour le supprimer. Les default ACL du rôle créateur `postgres` sont durcis pour les futurs objets. Limite platform-managed : `supabase_admin` conserve ses default ACL, mais aucun des 17 objets publics applicatifs existants n'est détenu par ce rôle ; les migrations applicatives doivent continuer à être exécutées par `postgres`. Réauditer les ACL si des objets publics sont créés par un rôle Supabase interne.

## Dépendances et analyse statique
CodeQL analyse chaque semaine le code Python et JavaScript/TypeScript ; Dependabot vérifie mensuellement npm, pip et GitHub Actions et ouvre des propositions soumises à revue. Aucun auto-merge n'est activé. 

## Dépendances et analyse statique

CodeQL analyse le code Python et JavaScript/TypeScript ; Dependabot propose des mises à jour npm, pip et GitHub Actions soumises à revue. Aucun auto-merge n'est activé.

**État historique de `main` (SDK 57) :** l'audit réalisé après fusion de la PR #78 rapportait 0 vulnérabilité npm, Expo Doctor 21/21, et CI verte pour npm ci, traductions, lint, TypeScript, export Web, intégration PostgreSQL et CodeQL. La PR #92 a ajouté `pip-audit` à la CI Python ; un résultat antérieur indiquait `No known vulnerabilities found`.

**Candidat release SDK 58 (branche `chore/expo-sdk-58-upgrade`, audit du 26 décembre 2026) :** TypeScript, ESLint, traductions FR/EN/AR/DE, isolation API preview et export Web étaient annoncés verts. Expo Doctor signalait 12 incompatibilités de versions SDK 58 ; l'audit npm signalait 1 vulnérabilité critique transitive, 1 modérée et 2 faibles. Ces résultats sont historiques et doivent être reconfirmés sur le HEAD actuel par CI avant fusion ou build.

Ne pas présenter l'état SDK 57 comme preuve de sécurité de SDK 58. Ne pas utiliser `npm audit fix --force` ni effectuer de downgrade Expo/RN aveugle. Traiter les vulnérabilités via une branche dédiée, vérifier les versions compatibles Expo et relancer tous les contrôles.

## Données personnelles
Données : nom, e-mail, hash mot de passe, jetons, séances, charges, répétitions, templates et historique. Langue/thème locaux. Base Londres ; API Render Oregon ; e-mails via Brevo. Les nouveaux mots de passe sont hashés en Argon2id ; les anciens hashes PBKDF2 restent vérifiables et sont migrés après connexion réussie. La durée réelle de conservation des logs et des sauvegardes doit être confirmée auprès des fournisseurs avant toute déclaration publique.

## Avant commercialisation
À compléter avec le propriétaire/conseil : identité et adresse du responsable, contact, bases légales, finalités, durées par catégorie, contrats de sous-traitance, transferts internationaux, droits des personnes, politique de confidentialité, procédure d'effacement, déclarations Apple App Privacy et Google Play Data safety. Ce document est un inventaire technique, pas une certification RGPD ni un avis juridique.

## Secrets
Garder les secrets dans Render, GitHub Secrets et coffres fournisseurs. Rotation lors d'une cession. Jamais de DSN/clé dans un commit, issue ou variable EXPO_PUBLIC ; pas de jetons bruts dans les logs ni de dumps en clair dans un dépôt public.


Référence paramètres : [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
