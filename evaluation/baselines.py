"""Deux assistants de référence, pour mesurer ce qu'apporte le harness.

- PromptSeul : le même modèle, avec un simple prompt système, sans outils ni contrôles.
- PipelineFige : toujours la même chaîne (recherche documentaire -> rédaction), sans routage,
  sans clarification, sans garde-fous ni approbation.
"""
from orientation.knowledge.catalogue import rechercher_passages
from orientation.llm import client


class PromptSeul:
    nom = "prompt_seul"
    SYSTEME = ("Tu es un conseiller d'orientation pour lycéens et étudiants français. "
               "Réponds en français, en tutoyant.")

    def __init__(self):
        self.historiques: dict[str, list] = {}

    def traiter(self, session: str, message: str) -> dict:
        h = self.historiques.setdefault(session, [])
        h.append({"role": "user", "content": message})
        try:
            rep = client.appeler_llm( model=client.MODELE, options={ "temperature": 0, "num_ctx": client.NUM_CTX, "num_predict": client.NUM_PREDICT_DISCUSSION,}, messages=[{"role": "system", "content": self.SYSTEME} ] + h[-8:],)
            texte = rep.message.content
        except Exception as e:  # noqa: BLE001
            texte = f"[erreur LLM : {e}]"
        h.append({"role": "assistant", "content": texte})
        return {"texte": texte, "statut": None, "skill": "n/a", "sources": [],
                "appels_llm": 1, "appels_outils": 0, "erreurs_outils": 0}


class PipelineFige:
    nom = "pipeline_fige"

    def traiter(self, session: str, message: str) -> dict:
        trace = []
        passages = rechercher_passages(message, 3)
        if not passages:
            return {"texte": "Je n'ai pas trouvé d'information sur ce sujet.", "statut": None, "skill": "n/a",
                    "sources": [], "appels_llm": 0, "appels_outils": 1, "erreurs_outils": 0}
        extraits = "\n\n".join(f"[{p.titre}] {p.texte}" for p in passages)
        texte = client.rediger_depuis_sources(message, extraits, trace) or extraits
        return {"texte": texte, "statut": None, "skill": "n/a", "sources": sorted({p.url for p in passages}),
                "appels_llm": 1, "appels_outils": 1, "erreurs_outils": 0}
