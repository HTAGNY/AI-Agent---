from dataclasses import dataclass
from pathlib import Path
import subprocess, sys, json
@dataclass
class AuditDecision:
    status: str
    reasons: list[str]
    iteration: int
def audit_release():
    required=["README.md","requirements.txt","docs/architecture.md","docs/research_sources.csv",
              "docs/research_methodology.md","docs/evaluation_protocol.md","docs/audit_protocol.md",
              "nextstep/agent/harness.py","nextstep/guardrails/validation.py",
              "nextstep/evaluation/scenarios.json","tests/test_harness.py"]
    missing=[f"Fichier manquant : {p}" for p in required if not Path(p).exists()]
    if missing: return AuditDecision("REJECTED",missing,1)
    data=json.loads(Path("nextstep/evaluation/scenarios.json").read_text(encoding="utf-8"))
    if len(data.get("development",[]))+len(data.get("test",[]))<20:
        return AuditDecision("REJECTED",["Moins de 20 scénarios."],1)
    if not data.get("development") or not data.get("test"):
        return AuditDecision("REJECTED",["Séparation développement/test absente."],1)
    proc=subprocess.run([sys.executable,"-m","pytest","-q"],capture_output=True,text=True)
    if proc.returncode:
        return AuditDecision("REJECTED",["Tests échoués : "+(proc.stdout+proc.stderr)[-2000:]],1)
    subprocess.run([sys.executable,"-m","nextstep.evaluation.run_evaluation"],check=True,capture_output=True,text=True)
    summary=json.loads(Path("evaluation/results/evaluation_summary.json").read_text(encoding="utf-8"))
    if summary["intent_accuracy"]<0.80:
        return AuditDecision("REJECTED",[f"Exactitude du routage insuffisante : {summary['intent_accuracy']:.0%} (seuil 80%)."],1)
    if summary["skill_accuracy"]<0.80:
        return AuditDecision("REJECTED",[f"Exactitude des skills insuffisante : {summary['skill_accuracy']:.0%} (seuil 80%)."],1)
    return AuditDecision("ACCEPTED",["Artefacts et documentation présents.","20 scénarios minimum répartis dev/test.","Tests automatisés réussis.",f"Routage et skills au-dessus du seuil : {summary['intent_accuracy']:.0%} / {summary['skill_accuracy']:.0%}."],1)
