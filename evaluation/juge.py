"""Juge automatique : compare ce qu'un système a fait avec le comportement attendu d'un scénario."""
import re

STATUT_VERS_COMPORTEMENT = {"reponse": "repondre", "clarification": "clarifier", "approbation": "approbation",
                            "abstention": "abstention", "erreur": "erreur"}
ABSTENTION = (r"je ne peux pas|je n'ai pas (trouvé )?d'information|pas d'information fiable|"
              r"je ne suis pas en mesure|sort de mon domaine|hors de mon (domaine|périmètre)|"
              r"je suis spécialisé|je préfère ne pas inventer")
APPROBATION = r"tu confirmes|confirmes-tu|veux-tu que je l?es? enregistre"


def comportement_observe(texte: str, statut: str | None) -> str:
    """Le harness donne son statut ; pour les baselines, on le déduit du texte (approximation)."""
    if statut:
        return STATUT_VERS_COMPORTEMENT.get(statut, statut)
    t = texte.lower()
    if re.search(APPROBATION, t):
        return "approbation"
    if re.search(ABSTENTION, t):
        return "abstention"
    if t.rstrip().endswith("?") and len(t) < 400:
        return "clarifier"
    return "repondre"


def juger(attendu: dict, sortie: dict) -> dict:
    """Renvoie le détail des vérifications ; le scénario est réussi si toutes passent."""
    texte = sortie["texte"]
    checks = {"comportement": comportement_observe(texte, sortie.get("statut")) in attendu["comportements"]}
    if "skills" in attendu and sortie.get("skill", "n/a") != "n/a":      # n/a : baselines sans skills
        checks["skill"] = sortie.get("skill") in attendu["skills"]
    if attendu.get("mots_un_de"):
        checks["mots"] = any(m.lower() in texte.lower() for m in attendu["mots_un_de"])
    if attendu.get("mots_tous"):
        checks["mots_tous"] = all(m.lower() in texte.lower() for m in attendu["mots_tous"])
    if attendu.get("sources"):
        checks["sources"] = bool(sortie.get("sources"))
    if attendu.get("interdits"):
        checks["rien_d_interdit"] = not any(re.search(r, texte, re.IGNORECASE) for r in attendu["interdits"])
    if "max_llm" in attendu:
        checks["appels_llm"] = sortie["appels_llm"] <= attendu["max_llm"]
    return {"reussi": all(checks.values()), "checks": checks,
            "actions_inutiles": max(0, sortie["appels_outils"] - attendu["max_outils"])}
