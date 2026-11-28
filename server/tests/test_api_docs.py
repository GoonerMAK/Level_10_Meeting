import json
import re
from pathlib import Path

import pytest
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute

from app.main import ROUTERS, app
from app.modules.auth.dependencies import get_current_user
from app.modules.live.messages import Changed, Hello, MeetingMessage, live_message
from conftest import undocumented

LIVE_CONNECTION_DOC = Path(__file__).resolve().parents[2] / "docs" / "live-connection.md"
ERROR_SHAPE = "#/components/schemas/ErrorBody"

API_ROUTES = [route for router in ROUTERS for route in router.routes if isinstance(route, APIRoute)]


def route_id(route):
    return f"{sorted(route.methods)[0]} {route.path}"


def operation(route):
    return app.openapi()["paths"][f"/api{route.path}"][sorted(route.methods)[0].lower()]


def depends_on(dependant: Dependant, call) -> bool:
    return any(sub.call is call or depends_on(sub, call) for sub in dependant.dependencies)


def takes_checked_input(dependant: Dependant) -> bool:
    checked_path = any(param.field_info.annotation is not str for param in dependant.path_params)
    return bool(checked_path or dependant.query_params or dependant.body_params) or any(
        takes_checked_input(sub) for sub in dependant.dependencies
    )


def documented_errors(route):
    return {
        int(status): response["content"]["application/json"]["schema"]["$ref"]
        for status, response in operation(route)["responses"].items()
        if int(status) >= 400
    }


@pytest.mark.parametrize("route", API_ROUTES, ids=route_id)
def test_each_route_documents_its_errors_in_the_real_shape(route):
    errors = documented_errors(route)

    if depends_on(route.dependant, get_current_user):
        assert 401 in errors
    if takes_checked_input(route.dependant):
        assert 422 in errors
    assert set(errors.values()) <= {ERROR_SHAPE}


def test_the_docs_check_names_an_error_a_route_returned_but_does_not_list():
    returned = {("POST", "/issues/{issue_id}/solve", 409), ("POST", "/issues/{issue_id}/solve", 418)}

    assert undocumented(returned, app.openapi()["paths"]) == ["POST /api/issues/{issue_id}/solve 418"]


def test_the_framework_default_error_shape_is_gone():
    schemas = app.openapi()["components"]["schemas"]

    assert "HTTPValidationError" not in schemas
    assert "ValidationError" not in schemas


def live_connection_doc_examples():
    text = LIVE_CONNECTION_DOC.read_text(encoding="utf-8")
    return [json.loads(block) for block in re.findall(r"```json\n(.*?)\n```", text, re.DOTALL)]


def test_live_connection_doc_examples_match_the_messages_the_server_sends():
    examples = live_connection_doc_examples()
    parsed = [live_message.validate_python(example) for example in examples]

    assert {type(message) for message in parsed} == {Hello, MeetingMessage, Changed}
    assert [message.model_dump(mode="json") for message in parsed] == examples
