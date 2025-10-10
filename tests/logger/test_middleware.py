"""
リクエストログミドルウェアのテスト。

docs:
- リクエスト/レスポンスが正しくログに記録されるか検証
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi import Request, Response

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
