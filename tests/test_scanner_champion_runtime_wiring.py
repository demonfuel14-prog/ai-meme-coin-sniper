import ast
from pathlib import Path


SCANNER_PATH = Path(
    "python/meme_coin_scanner.py"
)


def _source():
    return SCANNER_PATH.read_text(
        encoding="utf-8-sig"
    )


def _tree():
    return ast.parse(
        _source(),
        filename=str(SCANNER_PATH),
    )


def _assigned_call(name):
    for node in ast.walk(_tree()):
        if not isinstance(node, ast.Assign):
            continue

        if len(node.targets) != 1:
            continue

        target = node.targets[0]

        if (
            isinstance(target, ast.Name)
            and target.id == name
            and isinstance(node.value, ast.Call)
        ):
            return node.value

    raise AssertionError(
        f"Missing assignment call: {name}"
    )


def _keyword(call, name):
    for keyword in call.keywords:
        if keyword.arg == name:
            return ast.unparse(
                keyword.value
            )

    raise AssertionError(
        f"Missing keyword: {name}"
    )


def _calls_named(name):
    result = []

    for node in ast.walk(_tree()):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == name
        ):
            result.append(node)

    return result


def test_scanner_imports_runtime_resolver():
    imports = [
        node
        for node in _tree().body
        if (
            isinstance(node, ast.ImportFrom)
            and node.module
            == "python.champion_runtime"
        )
    ]

    assert len(imports) == 1

    assert {
        alias.name
        for alias in imports[0].names
    } == {
        "resolve_runtime_champion_config",
    }


def test_runtime_resolves_before_primary_trader():
    source = _source()

    assert source.index(
        "runtime_champion = ("
    ) < source.index(
        "paper_trader = PaperTrader("
    )


def test_primary_trader_uses_canonical_runtime():
    call = _assigned_call(
        "paper_trader"
    )

    assert (
        _keyword(
            call,
            "strategy_version",
        )
        == "runtime_champion_version"
    )

    assert (
        _keyword(
            call,
            "stop_loss_pct",
        )
        == "runtime_stop_loss_pct"
    )

    assert (
        _keyword(
            call,
            "take_profit_pct",
        )
        == "runtime_take_profit_pct"
    )


def test_challenger_start_uses_runtime_champion_if_present():
    calls = _calls_named(
        "start_challenger_test"
    )

    for call in calls:
        expressions = [
            ast.unparse(argument)
            for argument in call.args
        ]

        expressions.extend(
            ast.unparse(keyword.value)
            for keyword in call.keywords
            if keyword.arg
            == "champion_version"
        )

        assert (
            "runtime_champion_version"
            in expressions
        )


def test_learning_engine_uses_runtime_parameters():
    calls = _calls_named(
        "evaluate_and_record_learning"
    )

    assert len(calls) == 1

    call = calls[0]

    current_parameters = None

    for keyword in call.keywords:
        if keyword.arg == "current_parameters":
            current_parameters = keyword.value
            break

    assert isinstance(
        current_parameters,
        ast.Dict,
    )

    values = {
        key.value: ast.unparse(value)
        for key, value in zip(
            current_parameters.keys,
            current_parameters.values,
        )
        if isinstance(
            key,
            ast.Constant,
        )
    }

    assert values == {
        "score_threshold": (
            "runtime_score_threshold"
        ),
        "stop_loss_pct": (
            "runtime_stop_loss_pct"
        ),
        "take_profit_pct": (
            "runtime_take_profit_pct"
        ),
    }


def test_legacy_values_are_fallback_only():
    source = _source()

    marker = (
        'runtime_champion_version = '
        'runtime_champion[\n'
        '    "champion_version"\n'
        ']'
    )

    assert marker in source

    tail = source.split(
        marker,
        1,
    )[1]

    assert "SCORE_THRESHOLD" not in tail
    assert "settings.stop_loss" not in tail
    assert "settings.take_profit" not in tail

    assert (
        'strategy_versions["champion"]'
        not in tail
    )


def test_runtime_threshold_drives_scanner():
    source = _source()

    assert (
        "passed = score >= "
        "runtime_score_threshold"
        in source
    )

    assert (
        "score_threshold="
        "runtime_score_threshold"
        in source
    )