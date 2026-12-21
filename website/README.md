# LIFTELY — site vitrine

Site vitrine statique, responsive, orienté présentation produit et partenaires/investisseurs. Aucun framework, build ou serveur applicatif requis.

## Contenu
- Présentation de LIFTELY et de sa proposition de valeur.
- Fonctionnalités existantes du MVP : catalogue gym/calisthenics, séances, historique, progression, templates, langues et thèmes.
- Vision, roadmap indicative et stack technique.
- Liens vers le dépôt source.
- Maquette de téléphone en HTML/CSS (illustration conceptuelle, pas une capture réelle de l'application).

## Déploiement gratuit sur Cloudflare Pages
1. Dans Cloudflare Dashboard, ouvrir **Workers & Pages → Create → Pages → Connect to Git**.
2. Connecter le dépôt `skandergat/app-musculation`.
3. Choisir la branche `website/liftely-showcase` pour la première preview (ou fusionner la branche dans main après revue).
4. Build settings : **Framework preset = None**, **Build command = (vide)**, **Build output directory = website**.
5. Déployer. Le site sera servi sous un sous-domaine `<nom-du-projet>.pages.dev`.
6. Choisir un nom de projet court, idéalement `liftely`, si disponible. L'adresse finale peut alors être `https://liftely.pages.dev` ; disponibilité du slug à confirmer lors de la création.
7. Pour connecter un domaine acheté plus tard : Pages → Custom domains, puis suivre les instructions Cloudflare.

## Notes avant publication publique
- Vérifier le slug Pages disponible et la branche réellement déployée.
- Ajouter de vraies captures de l'application lorsque celles-ci sont validées.
- Remplacer le mockup HTML par des captures authentiques si l'on souhaite présenter l'interface réelle.
- Ajouter une adresse de contact professionnelle confirmée.
- Ajouter les pages légales requises et une politique de confidentialité adaptée au site et à l'app.
- Vérifier la description et le statut du produit avant toute présentation à des investisseurs.
- Ne pas annoncer de date de sortie ni de fonctionnalités futures comme déjà disponibles.

## État de la vitrine
Le contenu décrit le projet à partir des informations du dépôt, mais le site n'est pas encore déployé. La roadmap est indicative ; le lancement App Store / Google Play n'est pas confirmé.
