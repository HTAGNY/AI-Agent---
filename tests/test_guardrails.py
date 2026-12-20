import pytest
from nextstep.guardrails.validation import validate_tool_call,GuardrailError
def test_allowlisted_search(): validate_tool_call("search_official_sources",{"query":"logement"},0)
def test_unknown_tool_rejected():
    with pytest.raises(GuardrailError): validate_tool_call("delete_user",{},0)
def test_budget_rejected():
    with pytest.raises(GuardrailError): validate_tool_call("search_official_sources",{"query":"emploi"},4)
def test_empty_query_rejected():
    with pytest.raises(GuardrailError): validate_tool_call("search_official_sources",{"query":" "},0)
