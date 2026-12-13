# Tailscale のアクセス制御 (ACL)

tailnet のポリシーファイル (ACL) の正本は `policy.hujson` に置き、開発 PC から `tailscale-policy` で Tailscale に反映する。管理画面へのログインは要らない。

- `policy.hujson`: tailnet のポリシーファイル。どの端末からミニ PC のどのポートへ届くかと、その試験 (`tests`) を書く
- `tailscale-policy`: ポリシーファイルの取得・検査・反映を行うスクリプト。検査と反映は Tailscale 公式の `gitops-pusher` に任せる
- `test_tailscale_policy.py`: `tailscale-policy` の試験。実行は `python3 -m unittest deploy/tailscale/test_tailscale_policy.py`

## 決まり

- ACL を直すときは `policy.hujson` を直してコミットし、`tailscale-policy apply` で反映する。管理画面の Access controls では直さない。管理画面で直した分は、次の `apply` で上書きされる。
- 管理画面で直してしまったときは、`tailscale-policy pull` で取得し直してコミットする。`test` と `apply` は、最後に取得・反映した後に管理画面で直された分があると警告を出す。

## 使い方

開発 PC の、このリポジトリの作業コピーで実行する。

```sh
deploy/tailscale/tailscale-policy test    # 書式と tests を Tailscale に検査させる。反映はしない
deploy/tailscale/tailscale-policy apply   # 検査を通ったら反映する
deploy/tailscale/tailscale-policy pull    # 管理画面の今の内容を policy.hujson に保存する
```

- `test` と `apply` は、Tailscale の側にある内容と `policy.hujson` が同じなら何もしない。
- `tests` のどれかが通らないと、`test` も `apply` も通らなかった試験を表示して終了コード 1 で終わり、反映はしない。
- 最後に取得・反映した内容の記録は `~/.local/state/pda-tailscale/version-cache.json` に置く。

## 認証

OAuth クライアントで認証する。シークレットに期限は無く、取り消すまで使える。

- 作った場所: 管理画面の Settings → Trust credentials (`https://console.tailscale.com/admin/settings/trust-credentials`)
- 権限 (スコープ): Policy file を Write、Devices の Core を Read、Devices の Posture attributes を Write。タグは付けない
- 保存先: macOS のキーチェーンの項目 `pda-tailscale-oauth`。アカウント名がクライアント ID、パスワードがシークレット
- 環境変数 `TS_OAUTH_ID` と `TS_OAUTH_SECRET` があれば、キーチェーンより優先する

作り直すときは、Trust credentials で同じ権限の OAuth クライアントを作り、`Credential created` の画面を閉じる前に、古い項目を消してから新しい項目を登録する。シークレットは対話で入力し、コマンドの文字列に残さない。

```sh
security delete-generic-password -s pda-tailscale-oauth
read "id?クライアントID: " && security add-generic-password -s pda-tailscale-oauth -a "$id" -w
```

## 新しい環境に入れる

```sh
go install tailscale.com/cmd/gitops-pusher@latest
```

`tailscale-policy` は `PATH` か `~/go/bin` から `gitops-pusher` を探す。認証は上の「認証」の節のとおりキーチェーンに登録する。
