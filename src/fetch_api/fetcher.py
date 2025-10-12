"""pydollを用いたフェッチ処理の実装。"""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Mapping
from contextlib import AsyncExitStack, suppress
from dataclasses import dataclass
from datetime import datetime, timezone
from types import TracebackType
from typing import Any, Protocol, cast

from pydoll.browser import Chrome
from pydoll.browser.options import ChromiumOptions
from pydoll.browser.tab import Tab
from pydoll.exceptions import ElementNotFound, PageLoadTimeout, WaitElementTimeout

from .config import Settings
from .logger import get_logger
from .models import FetchRequest, FetchResponse

logger = get_logger(__name__)


class FetcherError(RuntimeError):
    """フェッチャーで発生した想定内エラー。"""


class BrowserNotReadyError(FetcherError):
    """ブラウザが初期化されていない場合のエラー。"""


class NavigationTimeoutError(FetcherError):
    """ページ遷移でタイムアウトした場合のエラー。"""


class SelectorTimeoutError(FetcherError):
    """指定したセレクタが時間内に出現しなかった場合のエラー。"""


@dataclass(slots=True)
class _FetchResult:
    """内部処理で利用するフェッチ結果。"""

    html: str
    status_code: int
    title: str | None
    final_url: str
    elapsed_ms: float



class BrowserProtocol(Protocol):
    async def __aenter__(self) -> BrowserProtocol:
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        ...

    async def start(self) -> Tab:
        ...

    def new_tab(self) -> Tab:
        ...


BrowserFactory = Callable[[], BrowserProtocol]


class FetcherService:
    """FastAPIから呼び出されるフェッチサービス。"""

    def __init__(
        self,
        settings: Settings,
        *,
        browser_factory: BrowserFactory | None = None,
    ) -> None:
        self._settings = settings
        self._browser_factory: BrowserFactory = browser_factory or self._create_browser
        self._browser: BrowserProtocol | None = None
        self._initial_tab: Tab | None = None
        self._semaphore = asyncio.Semaphore(settings.max_concurrency)
        self._pool_lock = asyncio.Lock()
        self._tab_pool: list[Tab] = []
        self._started = False
        self._browser_lock = asyncio.Lock()
        self._exit_stack: AsyncExitStack | None = None

    async def startup(self) -> None:
        """アプリ起動時にブラウザを立ち上げる。"""

        async with self._browser_lock:
            if self._started:
                return

            logger.info("browser_startup_started")
            try:
                browser = self._browser_factory()
                exit_stack = AsyncExitStack()
                entered_browser = await exit_stack.enter_async_context(browser)
                self._browser = entered_browser
                self._exit_stack = exit_stack
                self._initial_tab = await self._browser.start()
                self._started = True
                logger.info("browser_startup_completed")
            except Exception as exc:
                logger.error("browser_startup_failed", exc_info=exc)
                raise

    async def shutdown(self) -> None:
        """アプリ終了時にブラウザとタブを片付ける。"""

        async with self._browser_lock:
            if not self._started:
                return

            logger.info("browser_shutdown_started")
            tabs_to_close: list[Tab] = []
            if self._initial_tab is not None:
                tabs_to_close.append(self._initial_tab)
                self._initial_tab = None

            tabs_to_close.extend(self._tab_pool)
            self._tab_pool.clear()

            for tab in tabs_to_close:
                with suppress(Exception):
                    await tab.close()

            if self._exit_stack is not None:
                with suppress(Exception):
                    await self._exit_stack.aclose()
                self._exit_stack = None
            self._browser = None

            self._started = False
            logger.info("browser_shutdown_completed")

    async def fetch(self, payload: FetchRequest) -> FetchResponse:
        """入力に従ってHTMLを取得し、Pydanticレスポンスへまとめる。"""

        if not self._started or self._browser is None:
            logger.error("fetch_failed_browser_not_ready", url=str(payload.url))
            raise BrowserNotReadyError("ブラウザインスタンスが初期化されていません。")

        navigation_timeout = float(payload.timeout or self._settings.navigation_timeout)
        selector_timeout = float(
            payload.timeout if payload.timeout is not None else self._settings.selector_wait_timeout
        )
        logger.info(
            "fetch_started",
            url=str(payload.url),
            timeout=navigation_timeout,
            wait_for_selector=payload.wait_for_selector,
        )

        async with self._semaphore:
            tab = await self._acquire_tab()
            try:
                raw_result = await self._collect_with_tab(
                    tab=tab,
                    payload=payload,
                    navigation_timeout=navigation_timeout,
                    selector_timeout=selector_timeout,
                )
            finally:
                await self._release_tab(tab)

        elapsed_ms = raw_result.elapsed_ms
        timestamp = datetime.now(tz=timezone.utc)
        logger.info(
            "fetch_completed",
            url=str(payload.url),
            status_code=raw_result.status_code,
            elapsed_ms=round(elapsed_ms, 2),
        )
        return FetchResponse.model_validate(
            {
                "html": raw_result.html,
                "status_code": raw_result.status_code,
                "title": raw_result.title,
                "final_url": raw_result.final_url,
                "elapsed_ms": elapsed_ms,
                "timestamp": timestamp,
            }
        )

    async def _collect_with_tab(
        self,
        *,
        tab: Tab,
        payload: FetchRequest,
        navigation_timeout: float,
        selector_timeout: float,
    ) -> _FetchResult:
        """タブを使って実際のフェッチ処理を行う。"""

        loop = asyncio.get_running_loop()
        start_time = time.perf_counter()
        response_future: asyncio.Future[int] = loop.create_future()
        callback_id: int | None = None
        await tab.enable_network_events()

        async def _network_listener(event: Mapping[str, object]) -> None:
            # docs:
            # リダイレクトチェーン中の全てのDocumentイベントを追跡し、
            # 最終的なステータスコードを取得するため、futureを常に更新する
            nonlocal response_future
            params_obj_raw = event.get("params")
            if not isinstance(params_obj_raw, Mapping):
                return
            params_obj = cast(Mapping[str, object], params_obj_raw)
            response_obj_raw = params_obj.get("response")
            if not isinstance(response_obj_raw, Mapping):
                return
            response_obj = cast(Mapping[str, object], response_obj_raw)
            resource_type = params_obj.get("type")
            if not isinstance(resource_type, str) or resource_type != "Document":
                return
            status_value_raw = response_obj.get("status")
            if isinstance(status_value_raw, (int, float)):
                # 最終ページのステータスを取得するため、既に解決済みでも上書きする
                if response_future.done():
                    # 既存のfutureは捨てて新しいものを作成
                    response_future = loop.create_future()
                response_future.set_result(int(status_value_raw))

        try:
            listener_callback = cast(
                Callable[[dict[str, object]], Awaitable[None]],
                _network_listener,
            )
            tab_with_untyped_api = cast(Any, tab)
            callback_id = await tab_with_untyped_api.on(
                "Network.responseReceived",
                cast(Any, listener_callback),
                temporary=False,
            )
            navigation_timeout_arg = max(1, int(math.ceil(navigation_timeout)))
            try:
                await tab.go_to(str(payload.url), timeout=navigation_timeout_arg)
            except PageLoadTimeout as exc:
                logger.warning(
                    "navigation_timeout",
                    url=str(payload.url),
                    timeout=navigation_timeout_arg,
                    exc_info=exc,
                )
                raise NavigationTimeoutError("ページロードがタイムアウトしました。") from exc

            if payload.wait_for_selector:
                selector = payload.wait_for_selector
                selector_timeout_arg = max(1, int(math.ceil(selector_timeout)))
                try:
                    await tab.query(
                        selector,
                        timeout=selector_timeout_arg,
                        find_all=False,
                        raise_exc=True,
                    )
                except WaitElementTimeout as exc:
                    logger.warning(
                        "selector_timeout",
                        url=str(payload.url),
                        selector=selector,
                        timeout=selector_timeout_arg,
                        exc_info=exc,
                    )
                    raise SelectorTimeoutError(
                        f"セレクタの出現を{selector_timeout_arg}秒待ちましたが見つかりません。"
                    ) from exc
                except ElementNotFound as exc:
                    logger.warning(
                        "selector_not_found",
                        url=str(payload.url),
                        selector=selector,
                        exc_info=exc,
                    )
                    raise SelectorTimeoutError(
                        "セレクタに一致する要素が見つかりません。"
                    ) from exc

            html = await tab.page_source
            final_url = await tab.current_url

            try:
                if response_future.done():
                    status_code = response_future.result()
                else:
                    status_code = await asyncio.wait_for(
                        response_future, timeout=max(1.0, navigation_timeout)
                    )
            except asyncio.TimeoutError:
                status_code = 0

            title_response = await tab.execute_script("return document.title || null;")
            title_value = _extract_js_value(title_response)
            title = title_value if isinstance(title_value, str) else None
            elapsed_ms = (time.perf_counter() - start_time) * 1000

            return _FetchResult(
                html=html,
                status_code=status_code or 0,
                title=title,
                final_url=final_url,
                elapsed_ms=elapsed_ms,
            )
        finally:
            if callback_id is not None:
                with suppress(Exception):
                    await tab.remove_callback(callback_id)
            with suppress(Exception):
                await tab.disable_network_events()

    async def _acquire_tab(self) -> Tab:
        """プールまたは新規作成でタブを確保する。"""

        async with self._pool_lock:
            if self._initial_tab is not None:
                tab = self._initial_tab
                self._initial_tab = None
                return tab
            if self._tab_pool:
                return self._tab_pool.pop()
            assert self._browser is not None  # mypy用
            return self._browser.new_tab()

    async def _release_tab(self, tab: Tab) -> None:
        """タブを初期状態に戻してプールする。"""

        try:
            await tab.go_to("about:blank", timeout=5)
        except Exception:
            with suppress(Exception):
                await tab.close()
            return

        async with self._pool_lock:
            self._tab_pool.append(tab)

    def _create_browser(self) -> BrowserProtocol:
        """設定に基づいてChromeインスタンスを生成する。"""

        options = ChromiumOptions()
        options.headless = self._settings.headless
        if self._settings.chrome_executable_path:
            options.binary_location = self._settings.chrome_executable_path
        for arg in self._settings.launch_args:
            options.add_argument(arg)
        if self._settings.user_agent:
            options.add_argument(f"--user-agent={self._settings.user_agent}")
        if self._settings.proxy_url:
            options.add_argument(f"--proxy-server={self._settings.proxy_url}")

        return cast(BrowserProtocol, Chrome(options=options))


def _extract_js_value(response: Mapping[str, object]) -> object | None:
    """Runtime.evaluateのレスポンスからvalueを取り出すヘルパー。"""

    result_field_raw = response.get("result")
    if not isinstance(result_field_raw, Mapping):
        return None
    result_field = cast(Mapping[str, object], result_field_raw)
    inner_raw = result_field.get("result")
    if not isinstance(inner_raw, Mapping):
        return None
    inner = cast(Mapping[str, object], inner_raw)
    return inner.get("value")
