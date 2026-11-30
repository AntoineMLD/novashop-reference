"""Tests des règles de nettoyage (§4). Les données fournies ne déclenchent presque
aucune règle : ces fichiers contiennent une ligne fautive par motif de rejet.

    docker compose exec airflow pytest -q tests
"""
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from etl.nettoyage import (lire_csv, valider_categories, valider_clients, valider_produits,
                           valider_ventes)

FIXTURES = Path(__file__).parent / "fixtures"


def motifs(rejets):
    """{numéro de ligne: motif}"""
    return dict(zip(rejets["ligne"], rejets["motif"]))


def test_clients_nettoyage_et_rejets():
    valides, rejets = valider_clients(lire_csv(FIXTURES / "clients_ko.csv", "clients"))
    assert motifs(rejets) == {
        4: "doublon",                         # doublon exact du client 2
        5: "doublon",                         # client 3 : on garde la ligne au updated_at le plus récent
        7: "valeur_manquante:nom",
        8: "email_invalide",
        9: "code_postal_invalide",            # 6000 : le 0 a été perdu -> rejet
        10: "date_invalide",
        11: "format_invalide:client_id",
    }
    par_id = {v["client_id"]: v for v in valides}
    assert sorted(par_id) == [1, 2, 3]
    c1 = par_id[1]
    assert c1["nom"] == "DUPONT"                       # espaces retirés + majuscules
    assert c1["prenom"] == "Jean-Pierre"               # initiale majuscule, y compris après le tiret
    assert c1["email"] == "jp.dupont@example.com"      # minuscules AVANT validation -> accepté
    assert c1["telephone"] is None                     # vide -> NULL, ligne conservée
    assert c1["code_postal"] == "06000"                # le 0 initial est conservé
    assert c1["date_naissance"] == date(1980, 1, 1)
    assert par_id[3]["adresse"] == "4 rue D"           # version la plus récente


def test_categories():
    valides, rejets = valider_categories(lire_csv(FIXTURES / "categories_ko.csv", "categories"))
    assert motifs(rejets) == {3: "libelle_vide", 4: "date_invalide"}
    assert valides[0]["libelle"] == "Vêtements femme"


def test_produits():
    valides, rejets = valider_produits(lire_csv(FIXTURES / "produits_ko.csv", "produits"), {1})
    assert motifs(rejets) == {3: "prix_invalide", 4: "prix_invalide",
                              5: "categorie_inconnue", 6: "prix_invalide"}
    assert valides[0]["prix"] == Decimal("38.35")      # décimal à 2 chiffres


def test_ventes():
    valides, rejets = valider_ventes(lire_csv(FIXTURES / "ventes_ko.csv", "ventes"),
                                     clients_existants={1}, prix_produits={1: Decimal("10.00")},
                                     aujourd_hui=date(2026, 11, 30))
    assert motifs(rejets) == {
        3: "doublon", 4: "date_future", 5: "date_invalide", 6: "client_inconnu",
        7: "produit_inconnu", 8: "quantite_invalide", 9: "quantite_invalide",
        10: "montant_incoherent",
    }
    assert [v["vente_id"] for v in valides] == [1, 10]  # 30.005 pour 3 x 10 : dans la tolérance de 0,01


def test_en_tete_casse_leve_une_erreur():
    with pytest.raises(ValueError, match="En-tête inattendu"):
        lire_csv(FIXTURES / "categories_en_tete_casse.csv", "categories")