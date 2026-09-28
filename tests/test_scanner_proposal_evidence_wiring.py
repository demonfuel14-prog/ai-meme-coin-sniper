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
        filename=str(SCANNER_PATH),
    )


def _imported_names(
    tree,
    module_name,
):
    names = set()

    for node in tree.body:
        if (
            isinstance(node, ast.ImportFrom)
            and node.module == module_name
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
        for node in ast.walk(tree)
        if (
            isinstance(node, ast.Call)
            and isinstance(
                node.func,
                ast.Name,
            )
            and node.func.id
            == function_name
        )
    ]


def _is_closed_trades_subscript(
    node,
):
    return (
        isinstance(node, ast.Subscript)
        and isinstance(
            node.value,
            ast.Name,
        )
        and node.value.id
        == "paper_summary"
        and isinstance(
            node.slice,
            ast.Constant,
        )
        and node.slice.value
        == "closed_trades"
    )


def _parent_map(tree):
    parents = {}

    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(
            parent
        ):
            parents[child] = parent

    return parents


def _nearest_try(
    node,
    parents,
):
    current = node

    while current in parents:
        current = parents[current]

        if isinstance(current, ast.Try):
            return current

    return None


def _handler_exception_names(
    handler,
):
    exception_type = handler.type

    if isinstance(
        exception_type,
        ast.Name,
    ):
        return {
            exception_type.id,
        }

    if isinstance(
        exception_type,
        ast.Tuple,
    ):
        return {
            item.id
            for item in exception_type.elts
            if isinstance(
                item,
                ast.Name,
            )
        }

    return set()


def _assigns_none_to(
    statements,
    variable_name,
):
    for statement in statements:
        for node in ast.walk(statement):
            if not isinstance(
                node,
                ast.Assign,
            ):
                continue

            if not (
                isinstance(
                    node.value,
                    ast.Constant,
                )
                and node.value.value
                is None
            ):
                continue

            for target in node.targets:
                if (
                    isinstance(
                        target,
                        ast.Name,
                    )
                    and target.id
                    == variable_name
                ):
                    return True

    return False


def test_scanner_imports_protected_evidence_pipeline():
    tree = _scanner_tree()

    evidence_imports = (
        _imported_names(
            tree,
            "python.proposal_evidence",
        )
    )

    safeguard_imports = (
        _imported_names(
            tree,
            "python.learning_safeguards",
        )
    )

    assert (
        "build_proposal_selection_dataset"
        in evidence_imports
    )

    assert (
        "LearningDataSafeguardError"
        in safeguard_imports
    )


def test_scanner_builds_evidence_from_champion_closed_trades():
    tree = _scanner_tree()

    calls = _named_calls(
        tree,
        "build_proposal_selection_dataset",
    )

    assert len(calls) == 1

    call = calls[0]

    assert len(call.args) == 1

    assert _is_closed_trades_subscript(
        call.args[0]
    )


def test_scanner_fails_closed_if_evidence_pipeline_rejects_data():
    tree = _scanner_tree()

    calls = _named_calls(
        tree,
        "build_proposal_selection_dataset",
    )

    assert len(calls) == 1

    parents = _parent_map(tree)

    protected_try = _nearest_try(
        calls[0],
        parents,
    )

    assert protected_try is not None

    matching_handlers = [
        handler
        for handler
        in protected_try.handlers
        if (
            "LearningDataSafeguardError"
            in _handler_exception_names(
                handler
            )
        )
    ]

    assert len(
        matching_handlers
    ) == 1

    assert _assigns_none_to(
        matching_handlers[0].body,
        "proposal_selection_dataset",
    )


def test_scanner_passes_verified_dataset_to_learning_evaluation():
    tree = _scanner_tree()

    calls = _named_calls(
        tree,
        "evaluate_and_record_learning",
    )

    assert len(calls) == 1

    call = calls[0]

    keyword = next(
        (
            item
            for item in call.keywords
            if item.arg
            == "selection_dataset"
        ),
        None,
    )

    assert keyword is not None

    assert isinstance(
        keyword.value,
        ast.Name,
    )

    assert (
        keyword.value.id
        == "proposal_selection_dataset"
    )
