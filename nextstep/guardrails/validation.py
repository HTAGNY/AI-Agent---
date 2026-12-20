import os
ALLOWED_TOOLS={"search_official_sources","save_action"}
MAX_TOOL_CALLS=int(os.getenv("NEXTSTEP_MAX_TOOL_CALLS","4"))
class GuardrailError(ValueError): pass
def validate_tool_call(name, arguments, calls_so_far):
    if name not in ALLOWED_TOOLS: raise GuardrailError(f"Tool not authorized: {name}")
    if calls_so_far >= MAX_TOOL_CALLS: raise GuardrailError("Per-run tool-call budget exceeded")
    if not isinstance(arguments,dict): raise GuardrailError("Arguments must be an object")
    if name=="search_official_sources":
        q=arguments.get("query")
        if not isinstance(q,str) or not q.strip() or len(q)>500: raise GuardrailError("Invalid search query")
    if name=="save_action":
        title=arguments.get("title")
        if not isinstance(title,str) or not title.strip() or len(title)>200: raise GuardrailError("Invalid action title")
