import pytest

from mesh_relay_client.client import PostPayload, quote_room


def test_post_payload_trims_sender_and_content():
    payload = PostPayload(sender=" alice ", content=" hello mesh ")

    assert payload.to_json() == {"sender": "alice", "content": "hello mesh"}


def test_post_payload_rejects_empty_values():
    with pytest.raises(ValueError, match="sender is required"):
        PostPayload(sender=" ", content="hello").to_json()

    with pytest.raises(ValueError, match="content is required"):
        PostPayload(sender="alice", content=" ").to_json()


def test_quote_room_encodes_room_path_segment():
    assert quote_room("General Room") == "General%20Room"
