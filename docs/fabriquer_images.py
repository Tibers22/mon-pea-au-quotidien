"""Fabrique les images du README avec le vrai moteur et des données inventées.

    pip install playwright pillow
    python docs/fabriquer_images.py
"""

import base64
import html
import importlib.util
import io
import json
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

DOSSIER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DOSSIER))

from moteur import PAGE_D_ESSAI, VERSION  # noqa: E402
from moteur.journal import journal_vide  # noqa: E402
from moteur.mise_en_page import composer_newsletter  # noqa: E402
from moteur.preparation import contenu_automatique  # noqa: E402
from moteur.reglages import completer, ecrire_valeur  # noqa: E402
from moteur.styles import creer_theme  # noqa: E402

IMAGES = DOSSIER / "docs" / "images"
STYLES = [
    ("lettre", "vert_sapin", "clair"), ("terminal", "petrole", "sombre"),
    ("quotidien", "bordeaux", "clair"), ("epure", "bleu_nuit", "clair"),
]
LARGEUR = 390
HAUTEUR = 960
MARGE = 40
LARGEUR_FINALE = 1600
LARGEUR_D_UNE_COLONNE = 600
PIED = 50  # un peu de blanc sous le dernier texte d'une carte
# Ce que Claude aurait lu sur deux captures d'un PEA inventé, sans la troisième.
LECTURE = {
    "origine": "captures", "date": "", "affiche": {"lignes": "4", "titres": "24 881,65"}, "illisible": [],
    "lignes": [
        {"nom": "Valmont Énergie", "code": "EPA:VALMT", "quantite": "103", "pru": "49,90", "cours": "58,10", "valeur": "5 984,30"},
        {"nom": "Banque Lémane", "code": "EPA:LEMAN", "quantite": "89", "pru": "43,00", "cours": "44,75", "valeur": "3 982,75"},
        {"nom": "Orphée Luxe", "code": "EPA:ORPHE", "quantite": "14", "pru": "229,20", "cours": "212,50", "valeur": "2 975,00"},
    ],
}

# Ce que Google Actualités pourrait répondre : des titres et des journaux inventés.
TITRES_INVENTES = [
    ("Les marchés", [("La Bourse de Paris avance, portée par l'énergie", "La Cote du soir"), ("Taux directeur inchangé : ce que la banque centrale attend de 2027", "Le Journal des taux")]),
    ("Valmont Énergie", [("Valmont Énergie relève sa prévision de bénéfice", "La Cote du soir")]),
    ("Orphée Luxe", [("Orphée Luxe : les ventes en Asie reculent pour le deuxième trimestre", "L'Écho des enseignes")]),
    ("Économie", [("L'inflation ralentit encore en zone euro", "Le Journal des taux")]),
]


def charger_constructeur():
    """Le script qui fabrique le tableau de bord : on lui emprunte ses données inventées."""
    chemin = DOSSIER / "tableau-de-bord" / "construire.py"
    description = importlib.util.spec_from_file_location("construire", chemin)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


def jour_ordinaire(donnees):
    """Retire de la newsletter inventée ce qui n'arrive que certains jours."""
    donnees.update({"a_noter": [], "regle": "", "point": None, "conseiller": None, "achat": None})


def newsletter(constructeur, style, couleur, fond):
    """Une newsletter complète dans le style demandé."""
    reglages = completer({"pea": {"a_un_pea": True}})
    ecrire_valeur(reglages, "apparence.style", style)
    ecrire_valeur(reglages, "apparence.couleur", couleur)
    ecrire_valeur(reglages, "apparence.fond", fond)
    ecrire_valeur(reglages, "lecture.prenom", "Camille")
    donnees = constructeur.donnees_inventees(True, "quotidienne", reglages)
    jour_ordinaire(donnees)
    contenu = constructeur.contenu_d_exemple(True, "quotidienne")
    return composer_newsletter(creer_theme(reglages), donnees, contenu)


def annoncer(chemin):
    """Affiche la taille d'une image terminée."""
    image = Image.open(chemin)
    print(f"{chemin.name} : {image.width} x {image.height}, {chemin.stat().st_size // 1024} Ko")


def fabriquer_styles(navigateur):
    """Les quatre styles côte à côte, comme sur un téléphone."""
    constructeur = charger_constructeur()
    page = navigateur.new_page(viewport={"width": LARGEUR, "height": HAUTEUR}, device_scale_factor=2)
    largeur = len(STYLES) * LARGEUR * 2 + (len(STYLES) + 1) * MARGE
    total = Image.new("RGB", (largeur, HAUTEUR * 2 + 2 * MARGE), "#E6E8EC")
    for numero, (style, couleur, fond) in enumerate(STYLES):
        page.set_content(newsletter(constructeur, style, couleur, fond))
        chemin = IMAGES / f"{style}.png"
        page.screenshot(path=str(chemin))
        total.paste(Image.open(chemin), (MARGE + numero * (LARGEUR * 2 + MARGE), MARGE))
        chemin.unlink()
    total = total.resize((LARGEUR_FINALE, round(LARGEUR_FINALE * total.height / total.width)), Image.Resampling.LANCZOS)
    total.save(IMAGES / "styles.png")
    annoncer(IMAGES / "styles.png")
    page.close()


def police(fichier):
    """Une police du tableau de bord, à mettre directement dans une page."""
    contenu = (DOSSIER / "tableau-de-bord" / "polices" / fichier).read_bytes()
    return "data:font/woff2;base64," + base64.b64encode(contenu).decode("ascii")


def servir_les_polices(route):
    """Les polices que la page demande à Google, prises dans le dépôt : les images sont les mêmes partout, même hors ligne."""
    if "googleapis" not in route.request.url:
        route.abort()
        return
    regles = ""
    for famille, graisse, fichier in (("Libre Franklin", "100 900", "libre-franklin.woff2"), ("Spectral", "600", "spectral-600.woff2"), ("Spectral", "700", "spectral-700.woff2")):
        regles += f'@font-face{{font-family:"{famille}";font-weight:{graisse};src:url({police(fichier)}) format("woff2")}}'
    route.fulfill(body=regles, content_type="text/css", headers={"Access-Control-Allow-Origin": "*"})


def ouvrir_le_tableau_de_bord(navigateur, base, hauteur, finesse, reponses=()):
    """La page telle qu'elle est chez Claude, avec ces documents dans sa base."""
    page = navigateur.new_page(viewport={"width": 1280, "height": hauteur}, device_scale_factor=finesse)
    page.route("https://fonts.g*/**", servir_les_polices)
    page.add_init_script(f"globalThis.CONTENU_INITIAL = {json.dumps(base)}; globalThis.REPONSES_DE_CLAUDE = {json.dumps(list(reponses))};")
    page.add_init_script((DOSSIER / "tests" / "fausse_base.js").read_text(encoding="utf-8"))
    page.goto((DOSSIER / "tableau-de-bord" / "index.html").as_uri())
    page.wait_for_timeout(600)
    return page


def fabriquer_tableau_de_bord(navigateur):
    """Le tableau de bord, réglé pour quelqu'un qui a un PEA."""
    base = {
        "reglages/actuels": {"pea": {"a_un_pea": True}, "envoi": {"adresse": "camille@example.com"}},
        "systeme/etat": {"newsletter_active": True, "tache": "tache", "cron": "57 6 * * 1-5", "version": f"v{VERSION}"},
    }
    page = ouvrir_le_tableau_de_bord(navigateur, base, 860, 1.5)
    page.screenshot(path=str(IMAGES / "tableau-de-bord.png"))
    annoncer(IMAGES / "tableau-de-bord.png")
    page.close()


def fabriquer_lecture(navigateur):
    """Le tableau de bord vient de lire des captures, et il en manque une."""
    page = ouvrir_le_tableau_de_bord(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}}, 1000, 2, [LECTURE, LECTURE])
    page.click("#onglet-portefeuille")
    page.locator("#facons >> text=Captures d'écran").click()
    page.set_input_files("#captures", str(IMAGES / "styles.png"))  # n'importe quelle image : la réponse est écrite plus haut
    page.wait_for_selector("#relecture .doute")
    page.add_style_tag(content="#barre{position:static}")
    page.locator("#relecture").screenshot(path=str(IMAGES / "lecture.png"))
    annoncer(IMAGES / "lecture.png")
    page.close()


def fabriquer_rappel(navigateur):
    """La fin d'une newsletter, le jour où elle demande si quelque chose a changé."""
    constructeur = charger_constructeur()
    reglages = completer({"pea": {"a_un_pea": True, "frequence_maj": "quinzaine"}})
    donnees = constructeur.donnees_inventees(True, "quotidienne", reglages)
    jour_ordinaire(donnees)
    donnees["rappel"] = {
        "genre": "mise_a_jour", "jour": "2026-12-09", "manque": [], "questions": [], "ancien": True,
        "liens": {"mode": "tableau", "rien": "https://example.com", "maj": "https://example.com"},
    }
    page = navigateur.new_page(viewport={"width": 640, "height": 900}, device_scale_factor=2)
    page.set_content(composer_newsletter(creer_theme(reglages), donnees, constructeur.contenu_d_exemple(True, "quotidienne")))
    haut = page.evaluate("() => [...document.querySelectorAll('td')].filter((c) => c.textContent.includes('Déjà dans les cours')).at(-1).getBoundingClientRect().top")
    total = page.evaluate("() => document.documentElement.scrollHeight")
    page.set_viewport_size({"width": 640, "height": total})
    page.screenshot(path=str(IMAGES / "rappel.png"), clip={"x": 0, "y": haut, "width": 640, "height": total - haut})
    annoncer(IMAGES / "rappel.png")
    page.close()


def decouper(page, debut, fin):
    """Photographie les rangées du mail, de celle qui commence par « debut » jusqu'à celle qui commence par « fin »."""
    hauts = page.evaluate("""([debut, fin]) => {
        const rangees = [...document.querySelectorAll("table table > tbody > tr")].filter((r) => !r.parentElement.closest("td td"));
        const haut = (texte) => rangees.find((r) => r.textContent.trim().startsWith(texte)).getBoundingClientRect().top;
        return [haut(debut), haut(fin)];
    }""", [debut, fin])
    haut = hauts[0] + 2  # sans le filet de la rubrique d'avant
    image = page.screenshot(clip={"x": 0, "y": haut, "width": LARGEUR_D_UNE_COLONNE, "height": hauts[1] - haut})
    return Image.open(io.BytesIO(image)).convert("RGB")


def fabriquer_certains_jours(navigateur):
    """Ce qui n'arrive que certains jours, réuni sur deux colonnes."""
    constructeur = charger_constructeur()
    reglages = completer({"pea": {"a_un_pea": True}})
    donnees = constructeur.donnees_inventees(True, "quotidienne", reglages)
    page = navigateur.new_page(viewport={"width": LARGEUR_D_UNE_COLONNE, "height": 900}, device_scale_factor=2)
    page.set_content(composer_newsletter(creer_theme(reglages), donnees, constructeur.contenu_d_exemple(True, "quotidienne")))
    page.set_viewport_size({"width": LARGEUR_D_UNE_COLONNE, "height": page.evaluate("() => document.documentElement.scrollHeight")})
    colonnes = [
        [decouper(page, "À noter", "Novembre"), decouper(page, "Novembre", "Ton PEA")],
        [decouper(page, "Pour ton appel", "L'actualité"), decouper(page, "Ton achat régulier", "Astuce")],
    ]
    page.close()
    hauteurs = []
    for morceaux in colonnes:
        hauteur = MARGE
        for morceau in morceaux:
            hauteur += morceau.height + PIED + MARGE
        hauteurs.append(hauteur)
    largeur = LARGEUR_D_UNE_COLONNE * 2
    total = Image.new("RGB", (2 * largeur + 3 * MARGE, max(hauteurs)), "#E6E8EC")
    for numero, morceaux in enumerate(colonnes):
        gauche = MARGE + numero * (largeur + MARGE)
        haut = MARGE
        for morceau in morceaux:
            total.paste("#FFFFFF", (gauche, haut, gauche + largeur, haut + morceau.height + PIED))
            total.paste(morceau, (gauche, haut))
            haut += morceau.height + PIED + MARGE
    total = total.resize((LARGEUR_FINALE, round(LARGEUR_FINALE * total.height / total.width)), Image.Resampling.LANCZOS)
    total.save(IMAGES / "certains-jours.png")
    annoncer(IMAGES / "certains-jours.png")


def newsletter_sans_ia(constructeur):
    """Celle que GitHub envoie : les mêmes chiffres, des titres de presse à la place des explications."""
    reglages = completer({"pea": {"a_un_pea": True}})
    donnees = constructeur.donnees_inventees(True, "quotidienne", reglages)
    jour_ordinaire(donnees)
    donnees.update({"sans_ia": True, "astuce": None, "lien_ecouter": "", "echeances": [], "boite_relue": False, "source_des_cours": "Yahoo Finance"})
    donnees["lien_tableau_de_bord"] = PAGE_D_ESSAI
    titres = []
    for sujet, articles in TITRES_INVENTES:
        groupe = []
        for titre, source in articles:
            groupe.append({"titre": titre, "url": "https://example.com", "source": source, "date": "2026-12-22"})
        titres.append({"sujet": sujet, "titres": groupe})
    return composer_newsletter(creer_theme(reglages), donnees, contenu_automatique(donnees, titres, journal_vide()))


def fabriquer_sans_ia(navigateur):
    """La newsletter sans IA, en entier."""
    page = navigateur.new_page(viewport={"width": LARGEUR_D_UNE_COLONNE, "height": 900}, device_scale_factor=2)
    page.set_content(newsletter_sans_ia(charger_constructeur()))
    page.screenshot(path=str(IMAGES / "sans-ia.png"), full_page=True)
    annoncer(IMAGES / "sans-ia.png")
    page.close()


def fabriquer_partage(navigateur):
    """L'image que montrent les réseaux sociaux quand quelqu'un partage la page d'essai."""
    mail = html.escape(newsletter(charger_constructeur(), "lettre", "bleu_nuit", "clair"), quote=True)
    page = navigateur.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
    page.set_content(f"""<style>
        @font-face{{font-family:Titres;src:url({police("spectral-700.woff2")})}}
        @font-face{{font-family:Texte;src:url({police("libre-franklin.woff2")});font-weight:100 900}}
        body{{margin:0;width:1200px;height:630px;overflow:hidden;background:#16284F;color:#fff;font-family:Texte}}
        div{{position:absolute;left:72px;top:0;bottom:0;width:520px;display:flex;flex-direction:column;justify-content:center;gap:26px}}
        h1{{margin:0;font:700 76px/1.02 Titres;letter-spacing:-.015em}}
        p{{margin:0;font-size:29px;line-height:1.36;color:#ffffffe0}}
        p+p{{font-size:23px;color:#ffffffb8}}
        iframe{{position:absolute;left:668px;top:56px;width:640px;height:900px;border:0;background:#fff;border-radius:6px 0 0 0}}
        </style><div><h1>Mon PEA au quotidien</h1><p>Une newsletter de Bourse écrite chaque matin à partir de ton PEA.</p><p>Gratuite, avec Claude, avec ChatGPT ou sans IA.</p></div>
        <iframe srcdoc="{mail}"></iframe>""")
    page.wait_for_timeout(500)
    page.screenshot(path=str(IMAGES / "partage.png"))
    annoncer(IMAGES / "partage.png")
    page.close()


if __name__ == "__main__":
    IMAGES.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as outils:
        chrome = outils.chromium.launch()
        fabriquer_styles(chrome)
        fabriquer_tableau_de_bord(chrome)
        fabriquer_lecture(chrome)
        fabriquer_rappel(chrome)
        fabriquer_certains_jours(chrome)
        fabriquer_sans_ia(chrome)
        fabriquer_partage(chrome)
        chrome.close()
