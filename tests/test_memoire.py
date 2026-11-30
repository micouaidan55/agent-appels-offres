from datetime import date

from docx import Document

from agent_ao.config import MODELE_MEMOIRE
from agent_ao.memoire import AVERTISSEMENT, SectionMemoire, controler_memoire, exporter_word, rediger_memoire
from agent_ao.modeles import Analyse, Exigence
from agent_ao.profil import charger_profil
from tests.faux_client import FauxClient

PROFIL = charger_profil()


def section(texte="Nous mobilisons une équipe dédiée.", refs=None, critere="Valeur technique"):
    return SectionMemoire(critere=critere, titre="Moyens humains", texte=texte,
                          references_citees=refs or [], a_completer=[])


def analyse(criteres):
    return Analyse(idweb="26-1", decision="go", decision_agent="go", raisons=[],
                   exigences=[Exigence(texte="Remettre un mémoire technique détaillé", type="technique",
                                       eliminatoire=False, piece="RC", page=3, citation="mémoire technique")],
                   dates=[], criteres=criteres, pieces_illisibles=[], partiel=False, alertes=["alerte de l'analyse"],
                   nb_etapes=3, cout_usd=0.1, duree_s=1.0, modele="m", date_reference=date(2026, 11, 29))


def reponse(sections):
    from types import SimpleNamespace
    bloc = SimpleNamespace(type="tool_use", name="rediger_sections", input={"sections": sections})
    return SimpleNamespace(content=[bloc], stop_reason="tool_use",
                           usage=SimpleNamespace(input_tokens=3000, output_tokens=1500))


def test_reference_inventee_signalee():
    alertes = controler_memoire([section(refs=["Rénovation du stade de Tombouctou"])], PROFIL)
    assert any("Tombouctou" in a for a in alertes)
    bonne = PROFIL.references[0]
    assert controler_memoire([section(refs=[bonne.objet])], PROFIL) == []
    assert controler_memoire([section(refs=[bonne.maitre_ouvrage])], PROFIL) == []


def test_montant_absent_du_profil_signale():
    alertes = controler_memoire([section("Nous avons réalisé un chantier de 777 000 € l'an dernier.")], PROFIL)
    assert any("777" in a for a in alertes)
    ok = f"Notre chiffre d'affaires est de 3 200 000 € et un projet de {PROFIL.references[0].montant:,.0f} €."
    assert controler_memoire([section(ok.replace(",", " "))], PROFIL) == []


def test_qualification_absente_du_profil_signalee():
    alertes = controler_memoire([section("Nous sommes certifiés ISO 9001 et Qualifelec E3.")], PROFIL)
    assert any("ISO 9001" in a for a in alertes) and any("E3" in a for a in alertes)
    assert controler_memoire([section("Nous détenons Qualifelec E2 et MASE.")], PROFIL) == []


def test_prix_signale():
    for texte in ("Le prix de la prestation est de 45 € HT.", "Notre tarif est de 60 € par heure.",
                  "Un coût de 1200 euros TTC."):
        alertes = controler_memoire([section(texte)], PROFIL)
        assert any("prix" in a.lower() for a in alertes), texte
    assert controler_memoire([section("Le critère prix est noté sur 40 points.")], PROFIL) == []


def test_criteres_generiques_signales():
    sections = [section(critere="Valeur technique : moyens humains")]
    alertes = controler_memoire(sections, PROFIL)
    assert any("générique" in a for a in alertes)


def test_word_contient_l_avertissement(tmp_path):
    s = SectionMemoire(critere="Valeur technique", titre="Méthodologie", texte="Texte.\n[À compléter : planning]",
                       references_citees=[], a_completer=["planning"])
    chemin = exporter_word([s], analyse(["Valeur technique"]), PROFIL, tmp_path / "memoire.docx")
    assert chemin.exists()
    doc = Document(str(chemin))
    assert doc.paragraphs[0].text == AVERTISSEMENT == "Brouillon à relire, ne pas déposer en l'état"
    texte = "\n".join(p.text for p in doc.paragraphs)
    assert "Méthodologie" in texte and "[À compléter : planning]" in texte and "alerte de l'analyse" in texte
    assert PROFIL.nom in texte


def test_une_section_par_critere():
    criteres = ["Valeur technique (60 %)", "Délais (20 %)"]
    sections_modele = [
        {"critere": criteres[0], "titre": "Méthodologie", "texte": "Nous avons rénové une école [R1].",
         "references_citees": [PROFIL.references[0].objet], "a_completer": []},
        {"critere": criteres[1], "titre": "Délais", "texte": "[À compléter : planning détaillé]",
         "references_citees": [], "a_completer": ["planning détaillé"]},
    ]
    client = FauxClient([reponse(sections_modele)])
    sections, cout = rediger_memoire(analyse(criteres), PROFIL, client)
    assert [s.critere for s in sections] == criteres and cout > 0
    assert sections[0].references_citees == [PROFIL.references[0].objet]
    assert "[R1]" in client.appels[0]["messages"][0]["content"] and "[R12]" in client.appels[0]["messages"][0]["content"]
    kw = client.appels[0]
    assert kw["model"] == MODELE_MEMOIRE and "tool_choice" not in kw
    prompt = kw["messages"][0]["content"]
    assert PROFIL.nom in prompt and PROFIL.references[0].objet in prompt and "mémoire technique détaillé" in prompt


def test_critere_oublie_par_le_modele_devient_a_completer():
    criteres = ["A", "B"]
    client = FauxClient([reponse([{"critere": "A", "titre": "t", "texte": "x", "references_citees": [],
                                   "a_completer": []}])])
    sections, _ = rediger_memoire(analyse(criteres), PROFIL, client)
    assert [s.critere for s in sections] == criteres and "[À compléter" in sections[1].texte


def test_sans_critere_sections_generiques():
    client = FauxClient([reponse([])])
    sections, _ = rediger_memoire(analyse([]), PROFIL, client)
    assert len(sections) == 5 and all("[À compléter" in s.texte for s in sections)
    assert any("générique" in a for a in controler_memoire(sections, PROFIL))


def test_sortie_invalide_deux_fois_tout_a_completer():
    from types import SimpleNamespace
    mauvaise = SimpleNamespace(content=[SimpleNamespace(type="tool_use", name="x", input={"sections": "non"})],
                               stop_reason="tool_use", usage=SimpleNamespace(input_tokens=10, output_tokens=10))
    client = FauxClient([mauvaise])
    sections, _ = rediger_memoire(analyse(["A"]), PROFIL, client)
    assert len(client.appels) == 2 and "[À compléter" in sections[0].texte


def test_qualifelec_suivi_d_un_mot_courant_n_alerte_pas():
    assert controler_memoire([section("Qualifelec est notre qualification, et nous détenons Qualifelec E2.")], PROFIL) == []


def test_realisation_sans_etiquette_signalee():
    a = controler_memoire([section("Nous avons rénové le stade de Tombouctou.")], PROFIL)
    assert any("sans étiquette" in x for x in a)
    a = controler_memoire([section("Nous avons rénové le stade de Tombouctou [R99].")], PROFIL)
    assert any("R99" in x for x in a)
    vraie = PROFIL.references[0]
    assert controler_memoire([section(f"Nous avons rénové {vraie.objet} [R1].")], PROFIL) == []


def test_qualification_mots_entiers_et_espaces():
    assert any("ISO9001" in a for a in controler_memoire([section("Certifiés ISO9001.")], PROFIL))
    assert controler_memoire([section("Notre prise en charge du chantier est complète.")], PROFIL) == []
    profil = PROFIL.model_copy(update={"qualifications": ["prise en charge"]})
    assert any("RGE" in a for a in controler_memoire([section("Nous sommes RGE.")], profil))
    for t in ("Nos équipes sont habilitées B2V et H0V.", "Entreprise agréée.", "Nous avons un label qualité."):
        assert controler_memoire([section(t)], PROFIL), t


def test_montant_colle_et_arrondi():
    assert any("€45" in a for a in controler_memoire([section("Pour €45 de plus.")], PROFIL))
    assert controler_memoire([section("Notre chiffre d'affaires est de 3,2 M€.")], PROFIL) == []


def test_chiffres_non_monetaires():
    assert any("40 salariés" in a for a in controler_memoire([section("Une équipe de 40 salariés.")], PROFIL))
    assert any("15 ans d'expérience" in a for a in controler_memoire([section("Fort de 15 ans d'expérience.")], PROFIL))
    assert controler_memoire([section(f"Une équipe de {PROFIL.effectif} salariés.")], PROFIL) == []


def test_reference_courte_ou_partielle_refusee():
    assert controler_memoire([section(refs=["Ville"])], PROFIL)
    assert controler_memoire([section(refs=["Ville de Vitry-sur-Seine"])], PROFIL) == []


def test_critere_normalise_et_section_ecartee():
    client = FauxClient([reponse([
        {"critere": "  valeur TECHNIQUE ", "titre": "t", "texte": "x", "references_citees": [], "a_completer": []},
        {"critere": "Inconnu", "titre": "z", "texte": "y", "references_citees": [], "a_completer": []}])])
    sections, _ = rediger_memoire(analyse(["Valeur technique"]), PROFIL, client)
    assert sections[0].texte == "x" and sections[0].critere == "Valeur technique"
    assert any("écartées" in a and "Inconnu" in a for a in controler_memoire(sections, PROFIL))


def test_sortie_invalide_puis_valide():
    from types import SimpleNamespace
    mauvaise = SimpleNamespace(content=[SimpleNamespace(type="tool_use", name="x", input={"sections": "non"})],
                               stop_reason="tool_use", usage=SimpleNamespace(input_tokens=10, output_tokens=10))
    bonne = reponse([{"critere": "A", "titre": "t", "texte": "ok", "references_citees": [], "a_completer": []}])
    client = FauxClient([mauvaise, bonne])
    sections, cout = rediger_memoire(analyse(["A"]), PROFIL, client)
    assert len(client.appels) == 2 and sections[0].texte == "ok" and cout > 0


def test_reponse_tronquee_max_tokens():
    r = reponse([{"critere": "A", "titre": "t", "texte": "ok", "references_citees": [], "a_completer": []}])
    r.stop_reason = "max_tokens"
    client = FauxClient([r])
    sections, _ = rediger_memoire(analyse(["A"]), PROFIL, client)
    assert len(client.appels) == 2 and "[À compléter" in sections[0].texte


def test_caracteres_de_controle_nettoyes_dans_word(tmp_path):
    s = SectionMemoire(critere="A", titre="T\x00itre", texte="Tex\x0bte\x00", references_citees=[], a_completer=[])
    chemin = exporter_word([s], analyse(["A"]), PROFIL, tmp_path / "m.docx")
    assert "Texte" in "\n".join(p.text for p in Document(str(chemin)).paragraphs)


def test_reponse_texte_sans_outil_invalide_puis_repli():
    from types import SimpleNamespace
    texte = SimpleNamespace(content=[SimpleNamespace(type="text", text="Voici le mémoire")], stop_reason="end_turn",
                            usage=SimpleNamespace(input_tokens=1000, output_tokens=100))
    client = FauxClient([texte])
    sections, cout = rediger_memoire(analyse(["A"]), PROFIL, client)
    assert len(client.appels) == 2 and "[À compléter" in sections[0].texte and cout > 0
    assert all("tool_choice" not in kw for kw in client.appels)


def test_critere_groupe_decoupe_par_le_modele():
    groupe = "Prix 40 %, valeur technique 50 %, délais 10 %"
    mk = lambda c: {"critere": c, "titre": c, "texte": "x", "references_citees": [], "a_completer": []}
    client = FauxClient([reponse([mk("Prix 40 %"), mk("valeur technique 50 %"), mk("délais 10 %")])])
    sections, _ = rediger_memoire(analyse([groupe]), PROFIL, client)
    assert [s.critere for s in sections] == ["Prix 40 %", "valeur technique 50 %", "délais 10 %"]
    assert controler_memoire(sections, PROFIL) == []


def test_chiffres_dans_a_completer_ignores():
    s = section("[À compléter : contenu de la section « Prix 40 % »]")
    assert controler_memoire([s], PROFIL) == []


def test_faux_positifs_du_premier_essai_reel():
    assert controler_memoire([section("Nos références\nPour ce marché, nous organiserons le chantier en phases, "
                                      "avec le maître d'ouvrage.")], PROFIL) == []
    assert controler_memoire([section("Notre référence à Lyon est excellente.")], PROFIL)


def test_texte_inacheve_signale():
    assert any("inachevé" in a for a in controler_memoire([section("À Vitry-le-… non : voir aussi.")], PROFIL))


def test_prompt_prix_et_texte_propre():
    client = FauxClient([reponse([])])
    rediger_memoire(analyse(["Prix 40 %"]), PROFIL, client)
    p = client.appels[0]["messages"][0]["content"]
    assert "Le prix ne se traite pas" in p and "points de suspension" in p


def test_client_nomme_sans_etiquette_signale():
    reel = PROFIL.references[0].maitre_ouvrage
    for t in ("Nos références incluent la Ville de Lyon, 2021.", "Référence : Ville de Lyon, 2021.",
              "Le maître d'ouvrage Ville de Lyon nous a confié ce travail.",
              "Ville de Lyon : éclairage de 3 écoles, 2021.",
              "Nous avons travaillé pour la Ville de Lyon.", "Nous sommes intervenus pour la Mairie de Lyon.",
              "Nous sommes intervenus pour le Lycée Victor Hugo.", "Références de la Commune de Rueil."):
        assert controler_memoire([section(t)], PROFIL), t
        assert controler_memoire([section(t[:-1] + " [R1].")], PROFIL) == [], t
    assert controler_memoire([section(f"Nous avons travaillé pour la {reel}.")], PROFIL) == []
    assert controler_memoire([section("Nos références")], PROFIL) == []


def test_critere_exact_prefere_a_l_adoption_par_sous_chaine():
    mk = lambda c, t: {"critere": c, "titre": c, "texte": t, "references_citees": [], "a_completer": []}
    client = FauxClient([reponse([mk("Délais", "d"), mk("Prix", "p")])])
    sections, _ = rediger_memoire(analyse(["Prix et délais", "Délais"]), PROFIL, client)
    assert [(s.critere, s.texte) for s in sections][1] == ("Délais", "d")


def test_references_recalculees_depuis_les_etiquettes_du_texte():
    from agent_ao.memoire import references_du_texte

    r1, r2 = PROFIL.references[0].objet, PROFIL.references[1].objet
    assert references_du_texte("Voir [R2], puis [R1] et encore [R2].", PROFIL) == [r2, r1]
    assert references_du_texte("Sans étiquette ; [R999] inconnue.", PROFIL) == []
