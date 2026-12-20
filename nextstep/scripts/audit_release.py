import json
from nextstep.evaluation.auditor import audit_release
if __name__=="__main__":
    d=audit_release(); print(json.dumps({"status":d.status,"iteration":d.iteration,"reasons":d.reasons},ensure_ascii=False,indent=2))
    raise SystemExit(0 if d.status=="ACCEPTED" else 1)
