"""Builds the requests that Alexa sends to the skill."""


def alexa_request(request_type, locale="en-US", intent=None, query=None, attributes=None, **extra):
    """Returns one request, ready for lambda_handler."""
    request = {
        "type": request_type,
        "requestId": "test-request-id",
        "timestamp": "2026-12-14T10:00:00Z",
        "locale": locale,
    }
    request.update(extra)

    if intent:
        request["intent"] = {"name": intent, "confirmationStatus": "NONE", "slots": {}}
    if intent == "GptQueryIntent":
        slot = {"name": "query", "confirmationStatus": "NONE"}
        if query:
            slot["value"] = query
        request["intent"]["slots"]["query"] = slot

    return {
        "version": "1.0",
        "session": {
            "new": False,
            "sessionId": "test-session-id",
            "application": {"applicationId": "test-app-id"},
            "attributes": attributes or {},
            "user": {"userId": "test-user-id"},
        },
        "context": {
            "System": {
                "application": {"applicationId": "test-app-id"},
                "user": {"userId": "test-user-id"},
                "device": {"deviceId": "test-device-id", "supportedInterfaces": {}},
            }
        },
        "request": request,
    }
