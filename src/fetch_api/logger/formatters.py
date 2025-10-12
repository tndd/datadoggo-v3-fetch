"""structlog用のカスタムフォーマッター。"""

from __future__ import annotations

import logging

import structlog
from structlog.types import EventDict, WrappedLogger


def add_logger_name(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    """ロガー名をevent_dictに追加する。"""
    if isinstance(logger, logging.Logger):
        event_dict["logger"] = logger.name
    return event_dict


def add_timestamp(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    """ISO8601形式のタイムスタンプを追加する。"""
    # structlog.processors.TimeStamper を使用
    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)
    return timestamper(logger, method_name, event_dict)


def rename_event_key(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    """'event'キーを'message'にリネームする。"""
    if "event" in event_dict:
        event_dict["message"] = event_dict.pop("event")
    return event_dict
