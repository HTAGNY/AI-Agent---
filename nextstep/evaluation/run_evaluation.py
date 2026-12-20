import json
from pathlib import Path
from nextstep.models import UserRequest
from nextstep.agent.harness import AgentHarness
from nextstep.evaluation.baseline import baseline_response
def main():
    data=json.loads(Path("nextstep/evaluation/scenarios.json").read_text(encoding="utf-8"))
    rows=[]; agent=AgentHarness()
    for split in ("development","test"):
        for case in data[split]:
            r=agent.run(UserRequest(message=case["message"]))
            rows.append({"split":split,"id":case["id"],"expected_intent":case["expected_intent"],"actual_intent":r.intent,"intent_correct":case["expected_intent"]==r.intent,"expected_skill":case["expected_skill"],"actual_skill":r.skill,"skill_correct":case["expected_skill"]==r.skill,"has_source":bool(r.sources),"baseline":baseline_response(case["message"])})
    out=Path("evaluation/results"); out.mkdir(parents=True,exist_ok=True)
    (out/"evaluation_raw.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    test=[x for x in rows if x["split"]=="test"]
    summary={"test_scenarios":len(test),"intent_accuracy":sum(x["intent_correct"] for x in test)/len(test),"skill_accuracy":sum(x["skill_correct"] for x in test)/len(test),"source_presence_rate":sum(x["has_source"] for x in test)/len(test),"note":"Mesures de routage sur scénarios synthétiques ; ne mesurent pas la vérité juridique ni l'impact réel sur l'insertion."}
    (out/"evaluation_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
