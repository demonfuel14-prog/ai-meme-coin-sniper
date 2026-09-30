import ast
from pathlib import Path


def test_historical_data_dashboard_route_is_get_only():
    source = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8"
    )

    tree = ast.parse(
        source
    )

    import_found = False
    route_found = False
    function_found = False

    for node in tree.body:
        if isinstance(
            node,
            ast.ImportFrom,
        ):
            if (
                node.module
                == "python.historical_data_status"
            ):
                names = {
                    alias.name
                    for alias in node.names
                }

                if (
                    "build_historical_data_status"
                    in names
                ):
                    import_found = True

        if not isinstance(
            node,
            (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
            ),
        ):
            continue

        if (
            node.name
            != "historical_data_status"
        ):
            continue

        function_found = True

        for decorator in node.decorator_list:
            if not isinstance(
                decorator,
                ast.Call,
            ):
                continue

            func = decorator.func

            if not (
                isinstance(
                    func,
                    ast.Attribute,
                )
                and isinstance(
                    func.value,
                    ast.Name,
                )
                and func.value.id == "app"
                and func.attr == "route"
            ):
                continue

            if not decorator.args:
                continue

            first = decorator.args[0]

            if not (
                isinstance(
                    first,
                    ast.Constant,
                )
                and first.value
                == "/api/historical-data"
            ):
                continue

            # No explicit methods means Flask GET/HEAD/OPTIONS only.
            method_keywords = {
                keyword.arg
                for keyword
                in decorator.keywords
            }

            assert "methods" not in method_keywords

            route_found = True

    assert import_found
    assert function_found
    assert route_found


def test_historical_dashboard_handler_is_read_only_status_call():
    source = Path(
        "dashboard.py"
    ).read_text(
        encoding="utf-8"
    )

    assert (
        "return jsonify("
        "build_historical_data_status())"
        in source
    )