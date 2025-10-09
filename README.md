# datadoggo v3 scraper

汎用的に利用できるbot対策考慮済みのスクレイピングAPIサーバーです。FastAPIとpydollを用いてブラウザ操作を行い、HTMLとメタ情報を返します。

## 主なエンドポイント

- `POST /scrape`  
  指定URLをChromeヘッドレスで取得します。必要に応じてCSS/XPathセレクタの表示待機とタイムアウト秒数を指定できます。
- `GET /health`  
  コンテナやオーケストレーション用のヘルスチェック。

## 環境構築

- ローカル環境での起動:
  ```bash
  uv sync
  uv run uvicorn scraper_api.main:app --reload
  ```
  - デフォルトでChromiumをヘッドレス起動します。必要なら `SCRAPER_HEADLESS=false` を環境に設定してください。
  - 同時スクレイピング数は `SCRAPER_MAX_CONCURRENCY` で調整可能です。

- コンテナ起動:
  ```bash
  docker compose up --build
  ```
  DockerfileにはChromiumや必要ライブラリが含まれるため、ホスト側の追加セットアップは不要です。
  - `docker-compose.yml` では `SCRAPER_CHROME_EXECUTABLE_PATH=/usr/bin/chromium` を指定しており、コンテナ内のChromiumバイナリを明示しています。別ベースイメージを使う場合は適宜パスを変更してください。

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
curl -s -X POST http://localhost:8000/scrape \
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
- `timeout` はページロードおよび待機の上限秒数です。未指定の場合は設定値 (`SCRAPER_NAVIGATION_TIMEOUT`) が利用されます。
- レスポンスの `html` は取得したDOM全体、`elapsed_ms` は処理時間(ミリ秒)を示します。

## テスト

```bash
uv run ruff check
uv run pyright
uv run pytest
```

警告やエラーはすべて解消してから成果物とすることを推奨します。
