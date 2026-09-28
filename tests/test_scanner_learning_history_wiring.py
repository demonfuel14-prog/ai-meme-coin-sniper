import ast
from pathlib import Path


SCANNER_PATH = Path(
    "python/meme_coin_scanner.py"
)


def _scanner_tree():
    source = SCANNER_PATH.read_text(
        encoding="utf-8-sig"
    )

    return ast.parse(
        source,
        filename=str(
            SCANNER_PATH
        ),
    )


def _imported_names(
    tree,
    module_name,
):
    names = set()

    for node in tree.body:
        if (
            isinstance(
                node,
                ast.ImportFrom,
            )
            and node.module
            == module_name
        ):
            names.update(
                alias.name
                for alias in node.names
            )

    return names


def _named_calls(
    tree,
    function_name,
):
    return [
        node
        for node in ast.walk(
            tree
        )
        if (
            isinstance(
                node,
                ast.Call,
            )
            and isinstance(
                node.func,
                ast.Name,
            )
            and node.func.id
            == function_name
        )
    ]


def _keyword(
    call,
    name,
):
    return next(
        (
            item
            for item in call.keywords
            if item.arg == name
        ),
        None,
    )


def _is_name(
    node,
    name,
):
    return (
        isinstance(
            node,
            ast.Name,
        )
        and node.id == name
    )


def _is_attribute(
    node,
    object_name,
    attribute_name,
):
    return (
        isinstance(
            node,
            ast.Attribute,
        )
        and isinstance(
            node.value,
            ast.Name,
        )
        and node.value.id
        == object_name
        and node.attr
        == attribute_name
    )


def _assignment_for_call(
    tree,
    target_call,
):
    for node in ast.walk(
        tree
    ):
        if not isinstance(
            node,
            ast.Assign,
        ):
            continue

        if target_call in list(
            ast.walk(
                node.value
            )
        ):
            return node

    return None


def _assignment_to_name(
    tree,
    variable_name,
):
    for node in ast.walk(
        tree
    ):
        if not isinstance(
            node,
            ast.Assign,
        ):
            continue

        if any(
            isinstance(
                target,
                ast.Name,
            )
            and target.id
            == variable_name
            for target in node.targets
        ):
            return node

    return None


def test_scanner_imports_learning_evaluation_orchestrator():
    tree = _scanner_tree()

    learning_imports = (
        _imported_names(
            tree,
            "python.learning_history",
        )
    )

    proposal_imports = (
        _imported_names(
            tree,
            "python.strategy_proposals",
        )
    )

    assert (
        "evaluate_and_record_learning"
        in learning_imports
    )

    assert (
        "propose_strategy"
        not in proposal_imports
    )


def test_scanner_uses_orchestrator_instead_of_direct_proposal_call():
    tree = _scanner_tree()

    evaluation_calls = (
        _named_calls(
            tree,
            "evaluate_and_record_learning",
        )
    )

    proposal_calls = (
        _named_calls(
            tree,
            "propose_strategy",
        )
    )

    assert len(
        evaluation_calls
    ) == 1

    assert proposal_calls == []


def test_scanner_passes_runtime_inputs_to_learning_evaluation():
    tree = _scanner_tree()

    calls = _named_calls(
        tree,
        "evaluate_and_record_learning",
    )

    assert len(calls) == 1

    call = calls[0]

    champion = _keyword(
        call,
        "champion_version",
    )

    parameters = _keyword(
        call,
        "current_parameters",
    )

    paper_summary = _keyword(
        call,
        "paper_summary",
    )

    selection_dataset = _keyword(
        call,
        "selection_dataset",
    )

    assert champion is not None

    assert _is_attribute(
        champion.value,
        "paper_trader",
        "strategy_version",
    )

    assert parameters is not None

    assert isinstance(
        parameters.value,
        ast.Dict,
    )

    parameter_items = {}

    for key, value in zip(
        parameters.value.keys,
        parameters.value.values,
    ):
        assert isinstance(
            key,
            ast.Constant,
        )

        parameter_items[
            key.value
        ] = value

    assert set(
        parameter_items
    ) == {
        "score_threshold",
        "stop_loss_pct",
        "take_profit_pct",
    }

    assert _is_name(
        parameter_items[
            "score_threshold"
        ],
        "SCORE_THRESHOLD",
    )

    assert _is_attribute(
        parameter_items[
            "stop_loss_pct"
        ],
        "settings",
        "stop_loss",
    )

    assert _is_attribute(
        parameter_items[
            "take_profit_pct"
        ],
        "settings",
        "take_profit",
    )

    assert paper_summary is not None

    assert _is_name(
        paper_summary.value,
        "paper_summary",
    )

    assert selection_dataset is not None

    assert _is_name(
        selection_dataset.value,
        "proposal_selection_dataset",
    )


def test_scanner_preserves_strategy_proposal_display_value():
    tree = _scanner_tree()

    calls = _named_calls(
        tree,
        "evaluate_and_record_learning",
    )

    assert len(calls) == 1

    evaluation_assignment = (
        _assignment_for_call(
            tree,
            calls[0],
        )
    )

    assert (
        evaluation_assignment
        is not None
    )

    assert len(
        evaluation_assignment.targets
    ) == 1

    evaluation_target = (
        evaluation_assignment.targets[
            0
        ]
    )

    assert isinstance(
        evaluation_target,
        ast.Name,
    )

    evaluation_variable = (
        evaluation_target.id
    )

    proposal_assignment = (
        _assignment_to_name(
            tree,
            "strategy_proposal",
        )
    )

    assert (
        proposal_assignment
        is not None
    )

    value = (
        proposal_assignment.value
    )

    assert isinstance(
        value,
        ast.Subscript,
    )

    assert _is_name(
        value.value,
        evaluation_variable,
    )

    assert isinstance(
        value.slice,
        ast.Constant,
    )

    assert (
        value.slice.value
        == "proposal"
    )
