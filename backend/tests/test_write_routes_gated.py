"""Every mutating /api route rejects a request with no session (deny by
default, main.EditorAdminGateMiddleware). The only exceptions are logged-out
auth flows and the read-only exports in main._PUBLIC_WRITE_PATHS. Adding a
POST/PUT/PATCH/DELETE route needs no gate entry for this to stay green; making
one public means listing it there, and it must not take an upload."""
import re

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

import main


def _routes(routes):
    for r in routes:
        if isinstance(r, APIRoute):
            yield r
        elif hasattr(r, "original_router"):  # FastAPI >= 0.14x wraps included routers
            yield from _routes(r.original_router.routes)


def _has_own_auth(route):
    names, stack = set(), list(route.dependant.dependencies)
    while stack:
        d = stack.pop()
        names.add(getattr(d.call, "__name__", ""))
        stack.extend(d.dependencies)
    return "get_current_user" in names


def _mutating():
    return [(m, r) for r in _routes(main.app.routes) if r.path.startswith("/api/")
            for m in sorted(r.methods - {"GET", "HEAD", "OPTIONS"})]


def test_route_walk_sees_router_routes():
    # Guards the walk itself: an earlier version silently skipped every router.
    paths = {r.path for _, r in _mutating()}
    assert "/api/admin/users/{user_id}/role" in paths and "/api/auth/login" in paths


def test_every_write_route_rejects_anonymous():
    client = TestClient(main.app, raise_server_exceptions=False)
    leaks = []
    for method, route in _mutating():
        if not (main._is_gated(method, route.path) or _has_own_auth(route)):
            continue  # public by design; covered by the test below
        url = re.sub(r"\{[^}]+\}", "1", route.path)
        status = client.request(method, url, json={}).status_code
        if status != 401:
            leaks.append(f"{method} {route.path} -> {status}")
    assert not leaks, "write routes reachable without login:\n" + "\n".join(leaks)


def _editor_client(monkeypatch, *, allowed_pages=None, can_delete=1):
    """A client logged in as an editor, with no DB: auth lookups are faked."""
    import json
    user = {"id": 1, "email": "editor@example.com", "role": "editor", "can_delete": can_delete,
            "allowed_pages": json.dumps(allowed_pages) if allowed_pages is not None else None}
    a = main._auth
    monkeypatch.setattr(a, "decode_session_token", lambda t: {"sub": "1", "login_at": 1})
    monkeypatch.setattr(a, "renew_session_token", lambda t: None)
    monkeypatch.setattr(a, "get_user_by_id", lambda uid: user)
    monkeypatch.setattr(a, "_is_barred", lambda email: False)
    monkeypatch.setattr(a, "log_activity", lambda *args, **kw: None)
    client = TestClient(main.app, raise_server_exceptions=False)
    client.cookies.set(a.COOKIE_NAME, "fake")
    return client


# Bodies that fail validation (422) once past the gate, so no handler runs.
_MINES = ("POST", "/api/mines-production-despatch/monthly")


def test_editor_without_delete_right_cannot_delete(monkeypatch):
    client = _editor_client(monkeypatch, can_delete=0)
    for method, url in [("DELETE", "/api/capital-repair-row/999999"),
                        ("POST", "/api/special-steel-ipt-requirement/delete")]:
        r = client.request(method, url, json={})
        assert r.status_code == 403 and "delete" in r.json()["detail"], (method, url, r.text)
    # ...but non-delete writes still pass the gate
    assert client.request(*_MINES, json={}).status_code == 422


def test_restricted_editor_limited_to_their_modules(monkeypatch):
    client = _editor_client(monkeypatch, allowed_pages=["techno"])
    for method, url in [_MINES, ("POST", "/api/rake-detention/grid"),
                        ("POST", "/api/capital-repair-row"), ("POST", "/api/board-note/manual-text")]:
        r = client.request(method, url, json={})
        assert r.status_code == 403 and "access to this page" in r.json()["detail"], (method, url, r.text)
    client = _editor_client(monkeypatch, allowed_pages=["sail_mines"])
    assert client.request(*_MINES, json={}).status_code == 422


def test_every_page_module_route_exists():
    real = {(m, r.path) for m, r in _mutating()}
    stale = sorted(f"{m} {t} ({k})" for k, mod in main.PAGE_MODULES.items()
                   for m, t, _ in mod["routes"] if (m, t) not in real)
    assert not stale, f"PAGE_MODULES names routes that don't exist: {stale}"


def test_public_write_routes_are_listed_and_take_no_upload():
    by_path = {r.path: r for _, r in _mutating()}
    stale = sorted(main._PUBLIC_WRITE_PATHS - set(by_path))
    assert not stale, f"_PUBLIC_WRITE_PATHS names routes that don't exist: {stale}"
    for method, route in _mutating():
        if main._is_gated(method, route.path) or _has_own_auth(route):
            continue
        assert route.path in main._PUBLIC_WRITE_PATHS or route.path.startswith("/api/auth/"), \
            f"{method} {route.path} is public but not listed in _PUBLIC_WRITE_PATHS"
        uploads = [p.name for p in route.dependant.body_params
                   if "UploadFile" in str(p.field_info.annotation)]
        assert not uploads, f"public route {route.path} takes an upload: {uploads}"
