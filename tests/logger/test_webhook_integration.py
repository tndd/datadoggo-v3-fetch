"""
Webhook統合テスト。

docs:
- Webhookハンドラが実際にHTTP POSTを送信することを検証
- configure_loggingでWebhookが正しく設定されることを検証
"""

from __future__ import annotations

import httpx
import pytest
import respx

from fetch_api.logger import configure_logging, get_logger


@pytest.mark.asyncio
@respx.mock
async def test_webhook_sends_actual_http_request() -> None:
    """
    Webhookハンドラが実際にHTTP POSTリクエストを送信することを確認。

    docs:
    - respxでHTTPリクエストをモック
    - 実際にログを出力してWebhookが呼ばれることを確認
    """
    webhook_url = "https://hooks.example.com/test-webhook"

    # HTTPリクエストをモック
    mock_route = respx.post(webhook_url).mock(return_value=httpx.Response(200))

    # Webhook付きでロギング設定
    configure_logging(
        log_level="error",
        log_format="json",
        webhook_urls=[webhook_url],
        webhook_min_level="error",
        webhook_timeout=5.0,
    )

    # ロガー取得
    logger = get_logger("test_webhook_integration")

    # ERRORログを出力
    logger.error("test_error_message", test_key="test_value")

    # 非同期タスクが実行されるまで待機
    import asyncio

    await asyncio.sleep(0.2)

    # HTTP POSTが呼ばれたことを確認
    assert mock_route.called
    assert mock_route.call_count == 1

    # リクエストの内容を検証
    request = mock_route.calls[0].request  # type: ignore[reportUnknownVariableType]
    assert request.method == "POST"  # type: ignore[reportUnknownMemberType]
    content_type = request.headers.get("content-type", "")  # type: ignore[reportUnknownMemberType]
    assert "application/json" in content_type


@pytest.mark.asyncio
@respx.mock
async def test_webhook_respects_log_level_in_integration() -> None:
    """
    統合環境でWebhookがログレベルを尊重することを確認。

    docs:
    - min_level=error設定で、INFOログは送信されないこと
    - ERRORログは送信されること
    """
    webhook_url = "https://hooks.example.com/test-level"
    mock_route = respx.post(webhook_url).mock(return_value=httpx.Response(200))

    configure_logging(
        log_level="debug",  # 全レベルのログを記録
        log_format="json",
        webhook_urls=[webhook_url],
        webhook_min_level="error",  # ERRORのみWebhookに送信
        webhook_timeout=5.0,
    )

    logger = get_logger("test_level_integration")

    # INFOログを出力（Webhookには送信されない）
    logger.info("info_message")

    # WARNINGログを出力（Webhookには送信されない）
    logger.warning("warning_message")

    # ERRORログを出力（Webhookに送信される）
    logger.error("error_message")

    # 非同期タスクが実行されるまで待機
    import asyncio

    await asyncio.sleep(0.2)

    # ERRORログのみ送信されることを確認
    assert mock_route.call_count == 1


@pytest.mark.asyncio
@respx.mock
async def test_webhook_failure_does_not_break_app() -> None:
    """
    Webhook送信失敗時にアプリケーションが停止しないことを確認。

    docs:
    - Webhookエンドポイントがエラーを返してもアプリは継続
    - ログ記録自体は正常に動作
    """
    webhook_url = "https://hooks.example.com/failing-webhook"

    # 500エラーを返すモック
    respx.post(webhook_url).mock(return_value=httpx.Response(500))

    configure_logging(
        log_level="error",
        log_format="json",
        webhook_urls=[webhook_url],
        webhook_min_level="error",
    )

    logger = get_logger("test_failure")

    # エラーログを出力（Webhook送信は失敗するが例外は発生しない）
    try:
        logger.error("error_that_fails_webhook")
    except Exception as exc:
        pytest.fail(f"Webhook failure should not raise exception: {exc}")

    # アプリは正常に動作し続ける
    import asyncio

    await asyncio.sleep(0.2)
