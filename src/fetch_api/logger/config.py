"""structlogのセットアップと設定。"""

from __future__ import annotations

import logging
import sys
from typing import Literal

import structlog

from .formatters import add_logger_name, add_timestamp, rename_event_key
from .handlers import AsyncWebhookHandler


def configure_logging(
    *,
    log_level: Literal["debug", "info", "warning", "error"] = "info",
    log_format: Literal["json", "text"] = "json",
    log_file_path: str | None = None,
    webhook_urls: list[str] | None = None,
    webhook_min_level: Literal["debug", "info", "warning", "error"] = "error",
    webhook_timeout: float = 5.0,
) -> None:
    """
    アプリケーション全体のロギングを設定する。

    Args:
        log_level: ログレベル(debug/info/warning/error)
        log_format: ログ出力フォーマット(json/text)
        log_file_path: ログファイルパス(未指定なら標準出力のみ)
        webhook_urls: Webhook送信先URLリスト
        webhook_min_level: Webhookに送信する最小ログレベル
        webhook_timeout: Webhook送信タイムアウト秒数
    """
    # 標準loggingのレベル設定
    numeric_level = getattr(logging, log_level.upper())
    logging.basicConfig(
        format="%(message)s",
        level=numeric_level,
        stream=sys.stdout,
    )
    root_logger = logging.getLogger()

    # 冪等性を担保するため、以前追加したハンドラをクリーンアップ
    for handler in list(root_logger.handlers):
        if isinstance(handler, AsyncWebhookHandler):
            root_logger.removeHandler(handler)
        elif getattr(handler, "_fetcher_managed_file", False):
            root_logger.removeHandler(handler)
            handler.close()

    # ファイルハンドラの追加
    if log_file_path:
        file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(logging.Formatter("%(message)s"))
        file_handler._fetcher_managed_file = True  # type: ignore[attr-defined]  # 再設定時の識別用フラグ
        root_logger.addHandler(file_handler)

    # Webhookハンドラの追加
    if webhook_urls:
        for webhook_url in webhook_urls:
            webhook_handler = AsyncWebhookHandler(
                webhook_url=webhook_url,
                min_level=webhook_min_level,
                timeout=webhook_timeout,
            )
            root_logger.addHandler(webhook_handler)

    # structlogのプロセッサチェーン構築
    processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        add_logger_name,
        add_timestamp,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
        rename_event_key,
    ]

    # フォーマット別のレンダラー追加
    if log_format == "json":
        processors.append(structlog.processors.JSONRenderer())
    else:
        processors.append(structlog.dev.ConsoleRenderer())

    # structlog設定
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # UvicornやFastAPIの標準loggingも制御
    for logger_name in ["uvicorn", "uvicorn.access", "uvicorn.error", "fastapi"]:
        logger = logging.getLogger(logger_name)
        logger.setLevel(numeric_level)
        logger.propagate = True


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """
    構造化ロガーを取得する。

    Args:
        name: ロガー名(通常は__name__を渡す)

    Returns:
        structlog.stdlib.BoundLogger: 構造化ロガーインスタンス
    """
    return structlog.get_logger(name)
