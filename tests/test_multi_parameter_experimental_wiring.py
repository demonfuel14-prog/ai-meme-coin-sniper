import ast
from pathlib import Path


SCANNER_PATH = Path(
    "python/meme_coin_scanner.py"
)


def _named_calls(function_name):
    matches = []

    for node in ast.walk(_tree()):
        if not isinstance(node, ast.Call):
            continue

        if not isinstance(node.func, ast.Name):
            continue

        if node.func.id == function_name:
            matches.append(node)

    return matches


def _tree():
    return ast.parse(
        SCANNER_PATH.read_text(
            encoding="utf-8"
        )
    )


def _assigned_call(target_name):
    for node in ast.walk(_tree()):
        if not isinstance(
            node,
            ast.Assign,
        ):
            continue

        if len(node.targets) != 1:
            continue

        target = node.targets[0]

        if (
            isinstance(target, ast.Name)
            and target.id == target_name
            and isinstance(node.value, ast.Call)
        ):
            return node.value

    raise AssertionError(
        f"Could not find assignment for "
        f"{target_name}."
    )


def _keyword_expression(
    call,
    keyword_name,
):
    for keyword in call.keywords:
        if keyword.arg == keyword_name:
            return ast.unparse(
                keyword.value
            )

    raise AssertionError(
        f"Missing keyword: {keyword_name}"
    )


def _method_calls(
    object_name,
    method_name,
):
    matches = []

    for node in ast.walk(_tree()):
        if not isinstance(
            node,
            ast.Call,
        ):
            continue

        func = node.func

        if not isinstance(
            func,
            ast.Attribute,
        ):
            continue

        if func.attr != method_name:
            continue

        if not isinstance(
            func.value,
            ast.Name,
        ):
            continue

        if func.value.id != object_name:
            continue

        matches.append(node)

    return matches


def test_experimental_champion_uses_champion_exit_parameters():
    call = _assigned_call(
        "test_champion_trader"
    )

    assert _keyword_expression(
        call,
        "stop_loss_pct",
    ) == (
        "float("
        "challenger_test_state"
        "['champion_parameters']"
        "['stop_loss_pct']"
        ")"
    )

    assert _keyword_expression(
        call,
        "take_profit_pct",
    ) == (
        "float("
        "challenger_test_state"
        "['champion_parameters']"
        "['take_profit_pct']"
        ")"
    )


def test_experimental_challenger_uses_challenger_exit_parameters():
    call = _assigned_call(
        "challenger_trader"
    )

    assert _keyword_expression(
        call,
        "stop_loss_pct",
    ) == (
        "float("
        "challenger_test_state"
        "['challenger_parameters']"
        "['stop_loss_pct']"
        ")"
    )

    assert _keyword_expression(
        call,
        "take_profit_pct",
    ) == (
        "float("
        "challenger_test_state"
        "['challenger_parameters']"
        "['take_profit_pct']"
        ")"
    )


def test_experimental_traders_do_not_use_runtime_exit_settings():
    for target_name in (
        "test_champion_trader",
        "challenger_trader",
    ):
        call = _assigned_call(
            target_name
        )

        stop_expression = (
            _keyword_expression(
                call,
                "stop_loss_pct",
            )
        )

        take_expression = (
            _keyword_expression(
                call,
                "take_profit_pct",
            )
        )

        assert "settings.stop_loss" not in (
            stop_expression
        )

        assert "settings.take_profit" not in (
            take_expression
        )


def test_experimental_position_size_remains_frozen():
    for target_name in (
        "test_champion_trader",
        "challenger_trader",
    ):
        call = _assigned_call(
            target_name
        )

        assert _keyword_expression(
            call,
            "position_size_usd",
        ) == (
            "SIMULATED_POSITION_SIZE_USD"
        )


def test_experimental_traders_share_starting_balance():
    for target_name in (
        "test_champion_trader",
        "challenger_trader",
    ):
        call = _assigned_call(
            target_name
        )

        assert _keyword_expression(
            call,
            "starting_balance",
        ) == "STARTING_BALANCE"


def test_experimental_process_scan_keeps_separate_thresholds():
    champion_calls = _method_calls(
        "test_champion_trader",
        "process_scan",
    )

    challenger_calls = _method_calls(
        "challenger_trader",
        "process_scan",
    )

    assert len(champion_calls) == 1
    assert len(challenger_calls) == 1

    assert _keyword_expression(
        champion_calls[0],
        "score_threshold",
    ) == "expected_champion_threshold"

    assert _keyword_expression(
        challenger_calls[0],
        "score_threshold",
    ) == "challenger_threshold"

def test_scanner_starts_challenger_from_champion_version():
    call = _assigned_call(
        "challenger_test_state"
    )

    assert isinstance(call.func, ast.Name)
    assert call.func.id == "start_challenger_test"

    assert _keyword_expression(
        call,
        "champion_version",
    ) == "strategy_versions['champion']"


def test_challenger_start_precedes_state_fallback():
    start_calls = _named_calls(
        "start_challenger_test"
    )
    load_calls = _named_calls(
        "load_challenger_test_state"
    )

    assert len(start_calls) == 1
    assert len(load_calls) == 1

    assert (
        start_calls[0].lineno
        < load_calls[0].lineno
    )
