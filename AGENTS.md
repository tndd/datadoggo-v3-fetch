# AGENTS

- 2025-10-09: プロジェクト初期セットアップ（pyproject.toml、uv.lock、.gitignoreを追加）
- 2025-10-09: フェッチAPI実装（config・models・scraper・mainを追加）
- 2025-10-09: テスト群と補助ユーティリティを追加（scraper_service/scrape_endpointテストを整備）
- 2025-10-09: READMEにAPI利用手順と具体的なリクエスト・レスポンス例を追記
- 2025-10-09: Dockerfileで依存同期前に必要ファイル（design.md / src）をコピーするよう修正
- 2025-10-09: docker-composeにChromiumパスを指定し、READMEに補足を追記
- 2025-10-10: structlogを使用した構造化ロギング機能を実装
  - logger/モジュール追加（config.py, formatters.py, middleware.py）
  - JSON/テキスト形式でのログ出力に対応
  - リクエストIDトラッキング機能を持つFastAPIミドルウェア追加
  - config.pyにlog_level, log_format, log_file_path設定を追加
  - fetcher.py, main.pyにロガーを統合（起動/終了、フェッチ処理、エラーログ）
  - 将来的なSlack通知実装に向けた基盤を構築
