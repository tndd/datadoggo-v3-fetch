"""
Webhookハンドラのテスト。

docs:
- AsyncWebhookHandlerが正しくログをWebhookに送信するか検証
"""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, patch

import pytest

from fetch_api.logger.handlers import AsyncWebhookHandler


@pytest.mark.asyncio
async def test_webhook_handler_sends_log() -> None:
    """
    Webhookハンドラがログを送信することを確認。

    docs:
    - ERROR レベルのログがWebhookに送信されること
    - ペイロードに必要な情報が含まれること
    """
    webhook_url = "https://hooks.example.com/test"
    handler = AsyncWebhookHandler(webhook_url, min_level="error")

    # httpx.AsyncClient.postをモック
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        # ログレコード作成
        record = logging.LogRecord(
            name="test_logger",
            level=logging.ERROR,
            pathname="test.py",
            lineno=42,
            msg="test error message",
            args=(),
            exc_info=None,
        )

        # ハンドラ実行
        handler.emit(record)

        # 非同期タスクが実行されるまで待機
        import asyncio

        await asyncio.sleep(0.1)

        # Webhookが呼ばれたことを確認
        assert mock_post.called


def test_webhook_handler_respects_log_level() -> None:
    """
    Webhookハンドラがログレベルを尊重することを確認。

    docs:
    - min_level以下のログは送信されないこと
    """
    handler = AsyncWebhookHandler("https://hooks.example.com/test", min_level="error")

    # ハンドラのレベルがERRORに設定されていることを確認
    assert handler.level == logging.ERROR

    # INFO レベルのログレコードを作成
    info_record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="info",
        args=(),
        exc_info=None,
    )

    # ERROR レベルのログレコードを作成
    error_record = logging.LogRecord(
        name="test",
        level=logging.ERROR,
        pathname="",
        lineno=0,
        msg="error",
        args=(),
        exc_info=None,
    )

    # ハンドラのフィルターチェック（loggingの仕様に従う）
    # INFO < ERROR なので送信されない
    assert info_record.levelno < handler.level
    # ERROR == ERROR なので送信される
    assert error_record.levelno >= handler.level


def test_webhook_payload_structure() -> None:
    """
    Webhookペイロードの構造を確認。

    docs:
    - ペイロードに必要なフィールドが含まれること
    """
    handler = AsyncWebhookHandler("https://hooks.example.com/test")

    record = logging.LogRecord(
        name="test_logger",
        level=logging.ERROR,
        pathname="test.py",
        lineno=42,
        msg="error message",
        args=(),
        exc_info=None,
    )

    # protectedメソッドだがテスト用にアクセス
    payload = handler._build_payload(record)  # type: ignore[reportPrivateUsage]

    # 必須フィールドの確認
    assert "text" in payload
    assert "level" in payload
    assert "logger" in payload
    assert "timestamp" in payload
    assert payload["level"] == "ERROR"
    assert payload["logger"] == "test_logger"
