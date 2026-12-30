"""Fabrique le modèle de feuille de cours : google-sheets/feuille-de-cours.xlsx.

Une fois dans Google Drive et ouvert avec Google Sheets, les cours se remplissent
tout seuls (fonction GOOGLEFINANCE). La feuille ne contient que des codes publics :
ni quantité, ni prix d'achat.
"""

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER.parent))

from moteur.cours import INDICES  # noqa: E402
from moteur.importation import TITRES_DES_PRIX  # noqa: E402

LIGNES_LIBRES = 45
PREMIERE_LIGNE = 5
BLEU = "16284F"
GRIS = "5C6166"
A_REMPLIR = PatternFill("solid", fgColor="FFF6D6")
TRAIT = Border(bottom=Side(style="thin", color="D5D8DD"))


def mettre_titres(feuille, ligne, colonne, titres):
    """Écrit une ligne de titres en blanc sur bleu."""
    for decalage, titre in enumerate(titres):
        cellule = feuille.cell(row=ligne, column=colonne + decalage, value=titre)
        cellule.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cellule.fill = PatternFill("solid", fgColor=BLEU)
        cellule.alignment = Alignment(vertical="center")


def regler_largeurs(feuille, largeurs):
    """Fixe la largeur des colonnes."""
    for lettre, largeur in largeurs.items():
        feuille.column_dimensions[lettre].width = largeur


def onglet_cours(feuille):
    """Une ligne par valeur. On remplit le nom, le code et le groupe ; le reste se calcule."""
    feuille["A1"] = "Feuille de cours"
    feuille["A1"].font = Font(name="Arial", size=16, bold=True, color=BLEU)
    feuille["A2"] = (
        "Pour suivre une valeur, remplis les cases jaunes : nom, code (EPA:TTE pour TotalEnergies à Paris), "
        "groupe (portefeuille, suivi, comparaison ou change)."
    )
    feuille["A2"].font = Font(name="Arial", size=10, color=GRIS)
    mettre_titres(
        feuille, PREMIERE_LIGNE - 1, 1,
        ["Nom", "Code", "Groupe", "Cours", "Clôture veille", "Variation", "Heure du cours", "Devise"],
    )
    for numero in range(len(INDICES) + LIGNES_LIBRES):
        ligne = PREMIERE_LIGNE + numero
        if numero < len(INDICES):
            feuille.cell(row=ligne, column=1, value=INDICES[numero]["nom"])
            feuille.cell(row=ligne, column=2, value=INDICES[numero]["code"])
            feuille.cell(row=ligne, column=3, value="indice")
        code = f"$B{ligne}"
        # Un taux de change (CURRENCY:DKKEUR) se demande sans préciser « price », sinon Google répond par une erreur.
        cours = f'IF(LEFT({code},9)="CURRENCY:",GOOGLEFINANCE({code}),GOOGLEFINANCE({code},"price"))'
        feuille.cell(row=ligne, column=4, value=f'=IF({code}="","",IFERROR({cours},"n/d"))')
        for colonne, attribut in ((5, "closeyest"), (7, "tradetime"), (8, "currency")):
            formule = f'=IF({code}="","",IFERROR(GOOGLEFINANCE({code},"{attribut}"),"n/d"))'
            feuille.cell(row=ligne, column=colonne, value=formule)
        feuille.cell(
            row=ligne, column=6,
            value=f'=IF(AND(ISNUMBER(D{ligne}),ISNUMBER(E{ligne})),IF(E{ligne}=0,"",D{ligne}/E{ligne}-1),"")',
        )
        for colonne in range(1, 9):
            cellule = feuille.cell(row=ligne, column=colonne)
            cellule.font = Font(name="Arial", size=10)
            cellule.border = TRAIT
            if colonne <= 3 and numero >= len(INDICES):
                cellule.fill = A_REMPLIR
        # L'IA et le CSV lisent ce qui est affiché : un taux de 0,133785 arrondi à 0,13 fausserait tout de 3 %.
        feuille.cell(row=ligne, column=4).number_format = "[<1]0.000000;#,##0.00"
        feuille.cell(row=ligne, column=5).number_format = "#,##0.00"
        feuille.cell(row=ligne, column=6).number_format = "+0.00%;-0.00%;0.00%"
        feuille.cell(row=ligne, column=7).number_format = "dd/mm/yyyy hh:mm"
    regler_largeurs(feuille, {"A": 34, "B": 20, "C": 14, "D": 13, "E": 15, "F": 12, "G": 18, "H": 10})
    feuille.freeze_panes = f"A{PREMIERE_LIGNE}"


def onglet_alertes(feuille):
    """Les réglages lus par le script d'alerte, le journal des alertes parties, et les prix à surveiller."""
    feuille["A1"] = "Alertes en cours de séance"
    feuille["A1"].font = Font(name="Arial", size=16, bold=True, color=BLEU)
    feuille["A2"] = "Ton IA recopie ici tes réglages. Le script les relit à chaque passage."
    feuille["A2"].font = Font(name="Arial", size=10, color=GRIS)
    mettre_titres(feuille, 3, 1, ["Réglage", "Valeur"])
    reglages = [
        ("Alertes actives", "oui"),
        ("Seuil (%)", 5),
        ("Mouvements surveillés", "baisses"),
        ("Alerte sur les indices", "non"),
        ("Vérifications par séance", 3),
        ("En pause, reprise le", ""),
        ("Adresse mail", ""),
        ("Tableau de bord", ""),
        ("Couleur", "#16284F"),
        ("Ma règle", ""),
    ]
    for numero, (nom, valeur) in enumerate(reglages):
        ligne = 4 + numero
        feuille.cell(row=ligne, column=1, value=nom).font = Font(name="Arial", size=10)
        cellule = feuille.cell(row=ligne, column=2, value=valeur)
        cellule.font = Font(name="Arial", size=10)
        cellule.fill = A_REMPLIR
        cellule.alignment = Alignment(horizontal="left")
        if nom == "En pause, reprise le":
            cellule.number_format = "@"  # du texte, pour que la date ne soit pas réinterprétée
    for ligne, nom in ((15, "Script activé le"), (16, "Dernier passage du script")):  # le script les remplit lui-même
        feuille.cell(row=ligne, column=1, value=nom).font = Font(name="Arial", size=10, color=GRIS)
        cellule = feuille.cell(row=ligne, column=2, value="")
        cellule.font = Font(name="Arial", size=10, color=GRIS)
        cellule.number_format = "@"
    mettre_titres(feuille, 3, 4, ["Date", "Heure", "Nom", "Code", "Variation (%)", "Cours"])
    mettre_titres(feuille, 3, 11, TITRES_DES_PRIX)
    regler_largeurs(feuille, {
        "A": 28, "B": 36, "C": 4, "D": 13, "E": 10, "F": 34, "G": 16, "H": 14, "I": 12, "J": 4, "K": 18, "L": 14, "M": 14, "N": 40,
    })


def construire():
    """Fabrique le classeur."""
    classeur = Workbook()
    onglet_cours(classeur.active)
    classeur.active.title = "Cours"
    onglet_alertes(classeur.create_sheet("Alertes"))
    chemin = DOSSIER / "feuille-de-cours.xlsx"
    classeur.save(chemin)
    print(f"Modèle écrit : {chemin}")


if __name__ == "__main__":
    construire()
