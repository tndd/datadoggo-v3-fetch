"""
ロガー設定のテスト。

docs:
- configure_logging関数が正しく設定を適用するか検証
- get_logger関数がstructlogのロガーを返すか検証
"""

from __future__ import annotations

import logging
from pathlib import Path

from fetch_api.logger import configure_logging, get_logger
from fetch_api.logger.handlers import AsyncWebhookHandler


def test_configure_logging_json_format() -> None:
    """
    JSON形式でのロギング設定が正しく行われることを確認。

    docs:
    - log_format="json"を指定した場合、設定が適用されること
    - ロガーが取得できること
    """
    configure_logging(log_level="debug", log_format="json")

    # structlogが設定されていることを確認
    logger = get_logger("test")
    # BoundLoggerLazyProxyも含めて確認
    assert logger is not None


def test_configure_logging_text_format() -> None:
    """
    テキスト形式でのロギング設定が正しく行われることを確認。

    docs:
    - log_format="text"を指定した場合、設定が適用されること
    """
    configure_logging(log_level="info", log_format="text")

    logger = get_logger("test_text")
    assert logger is not None


def test_get_logger_returns_logger() -> None:
    """
    get_logger関数がロガーを返すことを確認。

    docs:
    - 名前を指定してロガーを取得できること
    """
    configure_logging(log_level="info", log_format="json")

    logger = get_logger(__name__)
    assert logger is not None
    # ログメソッドが使用可能であることを確認
    assert hasattr(logger, "info")
    assert hasattr(logger, "error")


def test_configure_logging_is_idempotent(tmp_path: Path) -> None:
    """
    configure_loggingを複数回呼び出してもWebhook/Fileハンドラが重複しないことを確認。

    docs:
    - 同一設定で2回呼んでもハンドラ数が増えないこと
    - FileHandlerはFETCHER側で管理される属性を持つこと
    """
    log_file = tmp_path / "app.log"
    webhook = "https://hooks.example.com/test"

    configure_logging(
        log_level="error",
        log_format="json",
        log_file_path=str(log_file),
        webhook_urls=[webhook],
        webhook_min_level="error",
    )
    configure_logging(
        log_level="error",
        log_format="json",
        log_file_path=str(log_file),
        webhook_urls=[webhook],
        webhook_min_level="error",
    )

    root_handlers = logging.getLogger().handlers
    async_handlers = [h for h in root_handlers if isinstance(h, AsyncWebhookHandler)]
    managed_file_handlers = [
        h for h in root_handlers if getattr(h, "_fetcher_managed_file", False)
    ]

    assert len(async_handlers) == 1
    assert len(managed_file_handlers) == 1
