# SLA, SLO, SLI

## Définitions

- **SLI** (Service Level *Indicator*) : une **mesure** objective du service, calculée
  automatiquement. Exemple : « il s'est écoulé 3 h depuis la dernière mise à jour de l'entrepôt ».
- **SLO** (Service Level *Objective*) : la **cible** interne que l'équipe se fixe pour un SLI.
  Exemple : « la fraîcheur doit rester inférieure à 26 h ».
- **SLA** (Service Level *Agreement*) : l'**engagement** pris envers les utilisateurs du service
  (ici les analystes), avec ce qui se passe s'il n'est pas tenu. Il s'appuie sur les SLO, en
  général avec une marge : on vise mieux en interne que ce qu'on promet.

En résumé : le SLI mesure, le SLO fixe la barre, le SLA promet.

## Notre SLA

> Les données de ventes de la veille sont disponibles dans l'entrepôt NovaShop chaque jour
> avant 8 h, complètes et contrôlées. Un incident est signalé sur Slack dès qu'il survient
> et traité dans la journée ouvrée. L'historique est sauvegardé et restaurable.

## Indicateurs mesurés (vue `ops.v_sla`, tableau de bord Grafana)

| # | SLI | Calcul | SLO |
|---|-----|--------|-----|
| 1 | Fraîcheur des données | heures depuis le dernier `dbt_run` réussi | ≤ 26 h |
| 2 | Taux de réussite | % d'étapes non en erreur sur 7 jours | ≥ 95 % |
| 3 | Durée de la chaîne | durée du dernier run complet | ≤ 10 min |
| 4 | Qualité | % de lignes rejetées au dernier run complet | ≤ 2 % |
| 5 | Tests dbt | % de tests réussis au dernier run complet | 100 % |
| 6 | Sauvegarde complète | âge de la dernière sauvegarde complète réussie | ≤ 26 h |
| 7 | Sauvegarde partielle | âge de la dernière sauvegarde du schéma snapshots | ≤ 2 h |
| 8 | Délai de rétablissement | temps moyen entre une erreur et le succès suivant de la même étape (30 j) | ≤ 24 h |

Toutes les mesures viennent du journal `etl_log.csv` (copié dans `ops.etl_log` en fin de
chaîne) : les étapes de la chaîne, de la maintenance et des sauvegardes y écrivent toutes.

## Où regarder

- Grafana : http://localhost:3000 (tableau « NovaShop - SLA »)
- SQL : `SELECT * FROM ops.v_sla;` (lisible par analyst)