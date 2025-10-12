# datadoggo v3 fetch

汎用的に利用できるbot対策考慮済みのスクレイピングAPIサーバーです。FastAPIとpydollを用いてブラウザ操作を行い、HTMLとメタ情報を返します。

## 主なエンドポイント

- `POST /fetch`  
  指定URLをChromeヘッドレスで取得します。必要に応じてCSS/XPathセレクタの表示待機とタイムアウト秒数を指定できます。
- `GET /health`  
  コンテナやオーケストレーション用のヘルスチェック。

## 環境構築

- ローカル環境での起動:
  ```bash
  uv sync
  uv run uvicorn fetch_api.main:app --reload
  ```
  - デフォルトでChromiumをヘッドレス起動します。必要なら `FETCHER_HEADLESS=false` を環境に設定してください。
  - 同時スクレイピング数は `FETCHER_MAX_CONCURRENCY` で調整可能です。

- コンテナ起動:
  ```bash
  docker compose up --build
  ```
  DockerfileにはChromiumや必要ライブラリが含まれるため、ホスト側の追加セットアップは不要です。
  - `docker-compose.yml` では `FETCHER_CHROME_EXECUTABLE_PATH=/usr/bin/chromium` を指定しており、コンテナ内のChromiumバイナリを明示しています。別ベースイメージを使う場合は適宜パスを変更してください。

## エンドポイント使用例

### 1. ヘルスチェック
```bash
curl -s http://localhost:8000/health | jq
```
レスポンス例:
```json
{
  "status": "ok"
}
```

### 2. スクレイピングAPI
```bash
curl -s -X POST http://localhost:8000/fetch \
  -H "Content-Type: application/json" \
  -d '{
        "url": "https://example.com",
        "wait_for_selector": "article",
        "timeout": 15
      }' | jq
```

レスポンス例（抜粋）:
```json
{
  "html": "<!DOCTYPE html>...",
  "status_code": 200,
  "title": "Example Domain",
  "final_url": "https://example.com/",
  "elapsed_ms": 2387.1,
  "timestamp": "2025-10-09T08:20:33.123456Z"
}
```
- `wait_for_selector` は指定したCSSセレクタが描画されるまで待機します。不要であれば省略できます。
- `timeout` はページロードおよび待機の上限秒数です。未指定の場合は設定値 (`FETCHER_NAVIGATION_TIMEOUT`) が利用されます。
- レスポンスの `html` は取得したDOM全体、`elapsed_ms` は処理時間(ミリ秒)を示します。

## ログとWebhook通知

本アプリケーションはstructlogによる構造化ログを出力します。環境変数でログレベルやフォーマットを制御できます。

### ログ設定

```bash
# ログレベル（debug/info/warning/error、デフォルト: info）
export FETCHER_LOG_LEVEL=info

# ログ出力フォーマット（json/text、デフォルト: json）
export FETCHER_LOG_FORMAT=json

# ログファイルパス（未設定なら標準出力のみ）
export FETCHER_LOG_FILE_PATH=/var/log/fetch_api.log
```

### Webhook通知設定

ERROR/WARNINGレベルのログをSlack/Discord/Teams等に通知できます。

```bash
# Webhook URLリスト（JSON配列形式）
export FETCHER_WEBHOOK_URLS='["https://hooks.slack.com/services/YOUR/WEBHOOK/URL"]'

# Webhookに送信する最小ログレベル（デフォルト: error）
export FETCHER_WEBHOOK_MIN_LEVEL=error

# Webhook送信タイムアウト秒数（デフォルト: 5.0）
export FETCHER_WEBHOOK_TIMEOUT=5.0
```

**Slack通知の例:**
```bash
export FETCHER_WEBHOOK_URLS='["https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXX"]'
export FETCHER_WEBHOOK_MIN_LEVEL=error
uv run uvicorn fetch_api.main:app --reload
```

**複数サービスへの同時通知:**
```bash
export FETCHER_WEBHOOK_URLS='["https://hooks.slack.com/...", "https://discord.com/api/webhooks/..."]'
```

### ログ出力例

**JSON形式:**
```json
{
  "message": "fetch_completed",
  "url": "https://example.com",
  "status_code": 200,
  "elapsed_ms": 1234.56,
  "request_id": "uuid-xxxx-xxxx",
  "timestamp": "2025-10-10T15:00:00.123456Z",
  "level": "info",
  "logger": "fetch_api.fetcher"
}
```

**テキスト形式:**
```
2025-10-10 15:00:00 [info     ] fetch_completed url=https://example.com status_code=200 elapsed_ms=1234.56
```

## テスト

```bash
uv run ruff check
uv run pyright
uv run pytest
```

警告やエラーはすべて解消してから成果物とすることを推奨します。
