"""Note d'une annonce par Haiku : un appel, sortie structurée par outil forcé."""

from datetime import date

from pydantic import ValidationError

from agent_ao.config import MAX_TOKENS_VEILLE, MODELE_VEILLE
from agent_ao.couts import cout_reponse
from agent_ao.modeles import Annonce, NoteAnnonce
from agent_ao.profil import Profil

OUTIL = "noter_annonce"
RAISON_IMPOSSIBLE = "note impossible"


def _schema() -> dict:
    schema = NoteAnnonce.model_json_schema()
    schema["properties"].pop("cout_usd")
    schema["required"] = [c for c in schema["required"] if c != "cout_usd"]
    schema.pop("title", None)
    # Sortie brève : au plus 3 raisons et 3 points d'attention
    for champ in ("raisons", "points_attention"):
        schema["properties"][champ]["maxItems"] = 3
    return schema


def _resume_profil(p: Profil) -> str:
    return (f"{p.nom} ({p.ville}), {p.effectif} personnes, chiffre d'affaires {p.chiffre_affaires:,.0f} €.\n"
            f"Métiers : {', '.join(p.metiers)}.\n"
            f"Zone : départements {', '.join(p.departements)}.\n"
            f"Qualifications : {', '.join(p.qualifications) or 'aucune'}.\n"
            f"Marchés visés : de {p.montant_min:,.0f} € à {p.montant_max:,.0f} €.")


def _consigne(a: Annonce, profil: Profil, date_reference: date) -> str:
    lots = "\n".join(f"- lot {lot.numero or f'? ({i}e de la liste)'} : {lot.intitule}"
                     + (f" ({lot.montant_estime:,.0f} €)" if lot.montant_estime else "")
                     for i, lot in enumerate(a.lots, 1)) or "- aucun lot"
    limite = (f"{a.date_limite:%d/%m/%Y} ({(a.date_limite.date() - date_reference).days} jours pour répondre)"
              if a.date_limite else "non précisée")
    return (
        f"Nous sommes le {date_reference.strftime('%d/%m/%Y')}. Tu aides une petite entreprise d'électricité "
        f"à choisir les appels d'offres à étudier.\n\nENTREPRISE\n{_resume_profil(profil)}\n\n"
        f"ANNONCE {a.idweb}\nObjet : {a.objet}\nAcheteur : {a.acheteur}\n"
        f"Départements cités : {', '.join(a.departements) or 'non précisés'}\n"
        f"Date limite : {limite}\nMontant estimé : {a.montant_estime or 'non précisé'}\n"
        f"Descripteurs : {', '.join(a.descripteurs) or 'aucun'}\nLots :\n{lots}\n\n"
        "Comment noter :\n"
        "- Une entreprise répond souvent à un seul lot. Un lot qui correspond aux métiers de l'entreprise, "
        "dans un marché en plusieurs lots, est une bonne cible : ne baisse pas la note parce que les autres "
        "lots sont hors métier.\n"
        "- Un marché qui regroupe plusieurs corps de métier sans lot séparé pour les métiers de l'entreprise "
        "demande une entreprise générale : note basse.\n"
        "- Des travaux ou des services qui relèvent d'un autre métier, même s'ils touchent à des "
        "installations électriques, et les achats sans pose ni travaux : note basse.\n"
        "- Les départements cités peuvent être ceux du siège de l'acheteur : si l'objet ou l'acheteur montre "
        "des travaux hors des départements de l'entreprise, note basse.\n"
        "- Un montant non précisé n'est pas une raison de baisser la note.\n\n"
        "Donne une note de 0 à 100 (100 : très bien adaptée à l'entreprise), le lot le plus adapté "
        "(son numéro tel qu'il est écrit dans la liste, ou sa place dans la liste s'il n'a pas de numéro ; "
        "null s'il n'y a qu'un lot), les raisons de la note et les points d'attention. "
        "Sois bref : au plus 3 raisons et 3 points d'attention, une phrase courte chacun. "
        "Réponds avec l'outil noter_annonce."
    )


def noter(a: Annonce, profil: Profil, date_reference: date, client) -> NoteAnnonce:
    """Note `a`. Sortie invalide : une seule nouvelle tentative, puis note 0 « note impossible »."""
    consigne = _consigne(a, profil, date_reference)
    outil = {"name": OUTIL, "description": "Enregistre la note de l'annonce.", "input_schema": _schema()}
    cout = 0.0
    for _ in range(2):
        r = client.messages.create(
            model=MODELE_VEILLE, max_tokens=MAX_TOKENS_VEILLE, tools=[outil],
            tool_choice={"type": "tool", "name": OUTIL},
            messages=[{"role": "user", "content": consigne}])
        cout += cout_reponse(r.usage, MODELE_VEILLE)
        if getattr(r, "stop_reason", None) == "max_tokens":  # appel d'outil tronqué : invalide
            continue
        bloc = next((b for b in r.content if getattr(b, "type", None) == "tool_use"), None)
        if bloc is None:
            continue
        try:
            return NoteAnnonce(**{**bloc.input, "idweb": a.idweb, "cout_usd": cout})
        except (ValidationError, TypeError):
            continue
    return NoteAnnonce(idweb=a.idweb, note=0, lot_vise=None, raisons=[RAISON_IMPOSSIBLE],
                       points_attention=[], cout_usd=cout)
