"""アプリ全体で共有する設定定義。"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """環境変数をもとにFastAPIアプリの挙動を制御する設定。"""

    model_config = SettingsConfigDict(
        env_prefix="FETCHER_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    headless: bool = Field(
        default=True,
        description="Chromiumをヘッドレスで起動するか",
    )
    navigation_timeout: float = Field(
        default=30.0,
        ge=1.0,
        le=180.0,
        description="ページ遷移時のタイムアウト秒数",
    )
    selector_wait_timeout: float = Field(
        default=15.0,
        ge=1.0,
        le=180.0,
        description="セレクタ待機のデフォルト秒数",
    )
    max_concurrency: int = Field(
        default=2,
        ge=1,
        le=6,
        description="同時フェッチ処理数の上限",
    )
    user_agent: str | None = Field(
        default=None,
        description="ブラウザに設定するカスタムUser-Agent",
    )
    chrome_executable_path: str | None = Field(
        default=None,
        description="Chromium実行ファイルのパス。未設定ならpydollの自動検出に任せる",
    )
    devtools: bool = Field(
        default=False,
        description="デバッグ用にDevToolsプロトコルを開いたままにするか",
    )
    launch_args: tuple[str, ...] = Field(
        default=(
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--no-sandbox",
        ),
        description="Chromium起動時に追加する引数",
    )
    proxy_url: str | None = Field(
        default=None,
        description="CDPで利用するプロキシ(例: http://user:pass@proxy:8080)",
    )
    log_level: Literal["debug", "info", "warning", "error"] = Field(
        default="info",
        description="ログ出力の最小レベル",
    )
    log_format: Literal["json", "text"] = Field(
        default="json",
        description="ログ出力フォーマット(json/text)",
    )
    log_file_path: str | None = Field(
        default=None,
        description="ログファイルパス。未設定なら標準出力のみ",
    )
    webhook_urls: list[str] = Field(
        default=[],
        description="ログ送信先のWebhook URLリスト（Slack/Discord/Teams等）",
    )
    webhook_min_level: Literal["debug", "info", "warning", "error"] = Field(
        default="error",
        description="Webhookに送信する最小ログレベル",
    )
    webhook_timeout: float = Field(
        default=5.0,
        ge=1.0,
        le=30.0,
        description="Webhook送信時のタイムアウト秒数",
    )


@lru_cache
def get_settings() -> Settings:
    """Settingsのシングルトン取得。"""

    return Settings()
