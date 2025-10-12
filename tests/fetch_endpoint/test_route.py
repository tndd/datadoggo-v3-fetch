"""FastAPIエンドポイントの振る舞いを確認する。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from pytest import MonkeyPatch

from fetch_api import main as app_module
from fetch_api.fetcher import NavigationTimeoutError, SelectorTimeoutError
from fetch_api.models import FetchRequest, FetchResponse


class _FakeService:
    """FastAPIのlifespanで差し替えるスタブ実装。"""

    def __init__(
        self,
        *,
        response: FetchResponse | None = None,
        error: Exception | None = None,
    ) -> None:
        self._response = response
        self._error = error
        self.startup_called = False
        self.shutdown_called = False
        self.last_payload: FetchRequest | None = None

    async def startup(self) -> None:
        self.startup_called = True

    async def shutdown(self) -> None:
        self.shutdown_called = True

    async def fetch(self, payload: FetchRequest) -> FetchResponse:
        self.last_payload = payload
        if self._error:
            raise self._error
        assert self._response is not None
        return self._response


@pytest.mark.asyncio
async def test_fetch_endpoint_success(monkeypatch: MonkeyPatch) -> None:
    # docs:
    # - 目的: 正常リクエストで200とフェッチ結果が返ることを保証する
    # - 検証観点: lifespan起動、依存差し替え、レスポンス項目
    fake_response = FetchResponse.model_validate(
        {
            "html": "<html></html>",
            "status_code": 200,
            "title": "ok",
            "final_url": "https://example.com/",
            "elapsed_ms": 123.4,
            "timestamp": datetime.now(tz=timezone.utc),
        }
    )
    fake_service = _FakeService(response=fake_response)

    def _service_factory(*args: Any, **kwargs: Any) -> _FakeService:
        return fake_service

    monkeypatch.setattr(app_module, "FetcherService", _service_factory)

    async def override(_: Request) -> _FakeService:
        return fake_service

    app_module.app.dependency_overrides[app_module.get_fetcher_service] = override
    try:
        async with app_module.lifespan(app_module.app):
            transport = ASGITransport(app=app_module.app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/fetch",
                    json={
                        "url": "https://example.com/",
                        "wait_for_selector": None,
                        "timeout": 10,
                    },
                )
    finally:
        app_module.app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["title"] == "ok"
    assert fake_service.startup_called
    assert fake_service.shutdown_called
    assert fake_service.last_payload is not None
    assert str(fake_service.last_payload.url) == "https://example.com/"


@pytest.mark.asyncio
async def test_fetch_endpoint_selector_timeout(monkeypatch: MonkeyPatch) -> None:
    # docs:
    # - 目的: SelectorTimeoutErrorが発生した際にHTTP 408で返却されるか確認する
    # - 検証観点: エラーハンドリングおよびdetailメッセージの透過
    fake_service = _FakeService(error=SelectorTimeoutError("要素が見つからない"))

    def _service_factory(*args: Any, **kwargs: Any) -> _FakeService:
        return fake_service

    monkeypatch.setattr(app_module, "FetcherService", _service_factory)

    async def override(_: Request) -> _FakeService:
        return fake_service

    app_module.app.dependency_overrides[app_module.get_fetcher_service] = override
    try:
        async with app_module.lifespan(app_module.app):
            transport = ASGITransport(app=app_module.app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/fetch",
                    json={
                        "url": "https://example.com/",
                        "wait_for_selector": "#missing",
                        "timeout": 5,
                    },
                )
    finally:
        app_module.app.dependency_overrides.clear()

    assert response.status_code == 408
    assert response.json()["detail"] == "要素が見つからない"


@pytest.mark.asyncio
async def test_fetch_endpoint_navigation_timeout(monkeypatch: MonkeyPatch) -> None:
    # docs:
    # - 目的: NavigationTimeoutErrorをHTTP 504へ正しくマッピングできているか
    # - 検証観点: detail文言とステータスコード
    fake_service = _FakeService(error=NavigationTimeoutError("遷移失敗"))

    def _service_factory(*args: Any, **kwargs: Any) -> _FakeService:
        return fake_service

    monkeypatch.setattr(app_module, "FetcherService", _service_factory)

    async def override(_: Request) -> _FakeService:
        return fake_service

    app_module.app.dependency_overrides[app_module.get_fetcher_service] = override
    try:
        async with app_module.lifespan(app_module.app):
            transport = ASGITransport(app=app_module.app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post(
                    "/fetch",
                    json={
                        "url": "https://example.com/",
                        "wait_for_selector": None,
                        "timeout": 5,
                    },
                )
    finally:
        app_module.app.dependency_overrides.clear()

    assert response.status_code == 504
    assert response.json()["detail"] == "遷移失敗"
