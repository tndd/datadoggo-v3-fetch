"""FetcherService.fetchの単体テスト群。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from types import TracebackType
from typing import Any, cast

import pytest
from pydoll.browser.tab import Tab
from pydoll.exceptions import ElementNotFound, PageLoadTimeout, WaitElementTimeout

from fetch_api.config import Settings
from fetch_api.fetcher import (
    BrowserNotReadyError,
    BrowserProtocol,
    FetcherService,
    NavigationTimeoutError,
    SelectorTimeoutError,
)
from fetch_api.models import FetchRequest


class _FakeTab:
    """FetcherService内で利用されるTabのスタブ。"""

    def __init__(
        self,
        *,
        html: str,
        final_url: str,
        status_code: int = 200,
        title: str = "fake title",
        selector_should_fail: bool = False,
        selector_not_found: bool = False,
        raise_on_go_to: bool = False,
        custom_network_events: list[dict[str, Any]] | None = None,
    ) -> None:
        self._html = html
        self._final_url = final_url
        self._status_code = status_code
        self._title = title
        self._selector_should_fail = selector_should_fail
        self._selector_not_found = selector_not_found
        self._raise_on_go_to = raise_on_go_to
        self._callbacks: dict[int, Callable[[dict[str, Any]], Awaitable[Any]]] = {}
        self._callback_seq = 0
        self._current_url = "about:blank"
        self.reset_calls = 0
        self.simulate_redirect = False  # テストから設定できるようpublicに
        self.last_go_to_timeout: int | None = None
        self.last_query_timeout: int | None = None
        self._custom_network_events = custom_network_events

    async def enable_network_events(self) -> None:
        """pydoll互換のダミー実装。"""

    async def disable_network_events(self) -> None:
        """pydoll互換のダミー実装。"""

    async def on(
        self,
        event_name: str,
        callback: Callable[[dict[str, Any]], Awaitable[Any]],
        temporary: bool = False,
    ) -> int:
        """イベントリスナー登録(temporaryは今回は未使用)。"""

        self._callback_seq += 1
        self._callbacks[self._callback_seq] = callback
        return self._callback_seq

    async def remove_callback(self, callback_id: int) -> None:
        """登録済みコールバックを削除。"""

        self._callbacks.pop(callback_id, None)

    async def go_to(self, url: str, timeout: int = 300) -> None:
        """URL遷移とイベント発火を模擬する。"""

        if url == "about:blank":
            self.reset_calls += 1
            self._current_url = "about:blank"
            self._html = "<html></html>"
            return

        self.last_go_to_timeout = timeout
        if self._raise_on_go_to:
            raise PageLoadTimeout("timeout")

        self._current_url = self._final_url or url
        await self._emit_network_response()

    async def query(
        self,
        selector: str,
        timeout: int = 0,
        find_all: bool = False,
        raise_exc: bool = True,
    ) -> object | None:
        """セレクタ探索のダミー実装。"""

        self.last_query_timeout = timeout
        if self._selector_should_fail:
            raise WaitElementTimeout("not found")
        if self._selector_not_found:
            raise ElementNotFound("element not found")
        return object()

    @property
    async def page_source(self) -> str:
        """HTMLを返す。"""

        return self._html

    @property
    async def current_url(self) -> str:
        """現在のURLを返す。"""

        return self._current_url

    async def execute_script(self, script: str, element: object | None = None) -> dict[str, Any]:
        """document.title取得用の値を返す。"""

        return {"result": {"result": {"value": self._title}}}

    async def close(self) -> None:
        """クローズ呼び出しを無視。"""

    async def _emit_network_response(self) -> None:
        # カスタムイベントが指定されている場合はそれを発火
        if self._custom_network_events is not None:
            for event in self._custom_network_events:
                for callback in list(self._callbacks.values()):
                    await callback(event)
            return

        # リダイレクトをシミュレートする場合、301→200の順でイベント発火
        if self.simulate_redirect:
            redirect_event = {
                "params": {
                    "response": {"status": 301},
                    "type": "Document",
                }
            }
            for callback in list(self._callbacks.values()):
                await callback(redirect_event)

        # 最終ページのイベント
        event = {
            "params": {
                "response": {"status": self._status_code},
                "type": "Document",
            }
        }
        for callback in list(self._callbacks.values()):
            await callback(event)


class _FakeChrome:
    """FetcherServiceのbrowser_factory差し替え用スタブ。"""

    def __init__(self, tab: _FakeTab) -> None:
        self._tab = tab

    async def __aenter__(self) -> _FakeChrome:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        return False

    async def start(self) -> Tab:
        return cast(Tab, self._tab)

    def new_tab(self) -> Tab:
        return cast(Tab, self._tab)


def _build_service(tab: _FakeTab) -> FetcherService:
    settings = Settings()
    def factory() -> BrowserProtocol:
        return cast(BrowserProtocol, _FakeChrome(tab))

    return FetcherService(settings=settings, browser_factory=factory)


@pytest.mark.asyncio
async def test_fetch_success() -> None:
    # docs:
    # - 目的: 正常系でHTMLやメタ情報が期待通り返ることを確認する
    # - 検証観点: ステータスコード・タイトル・最終URL・リセット処理の実行
    tab = _FakeTab(
        html="<html><body>ok</body></html>",
        final_url="https://example.com/final",
        status_code=200,
        title="Example Title",
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": None,
                "timeout": 5.0,
            }
        )
        response = await service.fetch(request)
    finally:
        await service.shutdown()

    assert response.html == "<html><body>ok</body></html>"
    assert response.status_code == 200
    assert response.title == "Example Title"
    assert str(response.final_url) == "https://example.com/final"
    assert tab.reset_calls >= 1
    assert response.timestamp.tzinfo is not None


@pytest.mark.asyncio
async def test_fetch_selector_timeout() -> None:
    # docs:
    # - 目的: セレクタ待機失敗時にSelectorTimeoutErrorへ変換されること
    # - 検証観点: WaitElementTimeoutの伝播とタブリセットの実行
    tab = _FakeTab(
        html="<html></html>",
        final_url="https://example.com",
        status_code=200,
        selector_should_fail=True,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": "#content",
                "timeout": 2.0,
            }
        )
        with pytest.raises(SelectorTimeoutError):
            await service.fetch(request)
    finally:
        await service.shutdown()

    assert tab.reset_calls >= 1


@pytest.mark.asyncio
async def test_fetch_navigation_timeout() -> None:
    # docs:
    # - 目的: ページ遷移がタイムアウトした場合にNavigationTimeoutErrorが送出されること
    # - 検証観点: PageLoadTimeoutが正しくラップされるか
    tab = _FakeTab(
        html="<html></html>",
        final_url="https://example.com",
        status_code=504,
        raise_on_go_to=True,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": None,
                "timeout": 1.0,
            }
        )
        with pytest.raises(NavigationTimeoutError):
            await service.fetch(request)
    finally:
        await service.shutdown()


@pytest.mark.asyncio
async def test_fetch_with_redirect() -> None:
    # docs:
    # - 目的: HTTPリダイレクト時に最終ページのステータスコードを返すこと
    # - 検証観点: 301→200のリダイレクトで200が返ることを確認
    tab = _FakeTab(
        html="<html><body>redirected</body></html>",
        final_url="https://example.com/new",
        status_code=200,
        title="New Page",
    )
    # リダイレクトをシミュレート: 301→200の順でイベント発火
    tab.simulate_redirect = True
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com/old",
                "wait_for_selector": None,
                "timeout": 5.0,
            }
        )
        response = await service.fetch(request)
    finally:
        await service.shutdown()

    # 最終ページのステータスコード（200）が返ることを確認
    assert response.status_code == 200
    assert response.html == "<html><body>redirected</body></html>"
    assert str(response.final_url) == "https://example.com/new"
    assert response.title == "New Page"


@pytest.mark.asyncio
async def test_fetch_selector_timeout_uses_settings_default() -> None:
    # docs:
    # - 目的: payload.timeout未指定時に設定のselector_wait_timeoutが使われることを確認
    # - 検証観点: go_toはnavigation_timeout、queryはselector_wait_timeoutで呼ばれる
    tab = _FakeTab(
        html="<html></html>",
        final_url="https://example.com",
        status_code=200,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": "#content",
                "timeout": None,
            }
        )
        await service.fetch(request)
    finally:
        await service.shutdown()

    assert tab.last_go_to_timeout == 30  # navigation_timeoutのデフォルト値
    assert tab.last_query_timeout == 15  # selector_wait_timeoutのデフォルト値


@pytest.mark.asyncio
async def test_fetch_selector_timeout_respects_per_request_timeout() -> None:
    # docs:
    # - 目的: リクエスト個別のtimeoutがgo_to/query双方に反映されることを確認
    # - 検証観点: timeout=12.3指定時にceilされた値が利用される
    tab = _FakeTab(
        html="<html></html>",
        final_url="https://example.com",
        status_code=200,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": "#content",
                "timeout": 12.3,
            }
        )
        await service.fetch(request)
    finally:
        await service.shutdown()

    assert tab.last_go_to_timeout == 13
    assert tab.last_query_timeout == 13


@pytest.mark.asyncio
async def test_fetch_raises_when_not_started() -> None:
    # docs:
    # - 目的: startup未実行でfetchするとBrowserNotReadyErrorとなることを確認
    # - 検証観点: guard節の動作
    tab = _FakeTab(
        html="<html></html>",
        final_url="https://example.com",
    )
    service = _build_service(tab)

    request = FetchRequest.model_validate(
        {
            "url": "https://example.com",
            "wait_for_selector": None,
            "timeout": None,
        }
    )
    with pytest.raises(BrowserNotReadyError):
        await service.fetch(request)


@pytest.mark.asyncio
async def test_fetch_selector_not_found() -> None:
    # docs:
    # - 目的: ElementNotFoundが発生した場合にSelectorTimeoutErrorへ変換されること
    # - 検証観点: ElementNotFoundの伝播とタブリセットの実行
    tab = _FakeTab(
        html="<html></html>",
        final_url="https://example.com",
        status_code=200,
        selector_not_found=True,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": "#missing-element",
                "timeout": 2.0,
            }
        )
        with pytest.raises(SelectorTimeoutError, match="セレクタに一致する要素が見つかりません"):
            await service.fetch(request)
    finally:
        await service.shutdown()

    assert tab.reset_calls >= 1


@pytest.mark.asyncio
async def test_fetch_filters_non_document_network_events() -> None:
    # docs:
    # - 目的: Document以外のリソース種別のネットワークイベントが無視されること
    # - 検証観点: type="Image"や"Stylesheet"等がフィルタされ、Documentのみが処理される
    custom_events = [
        # CSSファイルのイベント(無視されるべき)
        {
            "params": {
                "response": {"status": 200},
                "type": "Stylesheet",
            }
        },
        # 画像のイベント(無視されるべき)
        {
            "params": {
                "response": {"status": 200},
                "type": "Image",
            }
        },
        # XHRのイベント(無視されるべき)
        {
            "params": {
                "response": {"status": 200},
                "type": "XHR",
            }
        },
        # Documentイベント(処理されるべき)
        {
            "params": {
                "response": {"status": 201},
                "type": "Document",
            }
        },
    ]
    tab = _FakeTab(
        html="<html><body>filtered</body></html>",
        final_url="https://example.com",
        status_code=201,
        custom_network_events=custom_events,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": None,
                "timeout": 5.0,
            }
        )
        response = await service.fetch(request)
    finally:
        await service.shutdown()

    # Documentイベントのステータスコード(201)が取得されること
    assert response.status_code == 201


@pytest.mark.asyncio
async def test_fetch_handles_malformed_network_events() -> None:
    # docs:
    # - 目的: 不正な形式のネットワークイベントが安全に無視されること
    # - 検証観点: params欠落、response欠落、type不正等の防御コードの動作
    custom_events = [
        # params欠落(無視されるべき)
        {"invalid": "event"},
        # params.response欠落(無視されるべき)
        {
            "params": {
                "type": "Document",
            }
        },
        # params.typeが文字列でない(無視されるべき)
        {
            "params": {
                "response": {"status": 400},
                "type": 12345,
            }
        },
        # 正常なイベント
        {
            "params": {
                "response": {"status": 202},
                "type": "Document",
            }
        },
    ]
    tab = _FakeTab(
        html="<html><body>safe</body></html>",
        final_url="https://example.com",
        status_code=202,
        custom_network_events=custom_events,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com",
                "wait_for_selector": None,
                "timeout": 5.0,
            }
        )
        response = await service.fetch(request)
    finally:
        await service.shutdown()

    # 正常なイベントのステータスコードが取得されること
    assert response.status_code == 202


@pytest.mark.asyncio
async def test_fetch_redirect_updates_future_correctly() -> None:
    # docs:
    # - 目的: リダイレクト時にfutureが複数回更新され、最終ステータスが取得されること
    # - 検証観点: 301→302→200のような多段リダイレクトで最終値(200)が返る
    custom_events = [
        # 最初のリダイレクト
        {
            "params": {
                "response": {"status": 301},
                "type": "Document",
            }
        },
        # 2回目のリダイレクト
        {
            "params": {
                "response": {"status": 302},
                "type": "Document",
            }
        },
        # 最終ページ
        {
            "params": {
                "response": {"status": 200},
                "type": "Document",
            }
        },
    ]
    tab = _FakeTab(
        html="<html><body>final page</body></html>",
        final_url="https://example.com/final",
        status_code=200,
        custom_network_events=custom_events,
    )
    service = _build_service(tab)
    await service.startup()
    try:
        request = FetchRequest.model_validate(
            {
                "url": "https://example.com/start",
                "wait_for_selector": None,
                "timeout": 5.0,
            }
        )
        response = await service.fetch(request)
    finally:
        await service.shutdown()

    # 最終ページのステータスコード(200)が返ること
    assert response.status_code == 200
    assert response.html == "<html><body>final page</body></html>"
