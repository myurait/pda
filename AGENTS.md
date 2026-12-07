# AGENTS.md

このリポジトリを開いた AI エージェントに向けた案内。

## スクラップの記事の本文を読む

オーナーのスクラップ (後で読む記事の URL のリスト) の記事の本文は、次のコマンドで取得する。X の投稿は長い投稿も全文を、X 記事を貼った投稿は記事の題と本文も返す。ほかのページは Markdown にした本文を返す。

```sh
python3 deploy/todo-scrap/todo-scrap-receiver --body <URL>
```

取得の手順 (どの窓口に何を問い合わせ、応答のどこが本文か) は `deploy/todo-scrap/README.md` の「本文の取得」にある。todo-scrap の MCP サーバーにつないでいるなら、道具 `read_scrap_body` でも同じ本文を取得できる。
