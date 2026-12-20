import json, uuid
from datetime import datetime, timezone
from pathlib import Path
def log_event(event: str, details: dict) -> str:
    path=Path("nextstep/data/traces.jsonl"); path.parent.mkdir(parents=True,exist_ok=True)
    trace_id=str(uuid.uuid4())
    row={"timestamp":datetime.now(timezone.utc).isoformat(),"trace_id":trace_id,"event":event,"details":details}
    with path.open("a",encoding="utf-8") as f: f.write(json.dumps(row,ensure_ascii=False)+"\n")
    return trace_id
