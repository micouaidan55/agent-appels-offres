"""Index de recherche (BM25) sur les pages d'un dossier."""

from rank_bm25 import BM25Okapi

from agent_ao.dossier.lecture import Page
from agent_ao.texte import mots


class IndexDossier:
    def __init__(self, pages: list[Page]):
        self._pages = list(pages)
        self._mots = [mots(p.texte) for p in self._pages]
        self._bm25 = BM25Okapi(self._mots) if self._pages else None

    def chercher(self, texte: str, n: int = 8) -> list[tuple[Page, float]]:
        """Les n meilleures pages contenant au moins un mot de la requête, meilleures d'abord.

        On ne filtre jamais sur le signe du score : l'IDF de BM25 est nul (moitié des pages)
        ou négatif (un mot dans presque toutes les pages) alors que le mot est bien présent.
        Classement : score BM25, puis nombre d'occurrences des mots cherchés.
        """
        requete = mots(texte)
        if self._bm25 is None or not requete:
            return []
        voulus = set(requete)
        scores = self._bm25.get_scores(requete)
        trouves = []
        for page, ses_mots, score in zip(self._pages, self._mots, scores):
            touches = sum(1 for m in ses_mots if m in voulus)
            if touches:
                trouves.append((page, float(score), touches))
        trouves.sort(key=lambda t: (-t[1], -t[2]))
        return [(p, s) for p, s, _ in trouves[:n]]

    def page(self, piece: str, numero: int) -> Page | None:
        for p in self._pages:
            if p.piece == piece and p.numero == numero:
                return p
        return None

    def pieces(self) -> list[tuple[str, int]]:
        """Liste triée de (pièce, numéro de page)."""
        return sorted((p.piece, p.numero) for p in self._pages)
