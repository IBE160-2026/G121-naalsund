"""The typed API contract: named models, one envelope component, a fresh committed export."""

import json

from app.export_openapi import OUTPUT, render


def _schema() -> dict:
    return json.loads(render())


def _resolve(schema: dict, node: dict) -> dict:
    while "$ref" in node:
        name = node["$ref"].rsplit("/", 1)[-1]
        node = schema["components"]["schemas"][name]
    return node


def test_openapi_is_fresh() -> None:
    assert OUTPUT.is_file(), "frontend/openapi.json is missing: run `uv run python -m app.export_openapi`"
    committed = OUTPUT.read_bytes().decode("utf-8")
    assert committed == render(), "frontend/openapi.json is stale: run `uv run python -m app.export_openapi`"


def test_render_is_deterministic() -> None:
    first = render()
    assert first == render()
    assert first.endswith("}\n") and "\r" not in first
    assert first.startswith('{\n  "components"')


# Operations whose 2xx body is a file, not JSON (explicit allow-list).
BINARY_OPERATIONS: dict[str, set[str]] = {
    "get_key_frame": {"image/jpeg"},
    "get_clip_video": {"video/mp4", "video/quicktime"},
    "get_clip_thumb": {"image/jpeg"},
}


def test_every_2xx_response_is_a_named_model() -> None:
    schema = _schema()
    for path, item in schema["paths"].items():
        for method, operation in item.items():
            for status, response in operation["responses"].items():
                if not status.startswith("2") or status == "204":
                    continue
                if operation["operationId"] in BINARY_OPERATIONS:
                    media = BINARY_OPERATIONS[operation["operationId"]]
                    assert set(response["content"]) == media, f"{path}: only {media}"
                    for media_type in media:
                        assert response["content"][media_type]["schema"] == {"type": "string", "format": "binary"}
                    continue
                body = response["content"]["application/json"]["schema"]
                assert "$ref" in body, f"{method.upper()} {path} {status}: use a named response model"
                target = _resolve(schema, body)
                assert target.get("type") == "object" and target.get("properties"), f"{path}: bare object"
                assert target.get("additionalProperties") is not True, f"{path}: additionalProperties"


def test_error_responses_reference_the_one_envelope_component() -> None:
    schema = _schema()
    names = list(schema["components"]["schemas"])
    assert names.count("ErrorResponse") == 1
    assert not [n for n in names if n.startswith("ErrorResponse") and n != "ErrorResponse"]
    assert "HTTPValidationError" not in names
    for item in schema["paths"].values():
        for operation in item.values():
            for status, response in operation["responses"].items():
                if status.startswith(("4", "5")):
                    ref = response["content"]["application/json"]["schema"]["$ref"]
                    assert ref == "#/components/schemas/ErrorResponse"


def test_system_routes_are_in_the_contract() -> None:
    schema = _schema()
    assert set(schema["paths"]) >= {"/api/config", "/api/health"}
    assert set(schema["paths"]["/api/config"]) == {"get"}
    components = schema["components"]["schemas"]
    assert components["ConfigOut"]["properties"] == {
        "mock_mode": {"title": "Mock Mode", "type": "boolean"},
        "chat_enabled": {"title": "Chat Enabled", "type": "boolean"},
        "history_enabled": {"title": "History Enabled", "type": "boolean"},
        "consent": {"$ref": "#/components/schemas/ConsentOut"},
        "guide_steps": {"items": {"$ref": "#/components/schemas/GuideStep"}, "title": "Guide Steps", "type": "array"},
        "upload": {"$ref": "#/components/schemas/UploadLimitsOut"},
    }
    assert "guide_steps" in components["ConfigOut"]["required"]
    assert "upload" in components["ConfigOut"]["required"]
    assert set(components["UploadLimitsOut"]["properties"]) == {
        "formats",
        "max_clip_seconds",
        "max_upload_mb",
        "max_clips_per_player",
    }
    assert components["GuideStep"]["type"] == "string"
    assert components["GuideStep"]["enum"] == ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"]
    assert set(components["ConsentOut"]["properties"]) == {"version", "text"}
    assert components["HealthOut"]["properties"]["status"]["const"] == "ok"
    assert set(components["ErrorCode"]["enum"]) >= {"not_found", "csrf_header_missing"}


def test_signup_is_in_the_contract() -> None:
    schema = _schema()
    assert set(schema["paths"]["/api/auth/signup"]) == {"post"}
    operation = schema["paths"]["/api/auth/signup"]["post"]
    assert operation["operationId"] == "signup"
    assert operation["requestBody"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/SignupIn"
    responses = operation["responses"]
    assert set(responses) == {"201", "403", "409", "422", "500"}
    assert responses["201"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/MeOut"
    for status in ("403", "409", "422", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    for code in ("email_invalid", "password_invalid", "consent_required", "consent_outdated"):
        assert code in responses["422"]["description"]
    assert "email_taken" in responses["409"]["description"]
    components = schema["components"]["schemas"]
    assert set(components["MeOut"]["properties"]) == {"email", "analyses_count", "clips_count"}
    assert set(components["MeOut"]["required"]) == {"email", "analyses_count", "clips_count"}
    assert set(components["SignupIn"]["properties"]) == {"email", "password", "consent", "consent_version"}
    assert "HTTPValidationError" not in components and "ValidationError" not in components
    assert set(components["ErrorCode"]["enum"]) >= {
        "email_invalid", "password_invalid", "consent_required", "consent_outdated", "email_taken",
    }  # fmt: skip


def test_signin_and_me_are_in_the_contract() -> None:
    schema = _schema()
    signin = schema["paths"]["/api/auth/signin"]
    assert set(signin) == {"post"}
    operation = signin["post"]
    assert operation["operationId"] == "signin"
    assert operation["requestBody"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/SigninIn"
    responses = operation["responses"]
    assert set(responses) == {"200", "401", "403", "422", "500"}
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/MeOut"
    assert "invalid_credentials" in responses["401"]["description"]

    me = schema["paths"]["/api/me"]
    assert set(me) == {"get", "delete"}
    assert me["get"]["operationId"] == "get_me"
    assert set(me["get"]["responses"]) == {"200", "401", "500"}
    assert me["get"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/MeOut"
    for code in ("not_authenticated", "session_invalid"):
        assert code in me["get"]["responses"]["401"]["description"]

    components = schema["components"]["schemas"]
    assert set(components["SigninIn"]["properties"]) == {"email", "password"}
    assert set(components["ErrorCode"]["enum"]) >= {"invalid_credentials", "not_authenticated", "session_invalid"}


def test_signout_is_in_the_contract() -> None:
    schema = _schema()
    signout = schema["paths"]["/api/auth/signout"]
    assert set(signout) == {"post"}
    operation = signout["post"]
    assert operation["operationId"] == "signout"
    assert "requestBody" not in operation
    responses = operation["responses"]
    assert set(responses) == {"204", "401", "403", "500"}
    assert "content" not in responses["204"]
    for status in ("401", "403", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    for code in ("not_authenticated", "session_invalid"):
        assert code in responses["401"]["description"]
    assert "csrf_header_missing" in responses["403"]["description"]


def test_delete_me_is_in_the_contract() -> None:
    schema = _schema()
    operation = schema["paths"]["/api/me"]["delete"]
    assert operation["operationId"] == "delete_me"
    assert "requestBody" not in operation
    responses = operation["responses"]
    assert set(responses) == {"204", "401", "403", "500"}
    assert "content" not in responses["204"]
    for status in ("401", "403", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    for code in ("not_authenticated", "session_invalid"):
        assert code in responses["401"]["description"]
    assert "csrf_header_missing" in responses["403"]["description"]


def test_upload_clip_is_in_the_contract() -> None:
    schema = _schema()
    assert set(schema["paths"]["/api/clips"]) == {"get", "post"}
    operation = schema["paths"]["/api/clips"]["post"]
    assert operation["operationId"] == "upload_clip"
    body = operation["requestBody"]
    assert body["required"] is True
    assert set(body["content"]) == {"multipart/form-data"}
    form = body["content"]["multipart/form-data"]["schema"]
    assert form["required"] == ["file"]
    assert form["properties"] == {"file": {"type": "string", "format": "binary"}}
    responses = operation["responses"]
    assert set(responses) == {"201", "401", "403", "404", "409", "413", "415", "422", "500"}
    assert responses["201"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/UploadOut"
    assert "library_full" in responses["409"]["description"]
    assert "upload_too_large" in responses["413"]["description"]
    assert "unsupported_format" in responses["415"]["description"]
    for code in ("no_video_stream", "clip_too_long", "validation_error"):
        assert code in responses["422"]["description"]
    components = schema["components"]["schemas"]
    assert set(components["UploadOut"]["properties"]) == {"analysis_id", "clip_id"}
    assert set(components["UploadOut"]["required"]) == {"analysis_id", "clip_id"}
    assert set(components["ErrorCode"]["enum"]) >= {
        "library_full", "unsupported_format", "no_video_stream", "clip_too_long", "upload_too_large",
    }  # fmt: skip


def test_get_key_frame_is_in_the_contract() -> None:
    schema = _schema()
    item = schema["paths"]["/api/analyses/{analysis_id}/keyframes/{event}"]
    assert set(item) == {"get"}
    operation = item["get"]
    assert operation["operationId"] == "get_key_frame"
    assert "requestBody" not in operation
    params = {p["name"]: p["schema"] for p in operation["parameters"]}
    assert params["analysis_id"]["format"] == "uuid"
    assert params["event"]["type"] == "string" and "enum" not in params["event"]
    responses = operation["responses"]
    assert set(responses) == {"200", "401", "404", "422", "500"}
    assert responses["200"]["content"] == {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}
    for status in ("401", "404", "422", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    assert "not_found" in responses["404"]["description"]


def test_clip_media_is_in_the_contract() -> None:
    schema = _schema()
    binary = {"schema": {"type": "string", "format": "binary"}}
    video = schema["paths"]["/api/clips/{clip_id}/video"]
    assert set(video) == {"get"}
    operation = video["get"]
    assert operation["operationId"] == "get_clip_video"
    responses = operation["responses"]
    assert set(responses) == {"200", "206", "401", "404", "409", "416", "422", "500"}
    for status in ("200", "206"):
        assert responses[status]["content"] == {"video/mp4": binary, "video/quicktime": binary}
    assert "range_not_satisfiable" in responses["416"]["description"]
    for code in ("playback_not_ready", "playback_unavailable"):
        assert code in responses["409"]["description"]
    thumb = schema["paths"]["/api/clips/{clip_id}/thumb"]["get"]
    assert thumb["operationId"] == "get_clip_thumb"
    assert set(thumb["responses"]) == {"200", "401", "404", "409", "422", "500"}
    assert thumb["responses"]["200"]["content"] == {"image/jpeg": binary}
    codes = set(schema["components"]["schemas"]["ErrorCode"]["enum"])
    assert codes >= {"playback_not_ready", "playback_unavailable", "range_not_satisfiable"}


def test_get_clip_is_in_the_contract() -> None:
    schema = _schema()
    item = schema["paths"]["/api/clips/{clip_id}"]
    assert set(item) == {"get", "delete"}
    operation = item["get"]
    assert operation["operationId"] == "get_clip"
    assert "requestBody" not in operation
    params = {p["name"]: p["schema"] for p in operation["parameters"]}
    assert params["clip_id"]["format"] == "uuid"
    responses = operation["responses"]
    assert set(responses) == {"200", "401", "404", "422", "500"}
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/LibraryRow"
    for status in ("401", "404", "422", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    assert "not_found" in responses["404"]["description"]


def test_delete_clip_is_in_the_contract() -> None:
    schema = _schema()
    operation = schema["paths"]["/api/clips/{clip_id}"]["delete"]
    assert operation["operationId"] == "delete_clip"
    assert "requestBody" not in operation
    params = {p["name"]: p for p in operation["parameters"]}
    assert set(params) == {"clip_id", "keep_analysis"}
    assert params["clip_id"]["in"] == "path" and params["clip_id"]["schema"]["format"] == "uuid"
    keep = params["keep_analysis"]
    assert keep["in"] == "query" and keep["required"] is True
    assert keep["schema"]["type"] == "boolean"
    responses = operation["responses"]
    assert set(responses) == {"204", "401", "403", "404", "409", "422", "500"}
    assert "content" not in responses["204"]
    for status in ("401", "403", "404", "409", "422", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    assert "not_found" in responses["404"]["description"]
    assert "analysis_in_progress" in responses["409"]["description"]
    assert "validation_error" in responses["422"]["description"]
    assert "analysis_in_progress" in schema["components"]["schemas"]["ErrorCode"]["enum"]


def test_list_analyses_is_in_the_contract() -> None:
    schema = _schema()
    item = schema["paths"]["/api/analyses"]
    assert set(item) == {"get"}
    operation = item["get"]
    assert operation["operationId"] == "list_analyses"
    assert "requestBody" not in operation and "parameters" not in operation
    responses = operation["responses"]
    assert set(responses) == {"200", "401", "422", "500"}
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/AnalysisListOut"
    for status in ("401", "422", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    out = schema["components"]["schemas"]["AnalysisListOut"]
    assert out["required"] == ["rows"]
    assert out["properties"]["rows"]["items"]["$ref"] == "#/components/schemas/AnalysisListRow"
    row = schema["components"]["schemas"]["AnalysisListRow"]
    assert set(row["required"]) == {
        "analysis_id", "clip_id", "created_at", "status", "main_finding_label", "band"
    }  # fmt: skip
    assert row["properties"]["status"]["enum"] == ["queued", "running", "result", "rejection", "failed"]
    assert row["properties"]["analysis_id"]["format"] == "uuid"


def test_delete_analysis_is_in_the_contract() -> None:
    schema = _schema()
    item = schema["paths"]["/api/analyses/{analysis_id}"]
    assert set(item) == {"get", "delete"}
    operation = item["delete"]
    assert operation["operationId"] == "delete_analysis"
    assert "requestBody" not in operation
    params = {p["name"]: p for p in operation["parameters"]}
    assert set(params) == {"analysis_id"}
    assert params["analysis_id"]["in"] == "path" and params["analysis_id"]["schema"]["format"] == "uuid"
    responses = operation["responses"]
    assert set(responses) == {"204", "401", "403", "404", "409", "422", "500"}
    assert "content" not in responses["204"]
    for status in ("401", "403", "404", "409", "422", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
    assert "not_found" in responses["404"]["description"]
    assert "analysis_in_progress" in responses["409"]["description"]


def test_chat_operations_are_in_the_contract() -> None:
    schema = _schema()
    item = schema["paths"]["/api/analyses/{analysis_id}/chat"]
    assert set(item) == {"get", "post"}
    envelope = "#/components/schemas/ErrorResponse"

    get = item["get"]
    assert get["operationId"] == "get_chat"
    assert "requestBody" not in get
    assert {p["name"] for p in get["parameters"]} == {"analysis_id"}
    responses = get["responses"]
    assert set(responses) == {"200", "401", "404", "409", "422", "500"}
    assert responses["200"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ChatHistoryOut"
    for status in ("401", "404", "409", "422", "500"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == envelope

    post = item["post"]
    assert post["operationId"] == "ask_coach"
    assert post["requestBody"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ChatQuestionIn"
    responses = post["responses"]
    assert set(responses) == {"201", "401", "403", "404", "409", "422", "500", "503"}
    assert responses["201"]["content"]["application/json"]["schema"]["$ref"] == "#/components/schemas/ChatExchangeOut"
    for status in ("401", "403", "404", "409", "422", "500", "503"):
        assert responses[status]["content"]["application/json"]["schema"]["$ref"] == envelope
    assert "feature_disabled" in responses["404"]["description"]
    assert {"result_outdated", "chat_not_available"} <= set(
        code.strip("`, ()") for code in responses["409"]["description"].split()
    )
    assert "question_invalid" in responses["422"]["description"]
    assert "llm_unavailable" in responses["503"]["description"]

    components = schema["components"]["schemas"]
    assert set(components["ChatQuestionIn"]["properties"]) == {"question"}
    assert components["ChatHistoryOut"]["properties"]["messages"]["items"]["$ref"] == "#/components/schemas/ChatMessageOut"
    assert set(components["ChatExchangeOut"]["required"]) == {"question", "answer", "suggested_prompts"}
    assert set(components["ChatHistoryOut"]["required"]) == {"messages", "suggested_prompts"}
    for name in ("ChatHistoryOut", "ChatExchangeOut"):
        prompts = components[name]["properties"]["suggested_prompts"]
        assert prompts["type"] == "array" and prompts["items"] == {"type": "string"}, name
    message = components["ChatMessageOut"]
    assert set(message["required"]) == {
        "id", "role", "text", "kind", "refusal_class", "source", "based_on", "created_at",
    }  # fmt: skip
    assert message["properties"]["role"]["enum"] == ["player", "coach"]
    assert message["properties"]["based_on"]["items"]["$ref"] == "#/components/schemas/BasedOnItem"
    based_on = components["BasedOnItem"]
    assert set(based_on["required"]) == {"type", "id", "key", "label"}
    assert based_on["properties"]["type"]["enum"] == ["evidence", "fact"]
    for name in ("ChatQuestionIn", "ChatHistoryOut", "ChatExchangeOut", "ChatMessageOut", "BasedOnItem"):
        assert components[name].get("additionalProperties") is False, name
    assert set(components["ErrorCode"]["enum"]) >= {
        "chat_not_available", "llm_unavailable", "feature_disabled", "question_invalid",
    }  # fmt: skip
