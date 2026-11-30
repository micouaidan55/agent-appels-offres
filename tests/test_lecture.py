import zipfile
from pathlib import Path

import docx

from agent_ao.dossier.lecture import lire_dossier

DCE = Path(__file__).parent / "fixtures" / "dce_invente"


def test_pages_numerotees_par_piece():
    pages = lire_dossier(DCE)
    assert {p.piece for p in pages} == {"RC", "CCAP", "CCTP", "DPGF"}
    for piece in ("RC", "CCAP", "CCTP", "DPGF"):
        numeros = [p.numero for p in pages if p.piece == piece]
        assert numeros == list(range(1, len(numeros) + 1))
    rc2 = next(p for p in pages if p.piece == "RC" and p.numero == 2)
    assert "15/01/2027" in rc2.texte and rc2.lisible
    rc3 = next(p for p in pages if p.piece == "RC" and p.numero == 3)
    assert "2 M€" in rc3.texte and "article 4.2 du CCAP" in rc3.texte


def test_page_image_marquee_illisible():
    pages = lire_dossier(DCE)
    illisibles = [p for p in pages if not p.lisible]
    assert [(p.piece, p.numero) for p in illisibles] == [("CCTP", 4)]
    assert illisibles[0].texte == ""  # image sans texte : pas une erreur


def test_docx_decoupe(tmp_path):
    d = docx.Document()
    for i in range(60):
        d.add_paragraph(f"Paragraphe numéro {i} " + "x" * 100)
    d.save(tmp_path / "memoire.docx")
    pages = lire_dossier(tmp_path)
    assert len(pages) >= 2
    assert [p.numero for p in pages] == list(range(1, len(pages) + 1))
    assert all(p.piece == "memoire" and len(p.texte) <= 3000 for p in pages)
    assert "Paragraphe numéro 0" in pages[0].texte
    assert "Paragraphe numéro 59" in pages[-1].texte


def test_zip_lu(tmp_path):
    with zipfile.ZipFile(tmp_path / "dce.zip", "w") as z:
        for nom in ("RC", "CCAP"):
            z.write(DCE / f"{nom}.pdf", f"sous_dossier/{nom}.pdf")
    pages = lire_dossier(tmp_path)
    assert {p.piece for p in pages} == {"RC", "CCAP"}
    assert any("Qualifelec" in p.texte for p in pages)


def test_fichier_corrompu_ne_plante_pas(tmp_path):
    (tmp_path / "casse.pdf").write_bytes(b"ceci n'est pas un pdf")
    (tmp_path / "casse2.docx").write_bytes(b"pas un docx")
    (tmp_path / "casse3.zip").write_bytes(b"pas un zip")
    pages = lire_dossier(tmp_path)
    assert {p.piece for p in pages} == {"casse", "casse2", "casse3"}
    assert all(not p.lisible and p.texte.startswith("[illisible") and p.numero == 1 for p in pages)


def test_pdf_protege_par_mot_de_passe(tmp_path):
    import pymupdf

    doc = pymupdf.open()
    doc.new_page().insert_text((50, 50), "contenu secret de plus de trente caracteres")
    doc.save(tmp_path / "secret.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    pages = lire_dossier(tmp_path)
    assert len(pages) == 1 and not pages[0].lisible
    assert "mot de passe" in pages[0].texte


def test_zip_trop_gros_ou_trop_d_entrees(tmp_path, monkeypatch):
    from agent_ao.dossier import lecture

    with zipfile.ZipFile(tmp_path / "a.zip", "w") as z:
        for i in range(5):
            z.writestr(f"f{i}.txt", "x")
    monkeypatch.setattr(lecture, "ZIP_ENTREES_MAX", 3)
    pages = lire_dossier(tmp_path)
    assert len(pages) == 1 and not pages[0].lisible and "plus de 3" in pages[0].texte
    monkeypatch.setattr(lecture, "ZIP_ENTREES_MAX", 2000)
    assert lecture.ZIP_TAILLE_MAX == 600 * 1024 * 1024  # un vrai DCE fait 215 Mo décompressés
    monkeypatch.setattr(lecture, "ZIP_TAILLE_MAX", 3)
    pages = lire_dossier(tmp_path)
    assert "volumineux" in pages[0].texte


def _pdf(chemin, types):
    """types : liste de « texte », « image » ou « blanc » (un type par page)."""
    import pymupdf
    doc = pymupdf.open()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), False)
    pix.set_rect(pix.irect, (200, 10, 10))
    for t in types:
        page = doc.new_page()
        if t == "texte":
            page.insert_text((72, 72), "Un texte assez long pour être lisible par le lecteur.")
        elif t == "image":
            page.insert_image(pymupdf.Rect(50, 50, 200, 200), pixmap=pix)
    doc.save(chemin)


def test_page_blanche_distinguee_de_la_page_image(tmp_path):
    _pdf(tmp_path / "a.pdf", ["texte", "image", "blanc"])
    p = lire_dossier(tmp_path)
    assert [(x.lisible, x.vide) for x in p] == [(True, False), (False, False), (False, True)]


def test_fichiers_parasites_ignores(tmp_path):
    _pdf(tmp_path / "CCTP.pdf", ["texte"])
    (tmp_path / "Thumbs.db").write_bytes(b"x")
    (tmp_path / "desktop.ini").write_text("x")
    (tmp_path / "~$note.docx").write_bytes(b"x")
    (tmp_path / "__MACOSX").mkdir()
    (tmp_path / "__MACOSX" / "a.pdf").write_bytes(b"x")
    assert {p.piece for p in lire_dossier(tmp_path)} == {"CCTP"}


def test_page_avec_annotation_ou_image_n_est_pas_blanche(tmp_path):
    import pymupdf
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 20, 20), False)
    pix.set_rect(pix.irect, (10, 10, 200))
    doc = pymupdf.open()
    doc.new_page().add_stamp_annot(pymupdf.Rect(50, 50, 150, 100), stamp=0)
    doc.new_page().insert_image(pymupdf.Rect(50, 50, 100, 100), pixmap=pix)
    doc.new_page()
    doc.save(tmp_path / "a.pdf")
    assert [p.vide for p in lire_dossier(tmp_path)] == [False, False, True]


def test_print_lisible_est_garde(tmp_path):
    _pdf(tmp_path / "Print.pdf", ["texte"])
    assert [p.piece for p in lire_dossier(tmp_path)] == ["Print"]


def _docx(chemin, texte):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    d = docx.Document()
    d.add_paragraph(texte)
    d.save(chemin)


def test_noms_de_pieces_en_collision_distingues(tmp_path):
    _docx(tmp_path / "RC.docx", "Règlement de consultation, version Word, assez long pour être lisible.")
    (tmp_path / "RC.txt").write_text("brouillon")
    _docx(tmp_path / "lot1" / "CCTP.docx", "CCTP du lot 1 électricité, texte assez long pour être lisible.")
    _docx(tmp_path / "lot2" / "CCTP.docx", "CCTP du lot 2 plomberie, texte assez long pour être lisible.")
    _docx(tmp_path / "CCAP.docx", "CCAP seul, texte assez long pour être lisible ici.")
    pages = lire_dossier(tmp_path)
    assert {p.piece for p in pages} == {"RC.docx", "RC.txt", "lot1/CCTP.docx", "lot2/CCTP.docx", "CCAP"}
    assert "lot 1" in next(p for p in pages if p.piece == "lot1/CCTP.docx").texte


def test_piece_d_un_zip_en_collision_prefixee_du_zip(tmp_path):
    _docx(tmp_path / "src" / "CCTP.docx", "CCTP dans le ZIP, texte assez long pour être lisible.")
    with zipfile.ZipFile(tmp_path / "pieces.zip", "w") as z:
        z.write(tmp_path / "src" / "CCTP.docx", "CCTP.docx")
    (tmp_path / "src" / "CCTP.docx").rename(tmp_path / "CCTP.docx")
    (tmp_path / "src").rmdir()
    pages = lire_dossier(tmp_path)
    assert {p.piece for p in pages} == {"CCTP.docx", "pieces.zip/CCTP"}
