import asyncio

import pytest
from conftest import execute_sql

CURRENT_WEEK_SCORE = "/api/measurables/m1/scores/2026-11-09"
SALES_ISSUE_TODOS = "/api/issues/i8/todos"


@pytest.fixture
def cleanup():
    statements = []
    yield statements.append
    asyncio.run(execute_sql(";".join(statements)))


def actions(client, team_id, entity_id):
    entries = client.get(f"/api/teams/{team_id}/activity", params={"limit": 200}).json()
    return [entry["action"] for entry in reversed(entries) if entry["entity_id"] == entity_id]


CLEAR_CURRENT_WEEK_SCORE = (
    "DELETE FROM scores WHERE measurable_id = 'm1' AND week_start = '2026-11-09';"
    "DELETE FROM activity_logs WHERE entity_id = 'm1:2026-11-09'"
)


def test_a_mistaken_score_can_be_cleared_back_to_blank(sign_in, cleanup):
    asyncio.run(execute_sql(CLEAR_CURRENT_WEEK_SCORE))
    cleanup(CLEAR_CURRENT_WEEK_SCORE)
    blake = sign_in("u2")

    entered = blake.put(CURRENT_WEEK_SCORE, json={"value": 7})
    cleared = blake.put(CURRENT_WEEK_SCORE, json={"value": None})
    cleared_again = blake.put(CURRENT_WEEK_SCORE, json={"value": None})

    assert entered.json()["value"] == 7
    assert cleared.status_code == 200
    assert cleared.json() == {"week_start": "2026-11-09", "value": None, "status": "pending"}
    assert cleared_again.status_code == 200
    assert actions(blake, "team_lead", "m1:2026-11-09") == ["created", "deleted"]


def test_an_observer_cannot_clear_a_score(sign_in):
    response = sign_in("u5").put(CURRENT_WEEK_SCORE, json={"value": None})

    assert response.status_code == 403


def add_sales_todo(sign_in, cleanup, title="Call the ad agency"):
    todo = sign_in("u6").post(SALES_ISSUE_TODOS, json={"title": title, "owner_id": "u6"}).json()
    cleanup(f"DELETE FROM activity_logs WHERE entity_id = '{todo['id']}'")
    cleanup(f"DELETE FROM todos WHERE id = '{todo['id']}'")
    return todo


def test_a_todo_title_owner_and_due_date_can_be_corrected(sign_in, cleanup):
    todo = add_sales_todo(sign_in, cleanup, "Cal the ad agncy")

    response = sign_in("u6").patch(
        f"/api/todos/{todo['id']}", json={"title": "Call the ad agency", "owner_id": "u2", "due_date": "2026-11-20"}
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Call the ad agency"
    assert response.json()["owner"] == {"id": "u2", "name": "Blake Brooks"}
    assert response.json()["due_date"] == "2026-11-20"
    assert actions(sign_in("u6"), "team_sales", todo["id"]) == ["created", "updated"]


@pytest.mark.parametrize(
    ("body", "field"),
    [({"owner_id": "u7"}, "owner_id"), ({"title": ""}, "title"), ({"due_date": "soon"}, "due_date")],
    ids=["observer_owner", "blank_title", "bad_date"],
)
def test_a_todo_correction_is_validated(sign_in, cleanup, body, field):
    todo = add_sales_todo(sign_in, cleanup)

    response = sign_in("u6").patch(f"/api/todos/{todo['id']}", json=body)

    assert response.status_code == 422
    assert [error["field"] for error in response.json()["error"]["fields"]] == [field]


def test_a_deleted_todo_leaves_the_list_and_the_completion_rate(sign_in, cleanup):
    finley = sign_in("u6")
    before = finley.get("/api/teams/team_sales/todos").json()
    todo = add_sales_todo(sign_in, cleanup)
    finley.patch(f"/api/todos/{todo['id']}", json={"due_date": "2026-11-04"})
    counted = finley.get("/api/teams/team_sales/todos").json()

    deleted = finley.delete(f"/api/todos/{todo['id']}")
    after = finley.get("/api/teams/team_sales/todos").json()

    assert counted["completion"]["due"] == (before["completion"] or {"due": 0})["due"] + 1
    assert deleted.status_code == 204
    assert todo["id"] not in [item["id"] for item in after["todos"]]
    assert after["completion"] == before["completion"]
    assert finley.delete(f"/api/todos/{todo['id']}").status_code == 404
    assert finley.post(f"/api/todos/{todo['id']}/done").status_code == 404
    assert actions(finley, "team_sales", todo["id"])[-1] == "deleted"


@pytest.mark.parametrize(("user_id", "status"), [("u7", 403), ("u3", 404)], ids=["observer", "other_team"])
def test_only_people_who_can_change_the_team_edit_or_delete_its_todos(sign_in, cleanup, user_id, status):
    todo = add_sales_todo(sign_in, cleanup)
    user = sign_in(user_id)

    assert user.patch(f"/api/todos/{todo['id']}", json={"title": "Taken over"}).status_code == status
    assert user.delete(f"/api/todos/{todo['id']}").status_code == status


def test_an_issue_title_typo_can_be_fixed_without_touching_priority(sign_in, cleanup):
    blake = sign_in("u2")
    issue = blake.post("/api/teams/team_lead/issues", json={"title": "Hirign plan slipped", "priority": 4}).json()
    cleanup(f"DELETE FROM activity_logs WHERE entity_id = '{issue['id']}'")
    cleanup(f"DELETE FROM issues WHERE id = '{issue['id']}'")

    renamed = blake.patch(f"/api/issues/{issue['id']}", json={"title": "Hiring plan slipped"})
    reprioritised = blake.patch(f"/api/issues/{issue['id']}", json={"priority": 2})
    blank = blake.patch(f"/api/issues/{issue['id']}", json={"title": ""})

    assert renamed.json()["title"] == "Hiring plan slipped"
    assert renamed.json()["priority"] == 4
    assert reprioritised.json()["title"] == "Hiring plan slipped"
    assert reprioritised.json()["priority"] == 2
    assert blank.status_code == 422
    assert sign_in("u5").patch(f"/api/issues/{issue['id']}", json={"title": "Observer edit"}).status_code == 403


@pytest.fixture
def remove_started_meetings():
    yield
    asyncio.run(execute_sql("DELETE FROM meetings WHERE id NOT IN ('mt1', 'mt2')"))


def test_the_facilitator_can_go_back_one_section(sign_in, remove_started_meetings):
    meeting_id = sign_in("u2").post("/api/teams/team_lead/meetings").json()["id"]
    url = f"/api/meetings/{meeting_id}"
    sign_in("u2").post(f"{url}/next", json={"from_section": "scorecard"})

    back = sign_in("u2").post(f"{url}/back", json={"from_section": "ids"})
    stale = sign_in("u2").post(f"{url}/back", json={"from_section": "ids"})
    first = sign_in("u2").post(f"{url}/back", json={"from_section": "scorecard"})
    sign_in("u3").post(f"{url}/join")
    not_facilitator = sign_in("u3").post(f"{url}/back", json={"from_section": "scorecard"})

    assert back.status_code == 200
    assert back.json()["section"] == "scorecard"
    assert stale.status_code == 409
    assert stale.json()["error"]["message"] == "The meeting has already moved on"
    assert first.status_code == 409
    assert first.json()["error"]["message"] == "Scorecard is the first section"
    assert not_facilitator.status_code == 403
