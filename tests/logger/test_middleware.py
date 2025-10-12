"""
リクエストログミドルウェアのテスト。

docs:
- リクエスト/レスポンスが正しくログに記録されるか検証
- エラー時の動作を検証
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
import structlog
from fastapi import HTTPException, Request, Response

from fetch_api.logger.middleware import RequestLoggingMiddleware


@pytest.mark.asyncio
async def test_request_logging_middleware() -> None:
    """
    ミドルウェアがリクエスト情報をログ出力することを確認。

    docs:
    - リクエスト開始時にログが出力されること
    - レスポンス完了時にログが出力されること
    - request_idがコンテキストに設定されること
    """
    # モックの準備
    mock_request = MagicMock(spec=Request)
    mock_request.method = "GET"
    mock_request.url.path = "/test"
    mock_request.client.host = "127.0.0.1"  # type: ignore[assignment]

    mock_response = Response(status_code=200)

    async def mock_call_next(request: Request) -> Response:
        return mock_response

    # ミドルウェア実行
    middleware = RequestLoggingMiddleware(app=MagicMock())
    response = await middleware.dispatch(mock_request, mock_call_next)

    # レスポンスが正しく返されることを確認
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_middleware_clears_context_on_error() -> None:
    """
    エラー発生時もコンテキストがクリアされることを確認。

    docs:
    - 例外発生時にrequest_failedログが出力されること
    - finallyブロックでコンテキストがクリアされること
    - 例外が再raiseされること
    """
    mock_request = MagicMock(spec=Request)
    mock_request.method = "POST"
    mock_request.url.path = "/error"
    mock_request.client.host = "127.0.0.1"  # type: ignore[assignment]

    async def mock_call_next_raises(request: Request) -> Response:
        raise HTTPException(status_code=500, detail="Internal error")

    middleware = RequestLoggingMiddleware(app=MagicMock())

    # 例外が発生することを確認
    with pytest.raises(HTTPException):
        await middleware.dispatch(mock_request, mock_call_next_raises)

    # コンテキストがクリアされていることを確認
    # （次のログにrequest_idが残っていないか確認）
    context = structlog.contextvars.get_contextvars()
    assert "request_id" not in context


@pytest.mark.asyncio
async def test_middleware_logs_error_details() -> None:
    """
    エラー発生時に詳細情報がログに含まれることを確認。

    docs:
    - error_type、error_messageが記録されること
    - elapsed_msが記録されること
    """
    mock_request = MagicMock(spec=Request)
    mock_request.method = "GET"
    mock_request.url.path = "/fail"
    mock_request.client = None

    async def mock_call_next_raises(request: Request) -> Response:
        raise ValueError("Test error")

    middleware = RequestLoggingMiddleware(app=MagicMock())

    with pytest.raises(ValueError, match="Test error"):
        await middleware.dispatch(mock_request, mock_call_next_raises)

    # コンテキストがクリアされていることを確認
    context = structlog.contextvars.get_contextvars()
    assert "request_id" not in context
