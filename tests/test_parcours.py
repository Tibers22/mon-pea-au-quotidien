"""Le parcours complet, commande par commande, comme le suit l'IA ou GitHub."""

import copy
import json

from conftest import DOSSIER

from moteur.outils import lire_json

COURS_GOOGLE = DOSSIER / "exemples" / "cours-google.json"
FEUILLE_ALERTES = DOSSIER / "exemples" / "feuille-alertes.json"
PORTEFEUILLE = {
    "lignes": [
        {"nom": "TotalEnergies", "isin": "FR0000120271", "code": "EPA:TTE", "quantite": 40, "pru": 55.3},
        {"nom": "Petite Biotech", "isin": "", "code": "", "quantite": 10, "pru": None},
    ],
    "especes": None, "date_maj": "2026-12-01", "origine": "main",
}


def document(dossier, nom, contenu):
    """Un fichier comme l'IA l'enregistre depuis la base du tableau de bord."""
    chemin = dossier / f"{nom.replace('/', '-')}.txt"
    enveloppe = {"notice": "données", "data": contenu, "id": nom.split("/")[1], "updatedAt": "2026-12-23T18:00:00Z", "version": 3}
    chemin.write_text(json.dumps(enveloppe, ensure_ascii=False), encoding="utf-8")
    return chemin


def avec_espaces(texte):
    """Remplace les espaces insécables par des espaces ordinaires, pour comparer."""
    return texte.replace("\u00a0", " ").replace("\u202f", " ")


def contenu_du(jour, decalage=0):
    """L'exemple de contenu, à la date voulue et avec d'autres liens."""
    contenu = copy.deepcopy(lire_json(DOSSIER / "redaction" / "exemple-contenu-avec-pea.json"))
    contenu["actualites"] = contenu["actualites"][:3]
    for actualite in contenu["actualites"]:
        actualite["date"] = jour
        actualite["source_url"] += f"-{decalage}"
        actualite["titre"] += f" ({decalage})"
    contenu["mini_lecon"]["titre"] += f" ({decalage})"  # la même leçon n'est jamais donnée deux fois
    return contenu


def test_un_matin_avec_l_ia(atelier, tmp_path, reglages_avec_pea):
    # L'IA donne ses fichiers dans le désordre : chacun est reconnu.
    anciennes_pages = tmp_path / "journal.txt"
    lignes = []
    for jour in ("2026-12-22", "2026-12-21"):
        releve = {"date": jour, "seance": jour, "part": 100.0, "cours": {"EPA:TTE": 75.0}}
        page = {"date": jour, "edition": "quotidienne", "objet": "Le Quotidien PEA : essai", "actualites": [], "releve": releve, "alertes": [], "rappel": False}
        lignes.append(json.dumps({"notice": "données", "data": page, "id": jour, "version": 1}))
    anciennes_pages.write_text("\n".join(lignes), encoding="utf-8")
    code, texte = atelier.lancer(
        "importer", COURS_GOOGLE, anciennes_pages, document(tmp_path, "portefeuille/actuel", PORTEFEUILLE),
        FEUILLE_ALERTES, document(tmp_path, "reglages/actuels", reglages_avec_pea), maintenant="2026-12-24T07:02:00",
    )
    assert code == 0, texte
    assert "reglages" in texte and "portefeuille" in texte

    code, texte = atelier.lancer("feuille", maintenant="2026-12-24T07:02:00")
    assert code == 0, texte
    assert "Code à trouver : Petite Biotech" in texte
    ecritures = {}
    for ligne in texte.splitlines():
        if ligne.startswith("{"):
            ecriture = json.loads(ligne)
            ecritures[ecriture["plage"].split(":")[0]] = ecriture
    assert ecritures["Cours!A5"]["valeurs"][5] == ["TotalEnergies", "EPA:TTE", "portefeuille"]
    assert ecritures["Cours!A5"]["valeurs"][6] == ["Airbus", "EPA:AIR", "suivi"]
    assert ecritures["Alertes!B4"]["valeurs"][6] == ["camille@example.com"]
    assert ecritures["Alertes!K3"]["valeurs"][1] == ["EPA:TTE", 45, "", "le dividende"]

    code, texte = atelier.lancer("preparer", maintenant="2026-12-24T07:02:00")
    assert code == 0, texte
    brief = atelier.lire("brief.json")
    assert avec_espaces(brief["alertes_recentes"][0]) == "2026-12-23 14:10 : TotalEnergies −7,3 %"  # vue par le script Google
    assert avec_espaces(brief["lignes_du_pea"][0]) == "TotalEnergies, 100 % du PEA, +0,25 % ; sa raison de l'avoir : « le dividende »"
    assert "camille@example.com" not in json.dumps(brief)  # l'adresse n'est pas utile pour écrire

    (atelier.sortie / "contenu.json").write_text(json.dumps(contenu_du("2026-12-23")), encoding="utf-8")
    code, texte = atelier.lancer("composer", maintenant="2026-12-24T07:02:00")
    assert code == 0, texte
    fiche = atelier.lire("newsletter.json")
    assert fiche["destinataire"] == "camille@example.com"
    assert fiche["objet"].startswith("Le Quotidien PEA : ")
    assert fiche["reference_de_la_page"].startswith("sha256:")
    assert "Petite Biotech" in atelier.lire("newsletter.html")

    code, texte = atelier.lancer("noter", "newsletter", maintenant="2026-12-24T07:02:00")
    assert code == 0, texte
    page = atelier.lire("journal-du-jour.json")
    assert page["date"] == "2026-12-24"
    assert page["objet"] == fiche["objet"]
    assert len(page["actualites"]) == 3
    assert page["edition"] == "quotidienne"
    assert sorted(page["releve"]) == ["annee", "cours", "date", "part", "seance"]  # des cours publics, aucun montant
    assert page["releve"]["part"] > 100  # TotalEnergies vaut plus que 75 €
    edition = atelier.lire("edition-du-jour.json")
    assert edition["objet"] == fiche["objet"] and "TotalEnergies" in edition["texte"]


def test_le_lendemain_rien_n_est_repete(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    for jour, moment, decalage in (("2026-12-22", "2026-12-22T07:02:00", 0), ("2026-12-23", "2026-12-23T07:02:00", 1)):
        atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant=moment)
        (atelier.sortie / "contenu.json").write_text(json.dumps(contenu_du(jour, decalage)), encoding="utf-8")
        assert atelier.lancer("composer", maintenant=moment)[0] == 0
        assert atelier.lancer("noter", "newsletter", maintenant=moment)[0] == 0

    moment = "2026-12-24T07:02:00"
    atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant=moment)
    brief = atelier.lire("brief.json")
    assert len(brief["deja_donne"]) == 6
    assert len(brief["lecons_deja_donnees"]) == 2
    (atelier.sortie / "contenu.json").write_text(json.dumps(contenu_du("2026-12-23", 1)), encoding="utf-8")
    code, texte = atelier.lancer("composer", maintenant=moment)
    assert code == 1
    assert "actualité 1 : déjà donnée" in texte
    assert "mini-leçon" in texte


def test_rappel_mensuel_une_fois_par_semaine(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    attendu = {"2026-12-30": False, "2026-12-31": True, "2027-01-04": False, "2027-01-07": True}
    for jour, rappel in attendu.items():
        moment = f"{jour}T07:02:00"
        atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant=moment)
        assert bool(atelier.lire("donnees.json")["rappel"]) == rappel, jour
        (atelier.sortie / "contenu.json").write_text(json.dumps(contenu_du(jour, int(jour[-2:]))), encoding="utf-8")
        code, texte = atelier.lancer("composer", maintenant=moment)
        assert code == 0, texte
        atelier.lancer("noter", "newsletter", maintenant=moment)


def feuille_en_baisse(dossier, heure):
    """La vraie feuille de cours, avec une chute de TotalEnergies à l'heure dite."""
    feuille = json.loads(COURS_GOOGLE.read_text(encoding="utf-8"))
    for ligne in feuille["values"]:
        if len(ligne) > 6 and ligne[1] == "EPA:TTE":
            ligne[3] = "73,10"
            ligne[6] = f"23/12/2026 {heure}"
    chemin = dossier / "cours-en-baisse.json"
    chemin.write_text(json.dumps(feuille), encoding="utf-8")
    return chemin


def test_alerte_en_seance(atelier, tmp_path, reglages_avec_pea):
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    cours = feuille_en_baisse(tmp_path, "13:55")
    atelier.ecrire("reglages.json", reglages_avec_pea)
    code, texte = atelier.lancer("alertes", "--cours", cours, "--horaire", "7 14 * * 1-5", maintenant="2026-12-23T14:07:00")
    assert "pas confiées à GitHub" in texte  # elles le sont au script Google

    reglages_avec_pea["alertes"]["moteur"] = "github"
    atelier.ecrire("reglages.json", reglages_avec_pea)

    code, texte = atelier.lancer("alertes", "--cours", cours, "--horaire", "7 16 * * 1-5", maintenant="2026-12-23T14:07:00")
    assert "Pas de vérification prévue" in texte

    code, texte = atelier.lancer("alertes", "--cours", cours, "--horaire", "7 14 * * 1-5", maintenant="2026-12-23T14:07:00")
    assert code == 0, texte
    assert avec_espaces(atelier.lire("alerte.json")["objet"]) == "Alerte : TotalEnergies perd 7,3 % (13 h 55)"
    atelier.lancer("noter", "alerte", maintenant="2026-12-23T14:07:00")

    code, texte = atelier.lancer("alertes", "--cours", cours, maintenant="2026-12-23T15:07:00")
    assert "Aucun mouvement" in texte  # une seule alerte par jour

    code, texte = atelier.lancer("alertes", "--cours", cours, maintenant="2026-12-25T14:07:00")
    assert "Bourse fermée" in texte


def test_alertes_coupees(atelier, reglages_avec_pea, reglages_sans_pea):
    reglages_avec_pea["alertes"]["actives"] = False
    atelier.ecrire("reglages.json", reglages_avec_pea)
    assert "Alertes désactivées" in atelier.lancer("alertes")[1]
    atelier.ecrire("reglages.json", reglages_sans_pea)
    assert "Alertes désactivées" in atelier.lancer("alertes")[1]


def test_sans_pea_rien_ne_parle_de_portefeuille(atelier, reglages_sans_pea):
    atelier.ecrire("reglages.json", reglages_sans_pea)
    code, texte = atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant="2026-12-23T07:02:00")
    assert code == 0, texte
    brief = atelier.lire("brief.json")
    for champ in ("lignes_du_pea", "valeurs_prioritaires", "horizon", "alertes_recentes"):
        assert champ not in brief
    contenu = lire_json(DOSSIER / "redaction" / "exemple-contenu-sans-pea.json")
    contenu["actualites"] = contenu["actualites"][:4]
    (atelier.sortie / "contenu.json").write_text(json.dumps(contenu), encoding="utf-8")
    code, texte = atelier.lancer("composer", maintenant="2026-12-23T07:02:00")
    assert code == 0, texte
    page = atelier.lire("newsletter.html")
    assert "Ton PEA" not in page
    assert "Le Quotidien Éco" in page


def test_mail_de_test(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    code, texte = atelier.lancer("test")
    assert code == 0, texte
    page = atelier.lire("test.html")
    assert "Ma messagerie" not in page  # avec une IA, il n'y a que Gmail
    for version in (page, atelier.sortie.joinpath("test.txt").read_text(encoding="utf-8")):
        assert "jamais les identifiants de ta banque" in version
    assert "TotalEnergies, Airbus" in page


def test_une_erreur_de_reglage_est_expliquee(atelier, reglages_avec_pea):
    reglages_avec_pea["apparence"]["style"] = "fluo"
    atelier.ecrire("reglages.json", reglages_avec_pea)
    code, texte = atelier.lancer("verifier")
    assert code == 1
    assert "apparence.style : « fluo »" in texte
    assert "Traceback" not in texte


def test_reglages_effaces_la_tache_s_arrete(atelier, tmp_path):
    code, texte = atelier.lancer("importer", COURS_GOOGLE)
    assert "pas de réglages" in texte
    code, texte = atelier.lancer("preparer")
    assert code == 1
    assert "Je ne trouve pas le fichier de réglages" in texte


def test_fichier_inconnu_refuse(atelier, tmp_path):
    inconnu = tmp_path / "x.json"
    inconnu.write_text('{"bonjour": 1}', encoding="utf-8")
    code, texte = atelier.lancer("importer", inconnu)
    assert code == 1
    assert "Je ne reconnais pas" in texte


def test_mode_github_avec_un_fichier_de_courtier(atelier, reglages_avec_pea):
    """Le fichier est relu chaque jour, mais sa date de mise à jour reste celle du dépôt."""
    atelier.ecrire("reglages.json", reglages_avec_pea)
    fichier = atelier.donnees / "portefeuille.csv"
    fichier.write_text("Nom;ISIN;Quantité;PRU\nTotalEnergies;FR0000120271;40;55,30\n", encoding="utf-8")
    jours = {"2026-12-01": ("2026-12-01", False), "2026-12-15": ("2026-12-01", False), "2026-12-31": ("2026-12-01", True)}
    for jour, (date_attendue, rappel) in jours.items():
        moment = f"{jour}T07:12:00"
        atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant=moment)
        donnees = atelier.lire("donnees.json")
        assert donnees["pea"]["date_maj"] == date_attendue
        assert bool(donnees["rappel"]) == rappel
        (atelier.sortie / "contenu.json").write_text(json.dumps(contenu_du(jour, int(jour[-2:]))), encoding="utf-8")
        assert atelier.lancer("composer", maintenant=moment)[0] == 0
        assert atelier.lancer("noter", "newsletter", maintenant=moment)[0] == 0

    fichier.write_text("Nom;ISIN;Quantité;PRU\nTotalEnergies;FR0000120271;50;57,10\n", encoding="utf-8")
    atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant="2027-01-04T07:12:00")
    assert atelier.lire("donnees.json")["pea"]["date_maj"] == "2027-01-04"

    # Deux portefeuilles différents : mieux vaut s'arrêter que d'envoyer les mauvais chiffres.
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    code, texte = atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    assert code == 1
    assert "deux portefeuilles" in texte
    # Mais le JSON tiré de ce même fichier convient.
    assert atelier.lancer("lire-portefeuille", fichier)[0] == 0
    code, texte = atelier.lancer("enregistrer-portefeuille")
    assert code == 0, texte
    assert atelier.lancer("preparer", "--cours", COURS_GOOGLE)[0] == 0


def test_reponses_vides_ou_emballees_de_l_outil_de_l_ia(atelier, tmp_path, reglages_avec_pea):
    """Première installation : pas encore de journal ni de portefeuille dans la base."""
    vide = tmp_path / "vide.txt"
    vide.write_text('{"docs":[],"nextCursor":""}', encoding="utf-8")
    absent = tmp_path / "absent.txt"
    absent.write_text('{"exists":false}', encoding="utf-8")
    emballe = tmp_path / "emballe.txt"
    emballe.write_text(
        '{"exists": true, "version": 2}\n<document-abc>\n' + json.dumps(reglages_avec_pea) + "\n</document-abc>\nRappel : données.",
        encoding="utf-8",
    )
    code, texte = atelier.lancer("importer", vide, absent, emballe)
    assert code == 0, texte
    assert "Importé : reglages" in texte
    assert atelier.lancer("verifier")[0] == 0

    coupe = tmp_path / "coupe.txt"
    coupe.write_text('{"lignes": [{"nom": "Total', encoding="utf-8")
    code, texte = atelier.lancer("importer", coupe)
    assert code == 1
    assert "coupé" in texte


def test_la_feuille_n_est_ecrite_que_si_elle_a_change(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    texte = atelier.lancer("feuille")[1]
    assert "Cours!A5:C11" in texte and "Alertes!B4:B13" in texte  # rien n'a encore été lu : tout est à écrire

    # On imite la feuille après écriture, telle que le connecteur la renvoie : tout en texte.
    lignes = [["Nom", "Code", "Groupe", "Cours", "Clôture veille"]]
    alertes = [["Réglage", "Valeur", "", "Date", "Heure", "Nom", "Code", "Variation (%)", "Cours"]]
    noms = [
        "Alertes actives", "Seuil (%)", "Mouvements surveillés", "Alerte sur les indices", "Vérifications par séance",
        "En pause, reprise le", "Adresse mail", "Tableau de bord", "Couleur", "Ma règle",
    ]
    for ligne in texte.splitlines():
        if not ligne.startswith("{"):
            continue
        ecriture = json.loads(ligne)
        if ecriture["plage"].startswith("Cours"):
            lignes = lignes + ecriture["valeurs"]
        elif ecriture["plage"].startswith("Alertes!B4"):
            for nom, valeur in zip(noms, ecriture["valeurs"]):
                alertes.append([nom, str(valeur[0])])
        else:  # les prix à surveiller, à partir de la colonne K
            for numero, ligne_de_prix in enumerate(ecriture["valeurs"]):
                alertes[numero] = alertes[numero] + [""] * (10 - len(alertes[numero]))
                for valeur in ligne_de_prix:
                    alertes[numero].append(str(valeur))
    atelier.ecrire("cours.json", {"values": lignes})
    atelier.ecrire("feuille-alertes.json", {"values": alertes})
    assert "La feuille de cours est à jour" in atelier.lancer("feuille")[1]

    reglages_avec_pea["alertes"]["seuil"] = 7.5
    atelier.ecrire("reglages.json", reglages_avec_pea)
    texte = atelier.lancer("feuille")[1]
    assert "7.5" in texte and "Cours!" not in texte and "K3" not in texte


def test_les_prix_surveilles_vont_dans_la_feuille(atelier, reglages_avec_pea):
    reglages_avec_pea["pea"]["reperes"] = [
        {"nom": "TotalEnergies", "code": "EPA:TTE", "sous": 48.5, "pourquoi": "le dividende"},
        {"nom": "Novo Nordisk", "code": "CPH:NOVO-B", "au_dessus": 70},
        {"nom": "Fonds sans code", "pourquoi": "conseil de la banque"},
    ]
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    ecritures = []
    for ligne in atelier.lancer("feuille")[1].splitlines():
        if ligne.startswith("{"):
            ecritures.append(json.loads(ligne))
    prix = ecritures[-1]
    assert prix["plage"] == "Alertes!K3:N5"
    assert prix["valeurs"][1:] == [["EPA:TTE", 48.5, "", "le dividende"], ["CPH:NOVO-B", "", 70, ""]]
    # Une valeur cotée en couronnes a besoin du taux de change, et d'un cours même si elle n'est pas dans le PEA.
    assert ["Novo Nordisk", "CPH:NOVO-B", "suivi"] in ecritures[0]["valeurs"]
    assert ["1 DKK en euros", "CURRENCY:DKKEUR", "change"] in ecritures[0]["valeurs"]

    # La feuille relue telle quelle ne demande plus rien. Un repère retiré efface sa ligne.
    lue = [["Réglage", "Valeur", "", "Date", "Heure", "Nom", "Code", "Variation (%)", "Cours", ""] + prix["valeurs"][0]]
    lue.append(["Alertes actives", "oui", "", "", "", "", "", "", "", "", "EPA:TTE", "48,5", "", "le dividende"])
    lue.append(["Seuil (%)", "5", "", "", "", "", "", "", "", "", "CPH:NOVO-B", "", "70"])
    atelier.ecrire("feuille-alertes.json", {"values": lue})
    assert "K3" not in atelier.lancer("feuille")[1]
    reglages_avec_pea["pea"]["reperes"].pop(1)
    atelier.ecrire("reglages.json", reglages_avec_pea)
    texte = atelier.lancer("feuille")[1]
    assert '"Alertes!K3:N5"' in texte and '["", "", "", ""]' in texte


# ------------------------------------------------- achats, ventes, prix d'un fonds

def test_un_achat_raconte_en_une_phrase(atelier, reglages_avec_pea):
    reglages_avec_pea["pea"]["versements"] = 12000
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    atelier.ecrire("cours.json", lire_json(COURS_GOOGLE))
    atelier.ecrire("journal.json", {"envois": [{"date": "2026-12-23", "edition": "quotidienne", "objet": "Essai"}]})
    code, texte = atelier.lancer("operation", "achat", "total", "--quantite", 5, "--prix", 790, maintenant="2026-12-23T12:00:00")
    assert code == 0 and "À confirmer" in texte and "Rien n'est enregistré" in texte  # 790 € au lieu de 79
    assert lire_json(atelier.donnees / "portefeuille.json") == PORTEFEUILLE
    code, texte = atelier.lancer("operation", "achat", "total", "--quantite", 5, "--prix", "79,2", maintenant="2026-12-23T12:00:00")
    assert code == 0 and "soit 45 titres en tout au prix moyen de 57,96" in avec_espaces(texte)
    assert "portefeuille/actuel" in texte and "portefeuille/versions" in texte and "reglages/actuels" not in texte

    # Le lendemain, la newsletter dit ce qui a été noté. « revenir » annule l'achat.
    atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant="2026-12-24T07:02:00")
    assert avec_espaces(atelier.lire("donnees.json")["note"]["changements"][0]).startswith("achat de 5 titres TotalEnergies à 79,20 €")
    assert "Version remise" in atelier.lancer("revenir")[1]
    assert lire_json(atelier.donnees / "portefeuille.json")["lignes"][0]["quantite"] == 40


def test_un_versement_compte_dans_le_plafond(atelier, reglages_avec_pea):
    reglages_avec_pea["pea"].update({"versements": 149500, "plafond": "classique"})
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", {**PORTEFEUILLE, "especes": 100})
    code, texte = atelier.lancer("operation", "versement", "--montant", 1000)
    assert "À confirmer" in texte and "au-dessus du plafond de 150 000 €" in avec_espaces(texte)
    assert lire_json(atelier.donnees / "portefeuille.json")["especes"] == 100  # rien n'est enregistré
    code, texte = atelier.lancer("operation", "versement", "--montant", 1000, "--confirme")
    assert code == 0 and "150 500 € sur 150 000 €" in avec_espaces(texte) and "plus que le plafond" in texte
    assert "reglages/actuels" in texte
    assert lire_json(atelier.donnees / "reglages.json")["pea"]["versements"] == 150500
    assert lire_json(atelier.donnees / "portefeuille.json")["especes"] == 1100
    texte = atelier.lancer("revenir")[1]
    assert "sont revenus comme avant" in texte and "reglages/actuels" in texte
    assert lire_json(atelier.donnees / "reglages.json")["pea"]["versements"] == 149500


def test_un_versement_confirme_laisse_des_reglages_valables(atelier, reglages_avec_pea):
    """Le total noté s'arrête au plafond le plus haut : au-delà, la newsletter du lendemain ne partirait plus."""
    reglages_avec_pea["pea"].update({"versements": 225000, "plafond": "avec_pme"})
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    assert "À confirmer" in atelier.lancer("operation", "versement", "--montant", 41)[1]
    atelier.lancer("operation", "versement", "--montant", 41, "--confirme")
    assert lire_json(atelier.donnees / "reglages.json")["pea"]["versements"] == 225000
    assert atelier.lancer("verifier")[0] == 0


def test_le_versement_qui_ouvre_le_plan(atelier, reglages_avec_pea):
    reglages_avec_pea["pea"].pop("versements", None)
    atelier.ecrire("reglages.json", reglages_avec_pea)
    texte = atelier.lancer("operation", "versement", "--montant", 5000, "--premier")[1]
    assert "Premier versement" in texte and "reglages/actuels" in texte
    pea = lire_json(atelier.donnees / "reglages.json")["pea"]
    assert pea["versements"] == 5000 and pea["ouverture"] == lire_json(atelier.donnees / "portefeuille.json")["operations"][0]["date"]
    assert atelier.lancer("verifier")[0] == 0


def test_la_premiere_operation_peut_etre_annulee(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.lancer("operation", "versement", "--montant", 500)
    atelier.lancer("operation", "achat", "Air Liquide", "--quantite", 2, "--prix", 172, "--confirme")
    texte = atelier.lancer("versions")[1]
    assert "1 : PEA vide, dernière opération : versement du " in texte and "2 : PEA vide (version remplacée" in texte
    atelier.lancer("revenir")  # l'achat est annulé, pas le versement
    portefeuille = lire_json(atelier.donnees / "portefeuille.json")
    assert portefeuille["lignes"] == [] and len(portefeuille["operations"]) == 1
    atelier.lancer("revenir", 2)
    assert not lire_json(atelier.donnees / "portefeuille.json").get("operations")
    assert "PEA vide" in atelier.lancer("versions")[1]


def test_une_division_ajuste_les_prix_surveilles(atelier, reglages_avec_pea):
    reglages_avec_pea["pea"]["reperes"] = [{"nom": "TotalEnergies", "code": "EPA:TTE", "sous": 60}]
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    assert atelier.lancer("operation", "division", "total", "--facteur", 2)[0] == 0
    assert lire_json(atelier.donnees / "reglages.json")["pea"]["reperes"][0]["sous"] == 30
    assert lire_json(atelier.donnees / "portefeuille.json")["lignes"][0]["quantite"] == 80
    atelier.lancer("revenir")
    assert lire_json(atelier.donnees / "reglages.json")["pea"]["reperes"][0]["sous"] == 60


def test_une_lecture_en_attente_passe_avant(atelier, reglages_avec_pea):
    """Sinon l'achat serait effacé quand la lecture remplacera le portefeuille."""
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    atelier.ecrire("portefeuille-en-attente.json", {"le": "2026-12-22", "lecture": {"lignes": []}, "questions": [{"id": "x", "constat": "y"}]})
    code, texte = atelier.lancer("operation", "achat", "total", "--quantite", 5, "--prix", 79)
    assert code == 1 and "attend encore des réponses" in texte


def test_le_prix_d_un_fonds_trouve_par_l_ia(atelier, reglages_avec_pea):
    lignes = copy.deepcopy(PORTEFEUILLE)
    lignes["lignes"][1].update({"pru": 20, "cours_fichier": 21})
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", lignes)
    atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant="2026-12-24T07:02:00")
    assert atelier.lire("brief.json")["prix_a_chercher"][0]["nom"] == "Petite Biotech"
    code, texte = atelier.lancer("prix", "Petite Biotech", "21,8", "--date", "2026-12-22", "--source", "https://example.com/vl")
    assert code == 0 and "portefeuille/actuel" in texte
    atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant="2026-12-24T07:02:00")
    assert "prix_a_chercher" not in atelier.lire("brief.json")
    assert atelier.lire("donnees.json")["pea"]["au_dernier_prix"] == [{"nom": "Petite Biotech", "jour": "2026-12-22"}]
    assert "À confirmer" in atelier.lancer("prix", "Petite Biotech", 218)[1]
    # Une nouvelle lecture du PEA garde l'historique des opérations.
    assert atelier.lancer("operation", "dividende", "Petite Biotech", "--montant", 3)[0] == 0
    assert lire_json(atelier.donnees / "portefeuille.json")["operations"][0]["montant"] == 3
