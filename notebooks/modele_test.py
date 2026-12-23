import time
from typing import Literal

from ollama import chat
from pydantic import BaseModel


class Intention(BaseModel):
    skill: Literal["formations", "metiers", "aides"]
    confiance: float


QUESTIONS = [
    ("Quels masters en RH après une licence éco-gestion à Rennes ?", "formations"),
    ("Qu'est-ce que fait un product manager au quotidien ?", "metiers"),
    ("J'ai droit à une aide pour mon loyer en alternance ?", "aides"),
    ("Quelles écoles d'ingénieurs après une spé maths-physique ?", "formations"),
    ("Quels débouchés après un master finance ?", "metiers"),
]

MODELE = "qwen2.5:3b"
SYSTEME = ("Tu classes la demande d'un étudiant dans un skill : "
           "formations, metiers ou aides. Réponds uniquement en JSON.")

bonnes = 0
debut = time.time()
for question, attendu in QUESTIONS:
    reponse = chat(
        model=MODELE,
        messages=[{"role": "system", "content": SYSTEME},
                  {"role": "user", "content": question}],
        format=Intention.model_json_schema(),
        options={"temperature": 0},
    )
    intention = Intention.model_validate_json(reponse.message.content)
    ok = intention.skill == attendu
    bonnes += ok
    print(f"{'✅' if ok else '❌'} {intention.skill:<10} ({intention.confiance:.2f}) ← {question}")

print(f"\n{MODELE} : {bonnes}/{len(QUESTIONS)} correctes en {time.time() - debut:.1f} s")