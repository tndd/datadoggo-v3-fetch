"""カスタムログハンドラの実装。"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx


class AsyncWebhookHandler(logging.Handler):
    """
    非同期でWebhookにログを送信するハンドラ。

    Slack/Discord/Teams等、JSON Webhookを受け付ける任意のサービスに対応。
    """

    def __init__(
        self,
        webhook_url: str,
        *,
        min_level: str = "error",
        timeout: float = 5.0,
    ) -> None:
        """
        Args:
            webhook_url: Webhook送信先URL
            min_level: 送信する最小ログレベル（debug/info/warning/error）
            timeout: HTTP送信タイムアウト秒数
        """
        super().__init__()
        self.webhook_url = webhook_url
        self.timeout = timeout
        self.setLevel(getattr(logging, min_level.upper()))

    def emit(self, record: logging.LogRecord) -> None:
        """
        ログレコードをWebhookに送信する。

        docs:
        - 非同期で送信するため、メインスレッドをブロックしない
        - 送信失敗してもアプリケーションには影響しない
        """
        try:
            # 非同期タスクとして送信を実行
            asyncio.create_task(self._send_webhook(record))
        except Exception:
            # 通知失敗してもアプリを止めない
            self.handleError(record)

    async def _send_webhook(self, record: logging.LogRecord) -> None:
        """Webhookに実際にHTTP POSTを送信する。"""
        try:
            payload = self._build_payload(record)
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                await client.post(
                    self.webhook_url,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                )
        except Exception:
            # 送信失敗を記録（無限ループ防止のため、このハンドラは除外）
            pass

    def _build_payload(self, record: logging.LogRecord) -> dict[str, Any]:
        """
        ログレコードからWebhook送信用のペイロードを構築する。

        docs:
        - Slack/Discord等で表示できる汎用的なフォーマット
        - 構造化ログの場合はコンテキスト情報も含める
        """
        # 基本情報
        payload: dict[str, Any] = {
            "text": self.format(record),
            "level": record.levelname,
            "logger": record.name,
            "timestamp": record.created,
        }

        # 構造化ログの追加情報を含める
        if hasattr(record, "msg") and isinstance(record.msg, str):
            payload["message"] = record.msg

        # 例外情報があれば追加
        if record.exc_info:
            import traceback

            payload["exception"] = "".join(
                traceback.format_exception(*record.exc_info)
            )

        # カスタム属性を追加
        for key, value in record.__dict__.items():
            if key not in [
                "name",
                "msg",
                "args",
                "created",
                "filename",
                "funcName",
                "levelname",
                "levelno",
                "lineno",
                "module",
                "msecs",
                "message",
                "pathname",
                "process",
                "processName",
                "relativeCreated",
                "thread",
                "threadName",
                "exc_info",
                "exc_text",
                "stack_info",
            ]:
                payload[key] = value

        return payload
