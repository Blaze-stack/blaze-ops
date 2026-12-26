from mesh_relay_client.formatting import format_verify


def test_verify_output_summarizes_valid_chain():
    output = format_verify(
        {"room": "general", "valid": True, "checked": 2, "head_hash": "abc", "errors": []}
    )

    assert "Room: general" in output
    assert "Status: valid" in output
    assert "Checked: 2" in output
    assert "Head hash: abc" in output


def test_verify_output_includes_errors():
    output = format_verify(
        {
            "room": "general",
            "valid": False,
            "checked": 1,
            "head_hash": "abc",
            "errors": [
                {
                    "sequence": 1,
                    "field": "previous_hash",
                    "expected": "good",
                    "actual": "bad",
                }
            ],
        }
    )

    assert "Status: invalid" in output
    assert "sequence 1: previous_hash expected good actual bad" in output
