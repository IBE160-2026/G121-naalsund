"""Cross-player isolation (Story 5.8, SM-9, FR-2): player A calls every ID-taking `/api/clips` and
`/api/analyses` route with player B's IDs of every row kind and always gets `404 not_found` with no
data, while B's rows, files and lists stay exactly as they were. With no session every such call is
`401 not_authenticated`.

The case list is keyed by `(method, path)` and checked against the real app's route table, so a new
`{id}` route under `/api/clips` or `/api/analyses` fails the coverage test until it is added here.

Rows are written straight into the database (helpers from the list tests) and the files by hand.
"""

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, Response
from sqlalchemy import select

from app.core import db
from app.core.files import get_file_store
from app.modules.identity.models import User
from app.modules.swings.models import Analysis, Clip
from tests.conftest import CSRF, PlayerClient
from tests.test_access import all_api_routes
from tests.test_delete_clip import _files
from tests.test_library_list import _add, _fault, _rejection, _user_id

SECRET_NAME = "Private Name"  # the stored filename stem `_add` writes
ID_PREFIXES = ("/api/clips", "/api/analyses")


@dataclass(frozen=True)
class Case:
    """How to call one ID route: which of B's IDs fill it (`clip` or `analysis`), the variants
    (query string, extra headers) to send for each ID, and the JSON body, if the route takes one."""

    kind: str
    variants: tuple[tuple[str, dict[str, str]], ...] = (("", {}),)
    body: dict[str, Any] | None = None


# Every ID-taking `/api/clips` and `/api/analyses` route. A new one must be added here.
CASES: dict[tuple[str, str], Case] = {
    ("GET", "/api/clips/{clip_id}"): Case("clip"),
    ("DELETE", "/api/clips/{clip_id}"): Case("clip", (("?keep_analysis=true", {}), ("?keep_analysis=false", {}))),
    ("GET", "/api/clips/{clip_id}/video"): Case("clip", (("", {}), ("", {"Range": "bytes=0-99"}))),
    ("GET", "/api/clips/{clip_id}/thumb"): Case("clip"),
    ("GET", "/api/analyses/{analysis_id}"): Case("analysis"),
    ("GET", "/api/analyses/{analysis_id}/keyframes/{event}"): Case("analysis"),
    ("DELETE", "/api/analyses/{analysis_id}"): Case("analysis"),
    ("POST", "/api/analyses/{analysis_id}/retry"): Case("analysis"),
    ("GET", "/api/analyses/{analysis_id}/chat"): Case("analysis"),
    ("POST", "/api/analyses/{analysis_id}/chat"): Case("analysis", body={"question": "What did you check?"}),
}


def id_routes(app: FastAPI) -> set[tuple[str, str]]:
    """`(method, path)` for every route under `/api/clips` or `/api/analyses` that takes a path parameter."""
    return {(m, p) for m, p in all_api_routes(app) if p.startswith(ID_PREFIXES) and "{" in p and m != "HEAD"}


def missing_cases(app: FastAPI) -> list[tuple[str, str]]:
    return sorted(r for r in id_routes(app) if r not in CASES)


def stale_cases(app: FastAPI) -> list[tuple[str, str]]:
    return sorted(r for r in CASES if r not in id_routes(app))


def _real_app() -> FastAPI:
    from app.main import create_app

    return create_app(start_worker=False)


# --- Coverage of the route table ------------------------------------------------------------------


def test_every_id_route_has_an_isolation_case() -> None:
    app = _real_app()
    assert id_routes(app), "the walk found no ID routes"
    assert missing_cases(app) == []
    assert stale_cases(app) == []


def test_the_coverage_check_names_a_new_id_route() -> None:
    app = _real_app()

    @app.get("/api/clips/{clip_id}/extra")
    async def extra(clip_id: UUID) -> dict[str, str]:
        return {}

    @app.post("/api/analyses/{analysis_id}/again")
    async def again(analysis_id: UUID) -> dict[str, str]:
        return {}

    @app.get("/api/clipsearch")  # no path parameter: not an ID route
    async def search() -> dict[str, str]:
        return {}

    assert missing_cases(app) == [
        ("GET", "/api/clips/{clip_id}/extra"),
        ("POST", "/api/analyses/{analysis_id}/again"),
    ]


def test_the_coverage_check_names_a_case_whose_route_is_gone() -> None:
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)

    @app.get("/api/clips/{clip_id}")
    async def one(clip_id: UUID) -> dict[str, str]:
        return {}

    assert ("GET", "/api/clips/{clip_id}") not in stale_cases(app)
    assert ("DELETE", "/api/clips/{clip_id}") in stale_cases(app)


# --- Two players, six row kinds each -------------------------------------------------------------


@dataclass
class Player:
    client: AsyncClient
    user_id: UUID
    email: str
    clips: dict[str, UUID] = field(default_factory=dict)
    analyses: dict[str, UUID] = field(default_factory=dict)

    def ids(self) -> list[str]:
        return [str(self.user_id), *(str(i) for i in self.clips.values()), *(str(i) for i in self.analyses.values())]

    def secrets(self) -> list[str]:
        """Strings that must never reach another player: IDs, email and the stored filename stem."""
        return [*self.ids(), self.email, SECRET_NAME]


async def _player(player_client: PlayerClient) -> Player:
    """A player with six row kinds, each with its files: clip + `result` analysis, clip + `rejection`
    analysis, a `clip_deleted` analysis (no clip), a clip whose analysis was deleted, clip + `failed`
    analysis, and a clip still being analysed (`queued`, playback `pending`)."""
    client = await player_client()
    me = await client.get("/api/me")
    assert me.status_code == 200, me.text
    player = Player(client, _user_id(client), me.json()["email"])
    kinds: dict[str, dict[str, Any]] = {
        "result": {"status": "result", "result": _fault()},
        "rejection": {"status": "rejection", "result": _rejection()},
        "clip_deleted": {"status": "result", "result": _fault(), "clip": False},
        "analysis_deleted": {"status": None},
        "failed": {"status": "failed"},
        "analysing": {"status": "queued", "playback_state": "pending"},
    }
    for kind, kwargs in kinds.items():
        clip_id, analysis_id = await _add(player.user_id, **kwargs)
        _files(player.user_id, clip_id, analysis_id)
        if clip_id is not None:
            player.clips[kind] = clip_id
        if analysis_id is not None:
            player.analyses[kind] = analysis_id
    return player


@pytest.fixture
async def players(player_client: PlayerClient) -> tuple[Player, Player]:
    a = await _player(player_client)
    b = await _player(player_client)
    assert set(b.clips) == {"result", "rejection", "analysis_deleted", "failed", "analysing"}
    assert set(b.analyses) == {"result", "rejection", "clip_deleted", "failed", "analysing"}
    return a, b


def _columns(row: Any) -> dict[str, Any]:
    return {c.key: getattr(row, c.key) for c in row.__mapper__.column_attrs}


async def _row_snapshot(user_id: UUID) -> dict[str, Any]:
    """Every column of the player's `users`, `clips` and `analyses` rows."""
    async with db.get_sessionmaker()() as session:
        user = await session.get(User, user_id)
        clips = (await session.scalars(select(Clip).where(Clip.user_id == user_id))).all()
        analyses = (await session.scalars(select(Analysis).where(Analysis.user_id == user_id))).all()
    return {
        "user": _columns(user),
        "clips": sorted((_columns(c) for c in clips), key=lambda r: str(r["id"])),
        "analyses": sorted((_columns(a) for a in analyses), key=lambda r: str(r["id"])),
    }


def _file_snapshot(user_id: UUID) -> dict[str, bytes]:
    """The player's file tree: relative path -> bytes."""
    root = get_file_store().user_dir(user_id)
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


async def _lists(client: AsyncClient) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for url in ("/api/clips", "/api/analyses", "/api/me"):
        response = await client.get(url)
        assert response.status_code == 200, response.text
        out[url] = response.json()
    return out


async def _state(b: Player) -> tuple[dict[str, Any], dict[str, bytes], dict[str, Any]]:
    return await _row_snapshot(b.user_id), _file_snapshot(b.user_id), await _lists(b.client)


def _ids_for(b: Player, kind: str) -> list[UUID]:
    return list((b.clips if kind == "clip" else b.analyses).values())


def _url(path: str, kind: str, target: UUID, query: str) -> str:
    params = {"clip_id": target} if kind == "clip" else {"analysis_id": target, "event": "top"}
    return path.format(**params) + query


async def _call(
    client: AsyncClient, method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None = None
) -> Response:
    return await client.request(method, url, headers={**CSRF, **headers}, json=body)


def _case_params() -> list[Any]:
    return [
        pytest.param(method, path, query, headers, id=f"{method} {path}{query}{' range' if headers else ''}")
        for (method, path), case in CASES.items()
        for query, headers in case.variants
    ]


# --- Another player's IDs are 404 -----------------------------------------------------------------


@pytest.mark.parametrize(("method", "path", "query", "headers"), _case_params())
async def test_another_players_ids_are_not_found_and_change_nothing(
    players: tuple[Player, Player], method: str, path: str, query: str, headers: dict[str, str]
) -> None:
    a, b = players
    kind = CASES[(method, path)].kind
    targets = _ids_for(b, kind)
    assert len(targets) == 5
    before = await _state(b)
    assert len(before[1]) == 5 * 3 + 5  # five clip folders of three files, five key frames

    for target in targets:
        response = await _call(a.client, method, _url(path, kind, target, query), headers, CASES[(method, path)].body)

        assert response.status_code == 404, (target, response.text)
        body = response.json()
        assert set(body) == {"error"}
        assert set(body["error"]) == {"code", "message"}
        assert body["error"]["code"] == "not_found"
        assert not [s for s in b.secrets() if s in response.text]
        assert "content-range" not in response.headers
        # Indistinguishable from an ID that does not exist at all.
        unknown = await _call(a.client, method, _url(path, kind, uuid4(), query), headers, CASES[(method, path)].body)
        assert (unknown.status_code, unknown.json()) == (response.status_code, body)

    assert await _state(b) == before


@pytest.mark.parametrize(("method", "path", "query", "headers"), _case_params())
async def test_every_id_route_is_401_without_a_session(
    players: tuple[Player, Player], client: AsyncClient, method: str, path: str, query: str, headers: dict[str, str]
) -> None:
    _, b = players
    kind = CASES[(method, path)].kind
    before = await _state(b)

    for target in _ids_for(b, kind):
        response = await _call(client, method, _url(path, kind, target, query), headers, CASES[(method, path)].body)

        assert response.status_code == 401, (target, response.text)
        body = response.json()
        assert set(body) == {"error"}
        assert set(body["error"]) == {"code", "message"}
        assert body["error"]["code"] == "not_authenticated"
        assert not [s for s in b.secrets() if s in response.text]

    assert await _state(b) == before


# --- A's own lists hold none of B's data ----------------------------------------------------------


async def test_a_players_lists_and_counts_hold_only_their_own_rows(players: tuple[Player, Player]) -> None:
    a, b = players

    lists = await _lists(a.client)

    for url, body in lists.items():
        text = str(body)
        assert not [i for i in b.ids() if i in text], url
        assert b.email not in text, url
    clips = lists["/api/clips"]
    assert clips["count"] == len(a.clips) == 5
    assert {r["row_id"] for r in clips["rows"]} == {
        *(str(i) for i in a.clips.values()),
        str(a.analyses["clip_deleted"]),
    }
    assert {r["analysis_id"] for r in lists["/api/analyses"]["rows"]} == {str(i) for i in a.analyses.values()}
    me = lists["/api/me"]
    assert (me["clips_count"], me["analyses_count"]) == (len(a.clips), len(a.analyses)) == (5, 5)


async def test_the_players_own_ids_work(players: tuple[Player, Player]) -> None:
    """Not vacuous: the same calls with A's own IDs reach A's rows."""
    a, _ = players
    for kind in a.clips:
        response = await a.client.get(f"/api/clips/{a.clips[kind]}")
        assert response.status_code == 200, response.text
    for kind in a.analyses:
        response = await a.client.get(f"/api/analyses/{a.analyses[kind]}")
        assert response.status_code == 200, response.text
    response = await a.client.get(f"/api/clips/{a.clips['result']}/thumb")
    assert response.status_code == 200 and response.content == b"x"
    response = await a.client.get(f"/api/clips/{a.clips['result']}/video")
    assert response.status_code == 200 and response.content == b"x"
    response = await a.client.get(f"/api/analyses/{a.analyses['result']}/keyframes/top")
    assert response.status_code == 200 and response.content == b"x"
