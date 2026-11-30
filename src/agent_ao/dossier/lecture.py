"""Lecture des pièces d'un DCE : PDF, DOCX et ZIP, page par page.

`Page` est défini ici (propre au dossier, pas partagé avec la veille).
Un DOCX n'a pas de pages fixes : on le découpe en « pages » de 3 000 caractères
au plus, coupées en fin de paragraphe (ce ne sont donc pas les pages de Word).
"""

import logging
import tempfile
import zipfile
from pathlib import Path

import docx
import pymupdf
from pydantic import BaseModel

logger = logging.getLogger(__name__)

TAILLE_PAGE_DOCX = 3000
SEUIL_LISIBLE = 30
PROFONDEUR_ZIP_MAX = 3
ZIP_ENTREES_MAX = 2000
ZIP_TAILLE_MAX = 600 * 1024 * 1024  # octets décompressés, tous fichiers du ZIP


class Page(BaseModel):
    piece: str  # nom du fichier sans extension (avec l'extension, puis le chemin, si deux fichiers ont ce nom)
    numero: int  # à partir de 1
    texte: str
    lisible: bool  # faux si le texte fait moins de 30 caractères (page image, scan)
    vide: bool = False  # page réellement blanche : ni texte, ni image, ni dessin (jamais une alerte)


def _page(piece: str, numero: int, texte: str) -> Page:
    return Page(piece=piece, numero=numero, texte=texte, lisible=len(texte.strip()) >= SEUIL_LISIBLE)


def _page_pdf(piece: str, numero: int, page: "pymupdf.Page") -> Page:
    texte = page.get_text().strip()
    p = _page(piece, numero, texte)
    if (not p.lisible and not texte and not page.get_image_info() and not page.get_images()
            and page.first_annot is None and not page.get_drawings()):
        p.vide = True
    return p


def _illisible(piece: str, raison: str = "") -> list[Page]:
    """Une page vide, non lisible ; la raison (courte) est gardée dans le texte."""
    texte = f"[illisible : {raison}]" if raison else ""
    return [Page(piece=piece, numero=1, texte=texte, lisible=False)]


def _lire_pdf(chemin: Path) -> list[Page]:
    with pymupdf.open(chemin) as doc:
        if doc.needs_pass:
            return _illisible(chemin.stem, "PDF protégé par mot de passe")
        pages = [_page_pdf(chemin.stem, i, p) for i, p in enumerate(doc, 1)]
    return pages or _illisible(chemin.stem)


def _decouper(paragraphes: list[str]) -> list[str]:
    blocs: list[str] = []
    courant = ""
    for para in paragraphes:
        while len(para) > TAILLE_PAGE_DOCX:  # paragraphe géant : coupé net
            if courant:
                blocs.append(courant)
                courant = ""
            blocs.append(para[:TAILLE_PAGE_DOCX])
            para = para[TAILLE_PAGE_DOCX:]
        if courant and len(courant) + 1 + len(para) > TAILLE_PAGE_DOCX:
            blocs.append(courant)
            courant = ""
        courant = f"{courant}\n{para}" if courant else para
    if courant:
        blocs.append(courant)
    return blocs


def _lire_docx(chemin: Path) -> list[Page]:
    document = docx.Document(str(chemin))
    paragraphes = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for ligne in table.rows:
            cellules = [c.text.strip() for c in ligne.cells if c.text.strip()]
            if cellules:
                paragraphes.append(" | ".join(cellules))
    blocs = _decouper(paragraphes)
    return [_page(chemin.stem, i, b) for i, b in enumerate(blocs, 1)] or _illisible(chemin.stem)


def _lire_zip(chemin: Path, profondeur: int) -> list[Page]:
    with tempfile.TemporaryDirectory() as tmp:
        racine = Path(tmp).resolve()
        with zipfile.ZipFile(chemin) as z:
            infos = z.infolist()
            if len(infos) > ZIP_ENTREES_MAX:
                return _illisible(chemin.stem, f"ZIP de plus de {ZIP_ENTREES_MAX} fichiers")
            if sum(i.file_size for i in infos) > ZIP_TAILLE_MAX:
                return _illisible(chemin.stem, "ZIP trop volumineux une fois décompressé")
            for info in infos:
                cible = (racine / info.filename).resolve()
                if racine not in cible.parents:  # chemin piégé (../) : ignoré
                    continue
                z.extract(info, racine)
        return _lire_chemin(racine, profondeur + 1)


def _lire_fichier(chemin: Path, profondeur: int) -> list[Page]:
    suffixe = chemin.suffix.lower()
    try:
        if suffixe == ".pdf":
            return _lire_pdf(chemin)
        if suffixe == ".docx":
            return _lire_docx(chemin)
        if suffixe == ".zip" and profondeur < PROFONDEUR_ZIP_MAX:
            pages = _lire_zip(chemin, profondeur)
            return pages or _illisible(chemin.stem)
    except Exception as e:  # fichier corrompu : jamais d'exception, une page illisible
        logger.warning("Lecture impossible de %s : %s", chemin.name, e)
        return _illisible(chemin.stem, f"fichier corrompu ({type(e).__name__})")
    return _illisible(chemin.stem, f"type de fichier non géré ({suffixe or 'sans extension'})")


FICHIERS_PARASITES = {"thumbs.db", "desktop.ini"}


def _lire_chemin(dossier: Path, profondeur: int) -> list[Page]:
    lus: list[tuple[Path, list[Page]]] = []
    for chemin in sorted(dossier.rglob("*")):
        if (not chemin.is_file() or chemin.name.startswith((".", "~$")) or "__MACOSX" in chemin.parts
                or chemin.name.lower() in FICHIERS_PARASITES):
            continue
        lus.append((chemin, _lire_fichier(chemin, profondeur)))  # les « Print » sans texte : alerte dans le décideur
    return [p for _, pages in _noms_uniques(lus, dossier) for p in pages]


def _noms_uniques(lus: list[tuple[Path, list[Page]]], dossier: Path) -> list[tuple[Path, list[Page]]]:
    """Deux fichiers au même nom (« RC.pdf » et « RC.docx », « lot1/CCTP.pdf » et « lot2/CCTP.pdf ») donneraient
    la même pièce, et leurs pages se mêleraient : leur nom de pièce prend l'extension (« RC.pdf »), puis, si cela
    ne suffit pas, le chemin dans le dossier (« lot1/CCTP.pdf »). Les pièces d'un ZIP gardent leur nom tant qu'il
    est seul, sinon elles sont préfixées du chemin du ZIP (« lot2/pieces.zip/CCTP »)."""
    def sources(par_fichier: list[tuple[Path, str, str]]) -> dict[str, set[tuple[Path, str]]]:
        res: dict[str, set[tuple[Path, str]]] = {}
        for chemin, ancien, nom in par_fichier:
            res.setdefault(nom, set()).add((chemin, ancien))
        return res

    noms = [(chemin, piece, piece) for chemin, pages in lus for piece in dict.fromkeys(p.piece for p in pages)]
    for niveau in (1, 2):
        doublons = {n for n, s in sources(noms).items() if len(s) > 1}
        if not doublons:
            break
        suivants = []
        for chemin, ancien, nom in noms:
            if nom in doublons:
                relatif = chemin.relative_to(dossier).as_posix()
                if chemin.suffix.lower() == ".zip":
                    nom = f"{relatif}/{ancien}"
                else:
                    nom = f"{chemin.stem}{chemin.suffix}" if niveau == 1 else relatif
            suivants.append((chemin, ancien, nom))
        noms = suivants
    renommer = {(chemin, ancien): nom for chemin, ancien, nom in noms if nom != ancien}
    if not renommer:
        return lus
    return [(chemin, [p.model_copy(update={"piece": renommer.get((chemin, p.piece), p.piece)}) for p in pages])
            for chemin, pages in lus]


def lire_dossier(dossier: Path) -> list[Page]:
    """Lit toutes les pièces du dossier (sous-dossiers et ZIP compris)."""
    return _lire_chemin(Path(dossier), 0)
