import pytest
from pydantic import ValidationError

from app.models.api import ChatFinal, ChatRequest, ProfileRequest, SavedMessage


def test_the_final_event_of_the_contract_validates():
    final = ChatFinal.model_validate(
        {
            "log_id": "11111111-1111-4111-8111-111111111111",
            "conversation_id": None,
            "path": "rag",
            "language": "mixed",
            "answer": "You can pay online. [P1]",
            "headline": None,
            "sources": [
                {
                    "ref": "P1",
                    "kind": "passage",
                    "id": "22222222-2222-4222-8222-222222222222",
                    "title": "Methods of Payment",
                    "url": "https://aubh.edu.bh/methods-of-payment/",
                    "last_verified": "2026-12-19",
                    "term": None,
                }
            ],
            "followup": None,
            "referral": None,
            "mascot_state": "answering",
        }
    )
    assert final.model_dump(mode="json")["sources"][0]["last_verified"] == "2026-12-19"


def test_a_chat_request_needs_a_question_and_rejects_unknown_fields():
    ChatRequest.model_validate(
        {"question": "Hi", "conversation_id": None, "history": [], "ui_language": "en"}
    )
    with pytest.raises(ValidationError):
        ChatRequest.model_validate({"question": "", "ui_language": "en"})
    with pytest.raises(ValidationError):
        ChatRequest.model_validate({"question": "Hi", "ui_language": "en", "user_id": "x"})


def test_a_guest_request_may_leave_out_conversation_and_history():
    request = ChatRequest.model_validate({"question": "Hi", "ui_language": "ar"})
    assert request.conversation_id is None and request.history == []


def test_profile_consent_can_only_be_true():
    assert ProfileRequest.model_validate({"major": "finance", "consent": True}).consent is True
    with pytest.raises(ValidationError):
        ProfileRequest.model_validate({"consent": False})
    with pytest.raises(ValidationError):
        ProfileRequest.model_validate({"year": 7})


def test_a_saved_message_has_no_log_id():
    assert "log_id" not in SavedMessage.model_fields
