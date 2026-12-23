# Étape 1 : le besoin

## 1. L'utilisatrice

**Une responsable RH (ressources humaines) dans une PME.** Exemple fictif :
*Sophie, seule personne chargée des RH dans une société de conseil en
informatique d'environ 60 salariés.* Elle gère les contrats, les absences, les
départs et la paie avec un cabinet comptable. Elle connaît bien le Code du
travail, mais elle n'est pas juriste.

Son entreprise applique la **convention collective Syntec (IDCC 1486)**, celle
des bureaux d'études techniques, des cabinets d'ingénieurs-conseils et des
sociétés de conseil.

## 2. Le contexte

- Une **convention collective** est un texte négocié entre les représentants des
  employeurs et ceux des salariés d'un secteur. Elle complète le Code du travail
  et donne souvent des règles plus précises : durée de la période d'essai,
  préavis, indemnités, congés pour événements familiaux, maintien du salaire en
  cas de maladie, etc.
- Chaque convention a un numéro officiel, l'**IDCC**, qui sert à la retrouver.
- Le texte change avec le temps : des **avenants** (des modifications signées
  plus tard) ajoutent, remplacent ou suppriment des articles. Un article peut
  donc être **abrogé** (supprimé) ou remplacé par une nouvelle version.

> ⚠️ Ces explications sont générales. L'ordre exact entre la loi, la convention
> de branche et un accord d'entreprise dépend du sujet. On ne l'utilisera pas
> dans l'outil sans l'avoir vérifié sur Légifrance ou service-public.fr.

## 3. Le problème

Sophie reçoit des questions concrètes, souvent urgentes :

- « Quelle est la durée du préavis pour un cadre qui démissionne ? »
- « Combien de jours de congé pour le mariage d'un salarié ? »
- « La période d'essai d'un ETAM peut-elle être renouvelée ? »

Pour répondre, elle doit retrouver le bon article dans un texte long, découpé en
chapitres, avec des annexes et des avenants. C'est lent, et le risque est réel :
lire une **ancienne version** d'un article, ou un article qui ne concerne pas la
bonne catégorie de salariés (cadres ou ETAM).

Les outils généralistes (moteur de recherche, assistant d'IA classique) donnent
souvent une réponse **sans source** ou avec une source périmée. Sophie ne peut
pas s'appuyer sur une réponse qu'elle ne peut pas vérifier.

## 4. L'objectif

Construire un assistant gratuit et en ligne qui, pour une question posée en
français courant :

1. cherche les articles **en vigueur** de la convention Syntec qui répondent à
   la question ;
2. répond en quelques phrases simples, **seulement à partir de ces articles** ;
3. cite **l'article exact** (numéro, titre) avec un **lien vers Légifrance**
   pour vérifier ;
4. **refuse de répondre** quand les textes ne suffisent pas, et le dit
   clairement, plutôt que d'inventer.

Sophie gagne du temps pour trouver l'article, mais c'est elle qui lit le texte
et décide.

## 5. Ce que l'outil ne fait pas

- Il **ne remplace pas un conseil juridique**. Cette phrase est affichée en
  permanence.
- Il **ne connaît pas** les accords propres à l'entreprise de Sophie, ni son
  contrat de travail type, ni la jurisprudence (les décisions des tribunaux).
- Il **ne traite pas** le Code du travail en entier : seulement la convention
  collective, avec Syntec d'abord. Les conventions des hôtels-cafés-restaurants
  (IDCC 1979) et du commerce alimentaire (IDCC 2216) viendront seulement quand
  Syntec fonctionnera bien.
- Il **ne calcule pas** une indemnité ou un salaire précis.
- Il **n'enregistre aucune donnée personnelle**. Si une question contient un
  nom ou une situation précise (« Paul, arrêt maladie depuis… »), ces
  informations ne sont pas conservées.

## 6. Comment savoir si c'est réussi

Les seuils chiffrés seront fixés plus tard (étapes 3 et 9), à partir de vrais
tests. On ne met aucun chiffre ici sans l'avoir mesuré.

- **Bon article trouvé** : l'article cité est bien celui qui contient la règle.
- **Réponse fidèle** : chaque phrase de la réponse est appuyée par le texte cité.
- **Bon refus** : pour une question sans réponse dans la convention, l'outil
  refuse au lieu d'inventer.
- **Article en vigueur** : l'outil ne cite jamais un article abrogé.
- **Temps et coût** : on mesure le temps de réponse et le coût par question.
- La démo est accessible gratuitement par un lien.

## 7. Ce qu'il reste à vérifier (étape 2)

- **Où récupérer le texte** : la base KALI sur data.gouv.fr ou l'API Légifrance ?
  Laquelle est la plus simple pour un débutant ?
- **La licence** : a-t-on le droit de réutiliser et d'afficher ce texte, et à
  quelles conditions ?
- **La qualité du texte** : est-il propre, bien découpé par article, avec les
  annexes ?
- **Les dates** : peut-on savoir, pour chaque article, s'il est en vigueur,
  abrogé ou remplacé, et depuis quand ?
- **Le lien Légifrance** : peut-on construire un lien stable vers chaque article ?

## Petit lexique

| Mot | Sens simple |
|---|---|
| **RH** | Ressources humaines : le service qui gère les salariés (contrats, absences, départs). |
| **PME** | Petite ou moyenne entreprise. |
| **Convention collective** | Texte négocié pour un secteur, qui complète le Code du travail. |
| **IDCC** | Identifiant de la convention collective : son numéro officiel (1486 pour Syntec). |
| **Avenant** | Modification d'une convention, signée après le texte d'origine. |
| **Abrogé** | Supprimé : l'article ne s'applique plus. |
| **En vigueur** | Qui s'applique aujourd'hui. |
| **ETAM** | Employés, techniciens et agents de maîtrise : une des deux grandes catégories de salariés chez Syntec, avec les cadres. |
| **Légifrance** | Le site officiel de l'État qui publie les lois et les conventions collectives. |
| **Jurisprudence** | Les décisions des tribunaux, qui précisent comment appliquer les textes. |
