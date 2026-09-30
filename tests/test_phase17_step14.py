from python.phase17_security import (
    SECURITY_HISTORY_LIMIT,
    SecurityJournal,
)


def test_security_journal_is_bounded_atomic_and_secret_safe(tmp_path):
    path = tmp_path / "security.json"
    journal = SecurityJournal(path)

    secret = "secret-value-123456789"

    for index in range(
        SECURITY_HISTORY_LIMIT + 25
    ):
        journal.record(
            "test",
            {
                "index": index,
                "api_token": secret,
                "message": f"value {secret}",
            },
            environ={"API_TOKEN": secret},
        )

    state = journal.load()

    assert len(state["history"]) == SECURITY_HISTORY_LIMIT
    assert secret not in path.read_text(encoding="utf-8")
    assert not list(tmp_path.glob("*.tmp"))