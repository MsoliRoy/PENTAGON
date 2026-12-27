from fastapi.routing import APIRoute

from pentagon.api.app import create_app
from pentagon.core.config import settings


def _iter_api_route_paths(app) -> list[tuple[str, APIRoute]]:
    """Return (full_path, route) for APIRoutes, including FastAPI _IncludedRouter entries."""
    found: list[tuple[str, APIRoute]] = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            found.append((route.path, route))
            continue
        if type(route).__name__ == "_IncludedRouter":
            prefix = getattr(getattr(route, "include_context", None), "prefix", "") or ""
            original = getattr(route, "original_router", None)
            for nested in getattr(original, "routes", []) or []:
                if isinstance(nested, APIRoute):
                    found.append((prefix + nested.path, nested))
    return found


def test_create_app_registers_engineering_metrics_route() -> None:
    app = create_app()
    expected_path = f"{settings.api_prefix}/engineering/metrics"
    engineering_routes = [
        route for path, route in _iter_api_route_paths(app) if path == expected_path
    ]

    assert len(engineering_routes) == 1
    route = engineering_routes[0]
    assert "GET" in (route.methods or set())
    assert route.endpoint.__module__ == "pentagon.engineering.router"
    assert route.endpoint.__name__ == "read_engineering_metrics"
