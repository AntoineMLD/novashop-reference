-- =====================================================================
-- NovaShop - Indicateurs de service (§10)                         P3
-- SLI = mesure, SLO = cible interne, SLA = engagement (voir docs/sla.md)
-- Rejoué par ops/sla/publier.py à chaque fin de chaîne.
-- Source : ops.etl_log (copie de logs/etl_log.csv) + tables de l'OLAP.
-- =====================================================================
DROP VIEW IF EXISTS ops.v_sla;
DROP VIEW IF EXISTS ops.v_dernier_run;

-- Fenêtre du dernier run COMPLET de la chaîne : d'un charger_categories au suivant,
-- en ne gardant que les runs qui sont allés jusqu'à dbt_test
CREATE VIEW ops.v_dernier_run AS
WITH departs AS (
    SELECT heure_debut AS debut,
           coalesce(lead(heure_debut) OVER (ORDER BY heure_debut), 'infinity') AS suivant
    FROM ops.etl_log
    WHERE pipeline <> 'sauvegarde' AND etape = 'charger_categories'
),
runs AS (
    SELECT d.debut, d.suivant,
           (SELECT max(l.heure_fin) FROM ops.etl_log l
             WHERE l.pipeline <> 'sauvegarde' AND l.etape = 'dbt_test'
               AND l.heure_debut >= d.debut AND l.heure_debut < d.suivant) AS fin
    FROM departs d
)
SELECT debut, suivant, fin FROM runs WHERE fin IS NOT NULL ORDER BY debut DESC LIMIT 1;

CREATE VIEW ops.v_sla AS
WITH
fraicheur AS (
    SELECT extract(epoch FROM now() - max(heure_fin)) / 3600 AS v
    FROM ops.etl_log WHERE etape = 'dbt_run' AND statut = 'ok'
),
reussite AS (
    SELECT 100.0 * count(*) FILTER (WHERE statut <> 'error') / nullif(count(*), 0) AS v
    FROM ops.etl_log
    WHERE pipeline <> 'sauvegarde' AND heure_debut > now() - interval '7 days'
),
duree AS (
    SELECT extract(epoch FROM fin - debut) / 60 AS v FROM ops.v_dernier_run
),
qualite AS (
    SELECT 100.0 * sum(l.lignes_rejetees) / nullif(sum(l.lignes_traitees), 0) AS v
    FROM ops.etl_log l, ops.v_dernier_run r
    WHERE l.etape LIKE 'charger\_%' AND l.heure_debut >= r.debut AND l.heure_debut < r.suivant
),
tests AS (
    SELECT 100.0 * count(*) FILTER (WHERE l.statut = 'ok') / nullif(count(*), 0) AS v
    FROM ops.etl_log l, ops.v_dernier_run r
    WHERE l.etape = 'dbt_test' AND l.cible LIKE 'olap.tests.%' AND l.heure_debut >= r.debut AND l.heure_debut < r.suivant
),
sauvegarde_complete AS (
    SELECT extract(epoch FROM now() - max(heure_fin)) / 3600 AS v
    FROM ops.etl_log WHERE pipeline = 'sauvegarde' AND etape = 'complete' AND statut = 'ok'
),
sauvegarde_partielle AS (
    SELECT extract(epoch FROM now() - max(heure_fin)) / 3600 AS v
    FROM ops.etl_log WHERE pipeline = 'sauvegarde' AND etape = 'partielle' AND statut = 'ok'
),
retablissement AS (   -- délai entre une erreur et le succès suivant de la même étape (30 jours)
    SELECT coalesce(avg(extract(epoch FROM r.heure_fin - e.heure_debut) / 3600), 0) AS v
    FROM ops.etl_log e
    CROSS JOIN LATERAL (
        SELECT min(heure_fin) AS heure_fin FROM ops.etl_log o
        WHERE o.etape = e.etape AND o.statut = 'ok' AND o.heure_debut > e.heure_debut
    ) r
    WHERE e.statut = 'error' AND e.heure_debut > now() - interval '30 days' AND r.heure_fin IS NOT NULL
)
SELECT ordre, indicateur, round(valeur::numeric, 2) AS valeur, unite, cible_txt AS cible,
       coalesce(CASE WHEN sens = '<=' THEN valeur <= cible ELSE valeur >= cible END, false) AS respecte
FROM (VALUES
    (1, 'Fraîcheur des données (depuis le dernier dbt run réussi)', (SELECT v FROM fraicheur),            'h',   '<=', 26,  '≤ 26 h'),
    (2, 'Taux de réussite des étapes (7 jours)',                    (SELECT v FROM reussite),             '%',   '>=', 95,  '≥ 95 %'),
    (3, 'Durée du dernier run complet de la chaîne',                        (SELECT v FROM duree),                'min', '<=', 10,  '≤ 10 min'),
    (4, 'Taux de rejet du dernier run complet',                      (SELECT v FROM qualite),              '%',   '<=', 2,   '≤ 2 %'),
    (5, 'Tests dbt réussis (dernier run complet)',                          (SELECT v FROM tests),                '%',   '>=', 100, '= 100 %'),
    (6, 'Âge de la dernière sauvegarde complète',                   (SELECT v FROM sauvegarde_complete),  'h',   '<=', 26,  '≤ 26 h'),
    (7, 'Âge de la dernière sauvegarde partielle',                  (SELECT v FROM sauvegarde_partielle), 'h',   '<=', 2,   '≤ 2 h'),
    (8, 'Délai moyen de rétablissement après erreur (30 jours)',    (SELECT v FROM retablissement),       'h',   '<=', 24,  '≤ 24 h')
) AS t(ordre, indicateur, valeur, unite, sens, cible, cible_txt)
ORDER BY ordre;