# datadoggo-v3
rssを元にニュースを取得する。
データの取得には、bot対策を回避するため`pydoll`を使用する。

# テーブル定義

## queue

HTTPリクエストの進捗管理テーブル。

| name        | type        | description                                        |
| ----------- | ----------- | -------------------------------------------------- |
| id          | text, PK    | URLのhash                                          |
| url         | text        | 記事のURL                                          |
| status_code | int?        | HTTPステータスコード                               |
| created_at  | timestamptz | レコードの生成日時(UTC), rssのpub_dateはここに入る |
| updated_at  | timestamptz | レコードの最終更新日時(UTC)                        |
| description | text?       | 記事の説明。記事のタイトルや注釈など               |
| group       | text        | グループ名。どこの情報源からやってきたのかを表す   |

## article_data

記事を保存する。

圧縮形式はBrotli。

| name               | type        | description      |
| ------------------ | ----------- | ---------------- |
| queue_id           | uuid, PK    | queueに紐付くidi |
| created_at         | timestamptz | 作成日時         |
| updated_at         | timestamptz | 更新日時         |
| content_compressed | bytea       | 圧縮されたhtml   |

## rss_source

これはテーブルではなくyaml形式で表現される。理由は編集をしやすくするため。

実質的にgroupとnameの複合キー。繰り返すがこれはあえてテーブルとして表現してるだけだぞ。

| name  | type     | description |
| ----- | -------- | ----------- |
| group | text, PK | グループ名  |
| name  | text, PK | rssの名前   |
| url   | text     | rssのurl    |

# ドメインモデル

## Article

`queue`に`aticle_data`をjoinしたもの。
無駄な絡むは省き、joinに成功したものだけを残す。

| name        | type       | description                    |
| ----------- | ---------- | ------------------------------ |
| id          | text(PK)   | URLのhash                      |
| url         | text       | 記事のURL                      |
| content     | text       | 記事の内容                     |
| group       | text       | グループ名                     |
| created_at  | timestampz | レコードの生成日時(UTC)        |
| updated_at  | timestampz | レコードの最終更新日時(UTC)    |
| description | text?      | 説明。記事のタイトルや注釈など |