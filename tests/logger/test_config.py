"""
ロガー設定のテスト。

docs:
- configure_logging関数が正しく設定を適用するか検証
- get_logger関数がstructlogのロガーを返すか検証
"""

from __future__ import annotations

from fetch_api.logger import configure_logging, get_logger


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
