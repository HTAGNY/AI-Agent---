import pytest
from nextstep.tools import actions


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(actions, "DB", tmp_path / "nextstep.sqlite3")
    return tmp_path / "nextstep.sqlite3"


def test_save_and_list_actions_are_session_scoped(isolated_db):
    first = actions.save_action("session-a", "Préparer mon CV")
    actions.save_action("session-b", "Préparer mon CV")
    assert first["saved"] is True
    assert len(actions.list_actions("session-a")) == 1
    assert len(actions.list_actions("session-b")) == 1
    assert actions.list_actions("session-a")[0]["done"] is False


def test_action_plan_deduplicates_titles(isolated_db):
    saved = actions.save_action_plan("session-a", ["CV", "CV", "Candidater"])
    assert len(saved) == 3
    assert len(actions.list_actions("session-a")) == 2


def test_completion_and_delete_require_owning_session(isolated_db):
    action = actions.save_action("session-a", "Contacter la Mission Locale")
    action_id = action["id"]
    assert actions.set_action_done("session-b", action_id) is False
    assert actions.set_action_done("session-a", action_id) is True
    assert actions.list_actions("session-a")[0]["done"] is True
    assert actions.delete_action("session-b", action_id) is False
    assert actions.delete_action("session-a", action_id) is True
    assert actions.list_actions("session-a") == []


def test_empty_values_are_rejected(isolated_db):
    with pytest.raises(ValueError):
        actions.save_action("session-a", "  ")
