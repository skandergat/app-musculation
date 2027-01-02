# LIFTELY — registre des sous-traitants, transferts et preuves contractuelles

**État vérifié : 2 janvier 2027 — dossier technique, non-avis juridique.**

Ce registre décrit les prestataires effectivement identifiés dans le code, la configuration Render et le workflow de sauvegarde. Il distingue les faits publiquement vérifiables des éléments contractuels qui nécessitent un contrôle dans les comptes propriétaires.

## 1. Synthèse du flux

| Prestataire | Rôle pour LIFTELY | Données transmises / accessibles | Localisation vérifiée | Garanties publiques | Statut contractuel côté compte |
|---|---|---|---|---|---|
| Render | Hébergement de l'API Flask et journaux de service | Requêtes API, identifiants techniques, données en transit vers l'API ; journaux et erreurs applicatives | Service liftely-api, Oregon, États-Unis | DPA Render public ; DPA prévoit DPF et/ou clauses contractuelles types pour les transferts concernés ; liste de sous-traitants sur Render Trust | DPA accessible publiquement ; l'acceptation/portée contractuelle dans le compte LIFTELY n'est pas vérifiable par les outils disponibles |
| Supabase | Base PostgreSQL de production | Compte, e-mail, hashes d'authentification, séances, séries, historiques et templates | Projet liftely, région eu-west-2 — Londres, Royaume-Uni | DPA Supabase public ; clauses contractuelles types pour les transferts concernés ; données de base et sauvegardes, lorsqu'elles existent, rattachées à la région du projet | DPA incorporé aux conditions Supabase selon son texte ; date et entité contractante du compte à confirmer par le propriétaire |
| Brevo | Envoi des e-mails transactionnels | Adresse destinataire, nom expéditeur, sujet, corps du message et URL de vérification/réinitialisation/suppression contenant un jeton temporaire | Brevo indique héberger ses bases de données dans l'UE, notamment Belgique, avec infrastructures OVH en France et Allemagne | DPA dans les Conditions d'utilisation ; documentation Brevo sur sous-traitants et transferts ; Brevo, Inc. figure comme participant actif au EU-US DPF au contrôle du 2 janvier 2027 | DPA disponible dans les Conditions ; acceptation/entité du compte Brevo LIFTELY et annexes en vigueur à vérifier par le propriétaire |
| GitHub Actions | Exécution du dump PostgreSQL, chiffrement et stockage temporaire de l'artefact de sauvegarde | Le runner traite temporairement le dump en clair avant chiffrement ; l'artefact conservé est chiffré AES-256 | Région du runner non fixée dans le workflow ; traitement GitHub global / États-Unis et autres pays possibles selon sa documentation | GitHub DPA publié ; SCC pour les transferts applicables ; politique de sous-traitants GitHub | L'applicabilité exacte du DPA au compte GitHub personnel/Free et aux Actions de ce dépôt doit être vérifiée par le propriétaire |

**Important :** le fait qu'un DPA soit publié ne prouve pas à lui seul qu'il est applicable au bon cocontractant, à la bonne entité, au bon service et à la date d'utilisation. Aucun outil disponible ne permet de certifier la signature, l'acceptation ou l'archivage des versions contractuelles dans les comptes Render, Supabase, Brevo et GitHub.

## 2. Transferts hors EEE et garanties

### Render — États-Unis
- Le service API de production tourne dans la région Oregon et son compute est Free.
- La rétention des journaux dépend du plan du workspace Render, distinct du compute Free du service : Hobby 7 jours, Pro 14 jours, Scale/Enterprise 30 jours. L'accès disponible n'expose pas le plan workspace ; il doit être confirmé dans le Dashboard avant de publier une durée unique.
- Les journaux Render sont conservés dans la région du service qui les a générés.
- Le DPA Render prévoit l'utilisation du Data Privacy Framework lorsque celui-ci s'applique et, à défaut, des clauses contractuelles types de l'UE.
- Render publie une liste de sous-traitants et un mécanisme de notification des changements sur son Trust Center.
- La liste publique de sous-traitants inclut notamment des fournisseurs d'infrastructure, de réseau et d'observabilité ; la présence sur cette liste ne signifie pas que chaque sous-traitant traite nécessairement les données LIFTELY.

### Supabase — Royaume-Uni et opérations internationales
- Le projet PostgreSQL est localisé à Londres (eu-west-2), au Royaume-Uni. Le Royaume-Uni est hors UE/EEE ; la base primaire est dans cette région.
- Le DPA précise que les logs système, la télémétrie, les dossiers de support et certaines données nécessaires à l'exploitation peuvent être traités dans d'autres lieux.
- La documentation Supabase indique des opérations et équipes de support pouvant impliquer Singapour et les États-Unis, avec SCC et mesures complémentaires pour les transferts concernés.
- Le DPA et la FAQ de résidence/transferts doivent être conservés dans le dossier contractuel du compte.

### Brevo — stockage annoncé dans l'UE et transferts éventuels
- La documentation Brevo indique un hébergement de ses bases de données dans l'UE, notamment sur Google Cloud en Belgique, avec OVH en France et Allemagne.
- Brevo, Inc. apparaît dans le registre officiel Data Privacy Framework comme participant actif EU-US, UK et Swiss au 2 janvier 2027 ; la certification consultée indique une échéance de renouvellement au 26 février 2027.
- Ne pas présenter cette certification comme la preuve que tous les flux Brevo restent dans l'UE : le DPA et la liste contractuelle des sous-traitants font foi pour chaque traitement.

### GitHub Actions — exécution et artefacts de sauvegarde
- Le workflow utilise un runner GitHub-hosted pour lancer pg_dump, vérifier le dump, le chiffrer avec GPG/AES-256 et publier uniquement le fichier chiffré.
- Le dump existe temporairement en clair dans l'environnement éphémère du runner avant chiffrement ; le workflow le supprime ensuite.
- Le dépôt est public. Les lecteurs du dépôt peuvent télécharger les artefacts ; le fichier publié est chiffré, mais cette exposition rend impératif le maintien d'une phrase secrète longue, unique et hors GitHub.
- Le workflow exige une phrase secrète d'au moins 32 caractères, mais cette vérification de longueur ne prouve pas son entropie ni l'absence de réutilisation. Ne jamais placer la phrase secrète dans le dépôt, les logs ou un ticket.

## 3. Politique de conservation — valeurs vérifiées

| Catégorie | Durée / règle | Source et niveau de preuve |
|---|---|---|
| Compte et données d'entraînement actifs | Tant que le compte existe ; effacement des données actives après demande de suppression confirmée | Code API et parcours de suppression |
| Comptes non vérifiés | 7 jours après création | PENDING_ACCOUNT_RETENTION_DAYS = 7 et purge périodique |
| Sessions | Expiration à 30 jours ; suppression lors du nettoyage après expiration | SESSION_DURATION_DAYS = 30, nettoyage périodique |
| Jetons de vérification | 48 heures | EMAIL_VERIFICATION_TTL_HOURS = 48 |
| Jetons de réinitialisation | 1 heure | PASSWORD_RESET_TTL_HOURS = 1 |
| Jetons de suppression | 24 heures | ACCOUNT_DELETION_TTL_HOURS = 24 |
| Empreintes anti-abus e-mail/IP | 24 heures | Requêtes de purge window_start <= now - 1 day |
| Logs de service Render | Dépend du plan du workspace : Hobby 7 jours, Pro 14 jours, Scale/Enterprise 30 jours. Le service liftely-api est sur le compute Free, mais cela ne révèle pas le plan du workspace ; celui-ci n'a pas pu être lu via l'accès disponible. Stockage dans la région du service. | Documentation Render Logging ; plan du workspace à confirmer dans le Dashboard |
| Logs projet Supabase Free | 1 jour en fonctionnement standard ; peut tomber à 1 heure en état dégradé après dépassement du quota de requêtes logs | Documentation Supabase Logs in Studio / Manage Logs usage |
| Sauvegardes gérées Supabase | Non disponibles sur le plan Free contrôlé | Documentation Supabase Database Backups |
| Artefacts de sauvegarde GitHub Actions | 7 jours après création | retention-days: 7 dans le workflow et artefact de production réellement observé |
| Logs d'exécution GitHub Actions | Politique générale du dépôt ; pas utilisés comme rétention des données métier. Le workflow évite d'écrire le dump ou les secrets dans les logs | Workflow ; paramètres de rétention des Actions à recontrôler dans le dépôt |

### Preuve de la dernière sauvegarde de production contrôlée
- Workflow : LIFTELY encrypted Supabase backup.
- Exécution : https://github.com/skandergat/app-musculation/actions/runs/53288417811
- État : succès ; étapes dump, validation, chiffrement et upload réussies.
- Artefact : liftely-supabase-backup-53288417811.
- Création : 2 janvier 2027 à 11:05 UTC.
- Expiration affichée par l'API GitHub : 9 janvier 2027 à 11:05 UTC.
- SHA-256 de l'artefact : 68e9fae258b455a0ddcd90c9e0d0508503ac3ff29b302937c0d13db4fa9f786e.
- Le workflow vérifie la lisibilité du dump et sa décryption, mais **ne réalise pas de restauration complète sur une base isolée**. La restauration reste à tester.

### Conséquence d'une suppression de compte
La suppression efface les données de la base active. Une copie antérieure présente dans une archive chiffrée peut subsister jusqu'à l'expiration de l'artefact concerné, au maximum 7 jours après sa création. Les demandes de suppression doivent être prises en compte lors des restaurations : ne pas réintroduire durablement un compte supprimé à partir d'une sauvegarde antérieure.

## 4. Points de sécurité et améliorations opérationnelles

1. Maintenir une phrase secrète GPG unique d'au moins 32 caractères dans GitHub Actions Secrets, jamais dans le dépôt. La longueur minimale est contrôlée par le workflow ; l'entropie et le stockage hors GitHub restent une responsabilité opérationnelle.
2. Prévoir une copie chiffrée hors site et privée, distincte des artefacts du dépôt public. Aucune copie secondaire privée n'a été vérifiée au cours de cet audit.
3. Réaliser un exercice de restauration sur une base isolée, vérifier le catalogue, les contraintes, les rôles et les données, puis consigner le résultat sans utiliser les données restaurées en production.
4. Vérifier périodiquement les versions des DPA, listes de sous-traitants, régions et mécanismes de transfert.
5. Contrôler le contenu des journaux après les prochains déploiements afin d'éviter l'écriture d'adresses e-mail, jetons, corps de requêtes, mots de passe ou DSN.
6. Revoir la nécessité de conserver les identifiants anti-abus et documenter leur finalité sécurité ; leur purge applicative est fixée à 24 heures.
7. Maintenir LIFTELY_PRIVACY_APPROVED absent ou à false tant que le responsable n'a pas validé l'identité, l'adresse, le contact, les contrats et les déclarations de stores.

## 5. DPA et références officielles

- Render DPA : https://render.com/dpa
- Render Trust / sous-traitants : https://render.com/trust
- Render logs et rétention : https://render.com/docs/logging
- Supabase DPA : https://supabase.com/legal/customer-resources/data-processing-addendum
- Supabase résidence et transferts : https://supabase.com/legal/privacy-resources/data-residency-and-transfers-faq
- Supabase backups : https://supabase.com/docs/guides/platform/backups
- Supabase logs : https://supabase.com/docs/guides/observability/logs
- Brevo DPA : Conditions d'utilisation Brevo, section « Accord sur le traitement des données à caractère personnel (DPA) » ; aide : https://help.brevo.com/hc/fr/articles/15403782599570-O%C3%B9-trouver-l-accord-de-traitement-des-donn%C3%A9es-DPA
- Brevo lieux de stockage : https://help.brevo.com/hc/fr/articles/360001005510-Lieux-de-stockage-des-donn%C3%A9es
- Brevo conformité RGPD : https://help.brevo.com/hc/fr/articles/360001258744-Comment-l-organisation-Brevo-se-conforme-t-elle-au-RGPD
- Brevo Inc. DPF : https://www.dataprivacyframework.gov/participant/10010
- GitHub DPA : https://github.com/customer-terms/github-data-protection-agreement
- GitHub sous-traitants : https://docs.github.com/en/site-policy/privacy-policies/github-subprocessors
- GitHub rétention Actions : https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository

## 6. Actions finales réservées au propriétaire du compte

- [ ] Ouvrir les documents juridiques du compte Render et confirmer l'entité cliente, l'applicabilité du DPA et la version applicable.
- [ ] Vérifier dans le compte Supabase l'entité contractante, les conditions acceptées et le DPA applicable.
- [ ] Vérifier dans Brevo les Conditions d'utilisation acceptées, le DPA, la liste des sous-traitants et le paramétrage du compte transactionnel.
- [ ] Vérifier l'applicabilité du GitHub DPA au compte et à l'utilisation de GitHub Actions.
- [ ] Confirmer l'identité légale, l'adresse postale et le contact confidentialité du responsable LIFTELY.
- [ ] Faire valider les bases légales, la qualification éventuelle des données de fitness comme données de santé au sens de l'article 9 du RGPD, et les mentions publiques par le responsable ou un conseil compétent.
- [ ] Après ces contrôles seulement, définir LIFTELY_PRIVACY_APPROVED=true dans Render et déployer la version validée.

**Conclusion :** les durées Supabase Free, des empreintes anti-abus et des archives automatisées sont documentées à partir des offres et exécutions réelles. La durée Render est cadrée par plan mais le plan du workspace doit encore être confirmé (ne pas confondre avec le compute Free du service). Les DPA et garanties de transfert sont identifiés et reliés à leurs sources officielles. L'acceptation contractuelle des comptes et la validation juridique du responsable restent des preuves que seul le titulaire des comptes peut fournir.
