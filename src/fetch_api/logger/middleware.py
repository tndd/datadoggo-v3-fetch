"""FastAPIリクエストログ用のミドルウェア。"""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = structlog.get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """リクエスト/レスポンスをログに記録するミドルウェア。"""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """リクエスト処理の前後でログを出力する。"""
        # リクエストIDを生成してコンテキストに保存
        request_id = str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        # リクエスト情報をログ出力
        start_time = time.perf_counter()
        logger.info(
            "request_started",
            method=request.method,
            path=request.url.path,
            client_host=request.client.host if request.client else None,
        )

        try:
            # リクエスト処理
            response = await call_next(request)

            # レスポンス情報をログ出力
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.info(
                "request_completed",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                elapsed_ms=round(elapsed_ms, 2),
            )

            return response

        except Exception as exc:
            # エラー時もログを出力
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.error(
                "request_failed",
                method=request.method,
                path=request.url.path,
                elapsed_ms=round(elapsed_ms, 2),
                error_type=type(exc).__name__,
                error_message=str(exc),
                exc_info=exc,
            )
            raise

        finally:
            # 必ずコンテキストをクリア（次のリクエストへの混入を防ぐ）
            structlog.contextvars.clear_contextvars()
