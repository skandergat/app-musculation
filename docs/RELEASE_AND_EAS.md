# Builds EAS et publication mobile

## État
La branche candidate `chore/expo-sdk-58-upgrade` prépare Expo SDK 58 / React Native 0.88 / React 19.3 et Expo Router. La PR #139 a été fusionnée dans cette branche au commit `7780899110c6e3779cbffed278dc1cc548b8b7e8` après succès des trois workflows CI (`mobile-validate`, `validate`, `postgres-adapter`). La PR #121 vers `main` reste ouverte et non fusionnée. Les validations applicatives de la branche candidate sont vertes dans la PR #139 ; les derniers commits documentaires ne changent pas le code. Un build Android Preview a été installé et testé sur appareil ; il ne remplace pas une recette iOS. Aucun test iPhone réel n'est attesté. La branche `main` reste sur SDK 57 tant que la migration n'est pas fusionnée. Schéma URL : `liftely://`. Les identifiants sont déjà configurés : iOS bundle ID et Android package `com.liftely.app`, version `1.0.0`, EAS owner `skanderbali2026`, project ID `bc5dd394-30a7-4786-a37d-7716b072dfbb`. Assets présents dans `mobile/assets/images/` : icon.png, android-icon-foreground.png, android-icon-background.png, android-icon-monochrome.png, favicon.png et splash-icon.png. L'icône actuelle est encore bleue et ne correspond pas à la palette blanche/verte et verte/noire validée ; elle doit être remplacée avant la release.

## EAS
`mobile/eas.json` définit les profils development, preview et production, ainsi que submit.production. Le paquet expo-dev-client est installé pour le profil development. Le projet EAS est déjà lié dans `mobile/app.json` au compte `skanderbali2026` avec l'identifiant `bc5dd394-30a7-4786-a37d-7716b072dfbb`. Vérifier que le propriétaire conserve l'accès au compte et aux credentials Apple/Google ; ne pas recopier de secret dans Git.

Avant un build de production :
- confirmer les comptes développeur Apple/Google et les credentials de signature ;
- finaliser la politique de confidentialité et les pages publiques (la page actuelle reste préliminaire/noindex) ;
- obtenir une CI verte sur le HEAD retenu et une revue de vulnérabilités ;
- effectuer une recette iOS sur iPhone réel et une recette Android complète ;
- valider les captures stores, les déclarations App Privacy/Data Safety et les informations du responsable de traitement.

## Identifiants confirmés
- iOS bundle ID : `com.liftely.app`.
- Android package : `com.liftely.app`.
- Version Expo : `1.0.0`.
- EAS owner : `skanderbali2026`.
- EAS project ID : `bc5dd394-30a7-4786-a37d-7716b072dfbb`.
- `mobile/eas.json` utilise `appVersionSource: remote` et `autoIncrement: true` pour le profil production. Ne pas changer les identifiants après publication sans plan de migration.

## Commandes
Depuis `mobile/` :
~~~powershell
npm ci
npx.cmd eas-cli@latest login
npx.cmd eas-cli@latest project:init
npx.cmd eas-cli@latest config
npx.cmd expo-doctor
~~~

Builds :
~~~powershell
npx.cmd eas-cli@latest build --profile development --platform android
npx.cmd eas-cli@latest build --profile preview --platform all
npx.cmd eas-cli@latest build --profile production --platform all
~~~

Soumission :
~~~powershell
npx.cmd eas-cli@latest submit --profile production --platform android
npx.cmd eas-cli@latest submit --profile production --platform ios
~~~

Vérifier les quotas et coûts EAS avant de lancer les builds. Les frais Apple Developer et Google Play sont distincts du budget de développement.

## Checklist
- [ ] CI et tests PostgreSQL verts
- [ ] Version/build number à jour
- [ ] Bundle IDs confirmés et disponibles
- [ ] EAS project ID lié au compte propriétaire
- [ ] Icônes/splash validés sur appareils
- [ ] Permissions natives minimales
- [ ] Deep links et liens e-mail testés
- [ ] Privacy et suppression de compte publiées
- [ ] App Privacy / Data safety renseignés
- [ ] Preview testée iOS et Android
- [ ] Rollback et monitoring prêts

## Séparation API preview / production

Les profils EAS ne doivent jamais partager implicitement leur backend :
- `development` utilise le backend local ou une URL de développement explicite.
- `preview` utilise l'environnement EAS `preview` et exige une variable `EXPO_PUBLIC_API_URL` configurée vers un backend de staging dédié.
- `production` utilise l'URL API de production.

Le profil `preview` ne contient volontairement plus l'URL Render de production. Le module `mobile/src/config/api.ts` échoue maintenant de façon explicite si une preview n'a pas d'URL dédiée ou si cette URL pointe vers `liftely-api.onrender.com`. Cela évite qu'une build de test touche la base de production par erreur.

**Conséquence assumée :** tant que le backend de staging n'est pas créé et que `EXPO_PUBLIC_API_URL` n'est pas définie dans l'environnement EAS `preview`, la build preview doit échouer plutôt que d'utiliser la production. Ne pas contourner ce garde-fou.

## Staging sans coût récurrent

- Une branche Supabase payante à l'heure n'est pas retenue : le tarif vérifié est de 0,01344 USD/heure (environ 9,80 USD sur 30 jours si elle reste active).
- Le projet Supabase de production ne doit pas être cloné ni modifié pour les tests.
- Le backend prend en charge SQLite via `LIFTELY_DB_PATH` lorsque `LIFTELY_DATABASE_URL`, `SUPABASE_DB_URL` et `DATABASE_URL` sont absentes. Une copie locale de la base de test et des données synthétiques peuvent donc servir aux tests développeur sans credentials de production.

### Démarrer un backend local isolé sous Windows / PowerShell

Depuis la racine du dépôt, créer une base staging déterministe depuis le fixture public assaini (349 exercices, aucun compte ni historique) :

~~~powershell
python scripts/create_liftely_staging_sqlite.py --output "$env:USERPROFILE\LIFTELY-Backups\staging\liftely-staging.sqlite"
~~~

Le script vérifie l'intégrité SQLite, les clés étrangères et le nombre exact de lignes. Il refuse d'écraser un fichier existant et refuse de créer le fichier à l'intérieur du dépôt.

Pour initialiser un **nouveau projet PostgreSQL staging uniquement**, définir localement `LIFTELY_DATABASE_URL` avec le DSN du projet staging (jamais celui de production), puis exécuter :

~~~powershell
python backend\migrate_sqlite_to_postgres.py --source "$env:USERPROFILE\LIFTELY-Backups\staging\liftely-staging.sqlite" --create-schema
~~~

L'importeur lit la source SQLite en lecture seule, refuse les données cibles existantes non identiques et réalise l'import dans une transaction.

Après l'import, appliquer dans **le projet staging uniquement** tous les fichiers `supabase/migrations/*.sql` dans l'ordre chronologique, y compris `20261114122500_enable_rls_all_liftely_tables.sql`. Cette dernière migration active RLS sur les onze tables et retire les privilèges Data API de `anon`, `authenticated` et `service_role`, comme sur la production. Aucun accès direct Data API ne doit être ajouté : l'application passe par Flask. Vérifier ensuite que les onze tables ont RLS activé et qu'aucune de ces trois rôles ne possède de privilège SELECT. Retirer ensuite le DSN de l'environnement PowerShell.

Dans un terminal PowerShell dédié, lancer le backend exclusivement sur cette copie :

~~~powershell
$env:LIFTELY_DB_PATH = "$env:USERPROFILE\LIFTELY-Backups\staging\liftely-staging.sqlite"
Remove-Item Env:LIFTELY_DATABASE_URL,Env:SUPABASE_DB_URL,Env:DATABASE_URL -ErrorAction SilentlyContinue
python backend\app.py
~~~

Dans un second terminal, depuis `mobile\`, lancer Expo en développement local (ne pas créer de build EAS Preview tant que le backend distant de staging n'existe pas) :

~~~powershell
$env:EXPO_PUBLIC_APP_ENV = "development"
$env:EXPO_PUBLIC_API_URL = ""
npx.cmd expo start --lan
~~~

Le téléphone et le PC doivent être sur le même réseau Wi-Fi. Vérifier que le journal du backend indique SQLite, et non PostgreSQL. Ne jamais définir de DSN Supabase de production dans ces terminaux.
- Les tests CI PostgreSQL utilisent une base éphémère dédiée ; ils ne doivent jamais recevoir le DSN de production.
- Un service Render staging existe : `liftely-api-staging`, plan Free, branche `chore/staging-supabase-bootstrap`, région Frankfurt. Son dernier déploiement observé est le commit `9b34ea2b8e526f86df6e841dd403cd76aede80eb` (15 novembre 2026) et il peut s'endormir après inactivité. Le projet Supabase staging `liftely-staging` est `ACTIVE_HEALTHY`. Avant d'utiliser la build Preview, mettre à jour le backend staging vers un commit vérifié, confirmer la connexion à la base staging et refaire les parcours d'authentification ; ne jamais pointer Preview vers la production.

Le profil preview ne devient utilisable sur appareil qu'après déploiement du backend de staging, définition de l'URL EAS preview et test de non-régression.

## URL API des builds

Le profil production utilise `https://liftely-api.onrender.com`. Le profil preview est maintenant isolé et protégé contre un repli silencieux sur la production. Le profil development conserve son fallback réseau local.
