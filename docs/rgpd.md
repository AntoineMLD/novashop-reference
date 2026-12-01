# RGPD

## Données personnelles traitées

| Donnée | Où | Finalité | Qui y accède |
|--------|----|----------|--------------|
| nom, prénom, adresse, ville, code postal | OLTP, raw, snapshots, dim_client | gestion client, analyses géographiques | engineer ; analyst via dim_client |
| e-mail, téléphone, date de naissance | OLTP, raw, snapshots | contact client | **engineer uniquement** |
| tranche d'âge | dim_client | analyses | analyst |

## Mesures

1. **Minimisation** : `marts` (seul schéma lisible par analyst) ne contient ni e-mail, ni
   téléphone, ni date de naissance ; l'âge est remplacé par une tranche.
2. **Contrôle d'accès** : rôle `analyst` en lecture seule sur `marts` et `ops` ; aucun accès
   à `raw`, `snapshots` ni à la base OLTP (`ops/acces/verifier_droits.sh` le prouve).
3. **Comptes nominatifs** : chaque personne a son utilisateur ; aucun mot de passe dans le
   code (fichier `.env` et `.pgpass` hors Git).
4. **Rejets** : les fichiers `rejets/` contiennent des données personnelles ; ils sont hors
   Git et purgés après 30 jours (DAG `novashop_maintenance`).
5. **Sauvegardes** : conservées 14 jours (complètes) et 3 jours (partielles), puis supprimées.

## Droit à l'effacement (article 17)

```bash
docker compose exec airflow python -m ops.rgpd.effacer_client <client_id>
```

- anonymise le client dans l'OLTP, dans `raw.clients` et dans **toutes les versions** du
  snapshot (l'historique ne doit pas garder l'ancienne adresse) ;
- l'inscrit dans `rgpd_effacements` : l'ETL ignore ensuite ce client, un lot suivant ne peut
  pas le réimporter (et il n'est pas écrit dans les rejets) ;
- reconstruit `dim_client` ; les ventes sont conservées (obligation comptable) mais rattachées
  à un client anonyme ;
- trace l'opération dans le journal (pipeline `rgpd`) ;
- les sauvegardes antérieures disparaissent avec la rotation (14 jours au plus).

## Durées de conservation

| Donnée | Durée |
|--------|-------|
| Clients actifs | durée de la relation commerciale + 3 ans |
| Ventes | 10 ans (obligation comptable), client anonymisé si effacement |
| Fichiers de rejets | 30 jours |
| Sauvegardes | 14 jours (complètes), 3 jours (partielles) |
| Journal etl_log | ne contient pas de données personnelles |