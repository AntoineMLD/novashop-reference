#!/bin/bash
# Vérifie les droits du §8. À lancer depuis la racine du dépôt :
#   docker compose exec -T olap bash /novashop/ops/acces/verifier_droits.sh
# Les mots de passe viennent de l'environnement du conteneur (.env), jamais écrits ici.
OK=0; KO=0
verifier() {   # verifier "<description>" <attendu: reussit|echoue> <utilisateur> <mot_de_passe> <hôte> <base> "<sql>"
    local desc=$1 attendu=$2 user=$3 mdp=$4 hote=$5 base=$6 sql=$7
    local sortie
    sortie=$(PGPASSWORD="$mdp" psql -h "$hote" -U "$user" -d "$base" -v ON_ERROR_STOP=1 -Atc "$sql" 2>&1)
    local code=$?
    if { [ "$attendu" = reussit ] && [ $code -eq 0 ]; } || { [ "$attendu" = echoue ] && [ $code -ne 0 ]; }; then
        echo "  OK  $desc"; OK=$((OK+1))
    else
        echo "  KO  $desc -> $sortie"; KO=$((KO+1))
    fi
    [ $code -ne 0 ] && echo "        ($(echo "$sortie" | head -n 1))"
}

echo "== analyst (analyst_demo) =="
verifier "lit l'OLAP (marts.fct_ventes)"            reussit analyst_demo "$ANALYST_PASSWORD" novashop-olap olap "SELECT count(*) FROM marts.fct_ventes"
verifier "lit le tableau SLA (ops.v_sla)"            reussit analyst_demo "$ANALYST_PASSWORD" novashop-olap olap "SELECT count(*) FROM ops.v_sla"
verifier "ne peut PAS écrire dans l'OLAP"            echoue  analyst_demo "$ANALYST_PASSWORD" novashop-olap olap "DELETE FROM marts.dim_categorie"
verifier "ne peut PAS créer de table"                echoue  analyst_demo "$ANALYST_PASSWORD" novashop-olap olap "CREATE TABLE marts.pirate (id int)"
verifier "ne lit PAS les snapshots (données perso)"  echoue  analyst_demo "$ANALYST_PASSWORD" novashop-olap olap "SELECT email FROM snapshots.snap_clients LIMIT 1"
verifier "ne peut PAS se connecter à l'OLTP"         echoue  analyst_demo "$ANALYST_PASSWORD" novashop-oltp oltp "SELECT 1"

echo "== engineer (melody, antoine, elie, etl_runner) =="
verifier "melody lit et écrit dans l'OLTP"           reussit melody  "$MELODY_PASSWORD"  novashop-oltp oltp "BEGIN; UPDATE categories SET libelle = libelle; ROLLBACK;"
verifier "antoine crée puis supprime une table OLAP" reussit antoine "$ANTOINE_PASSWORD" novashop-olap olap "CREATE TABLE marts.essai_droits (id int); DROP TABLE marts.essai_droits;"
verifier "antoine crée une table dans ops"           reussit antoine "$ANTOINE_PASSWORD" novashop-olap olap "CREATE TABLE ops.essai_proprio (id int)"
verifier "elie supprime la table d'antoine (propriétaire = engineer)" reussit elie "$ELIE_PASSWORD" novashop-olap olap "DROP TABLE ops.essai_proprio"
verifier "engineer n'est PAS superutilisateur"       echoue  elie    "$ELIE_PASSWORD"    novashop-olap olap "ALTER SYSTEM SET work_mem = '8MB'"

echo "Résultat : $OK OK, $KO KO"
[ $KO -eq 0 ]