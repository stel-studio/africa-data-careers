# Activer les comptes candidats

Le site GitHub Pages reste public. Les comptes et fichiers sont stockés dans un projet Supabase distinct. Aucun CV ni identifiant privé ne doit être ajouté au dépôt GitHub.

## Configuration du projet
1. Créer un projet Supabase (choisir une région européenne si approprié). Examiner les limites et coûts du plan retenu.
2. Exécuter la migration `supabase/migrations/202612160001_candidate_accounts.sql` avec le SQL Editor. Elle crée la table, un bucket privé de 10 Mo par fichier et les règles RLS par utilisateur.
3. Authentication > URL Configuration : définir Site URL et autoriser la redirection exacte `https://stel-studio.github.io/africa-data-careers/`.
4. Activer le fournisseur email et conserver un modèle de magic link incluant ConfirmationURL. Pour une utilisation publique, configurer un SMTP autorisé et vérifier les limites et délivrabilité. Ne jamais mettre les identifiants SMTP dans GitHub.
5. Pour Google, configurer le fournisseur OAuth dans Supabase et la console Google Cloud, y compris le callback fourni par Supabase. Garder googleEnabled=false tant que le fournisseur n'est pas activé.
6. Modifier docs/account-config.js avec l'URL publique du projet et la clé publishable sb_publishable_... uniquement. Ne jamais utiliser une clé secret/service_role.
7. Vérifier la publication sur GitHub Actions et le site public.

## Tests indispensables avant ouverture
- Deux utilisateurs différents : chacun retrouve uniquement ses propres favoris, entreprises, profil et CV.
- Un utilisateur non connecté ne peut ni lister ni lire ni modifier la table ni le bucket.
- Connexion par lien email, déconnexion, reconnexion sur un autre navigateur.
- Dépôt, récupération, remplacement et suppression du CV.
- Les données du mode invité ne sont pas importées automatiquement.
- Aucun contenu de CV dans GitHub, les logs publics ou les URLs.
- Vérifier les limites de fichier, le comportement hors connexion, les erreurs, et la suppression des données.
- Définir les modalités de confidentialité, durée de conservation et suppression du compte avant lancement public.

## Limites de cette version
Les brouillons de candidature sont basés sur les informations saisies par le candidat. Il ne s'agit pas encore d'une analyse IA du CV. L'ouverture de l'application de messagerie ne constitue pas un envoi. Toute future intégration IA doit rester facultative, être exécutée côté serveur, informer le candidat du traitement de ses données, et ne jamais inventer des expériences. Aucun envoi automatique de candidatures n'est activé.
