# LIFTELY — correctif de sélection d'environnement EAS

Date : 1 janvier 2027  
Branche : `fix/eas-dev-env-runtime-selection`  
PR : #128 (brouillon, cible `chore/expo-sdk-58-upgrade`)

## Problème identifié

EAS définit `NODE_ENV=production` pendant la génération du bundle JavaScript, y compris pour le profil EAS `development`. Le code précédent utilisait `NODE_ENV` pour décider si l'application était en mode production. Une build EAS Development sans URL API explicite pouvait donc être traitée comme une build de production et échouer au démarrage.

## Correctif

- Le mode applicatif est désormais déterminé par `EXPO_PUBLIC_APP_ENV`.
- Le profil `development` conserve le fallback API local même si `NODE_ENV=production`.
- Le profil `preview` exige une URL HTTPS dédiée et refuse le domaine de production.
- Le profil `production` exige l'URL HTTPS officielle `liftely-api.onrender.com`.
- Les URLs contenant des identifiants intégrés sont rejetées.

## Tests ajoutés ou renforcés

- EAS Development avec `NODE_ENV=production` et sans URL API.
- Hôte Expo LAN IPv4.
- Hôte Expo LAN IPv6.
- Preview avec URL staging HTTPS.
- Refus Preview sans URL ou pointant vers la production.
- Refus des URLs HTTP et relatives en production/preview.
- Refus d'un domaine API non officiel en production.
- Vérification statique que `NODE_ENV` ne sélectionne plus l'environnement applicatif.

## Statut de validation

Les premiers jobs GitHub ont détecté une erreur d'échappement dans le nouveau motif de suppression des slashs finaux. Ce motif a été corrigé dans le commit suivant. La validation CI de la version corrigée doit encore être observée ; aucun résultat vert n'est revendiqué ici.

Aucun déploiement, build natif, changement de base de données ou publication n'a été exécuté.
