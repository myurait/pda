# ミニ PC の環境

- 更新: 2026-12-10 JST
- 種別: 実行環境の現状。v0.2 の Conductor、ログストア、実行器を置くホストの構成、接続方法、入っているもの。
- v0.1 の常駐、データ、コンテナは撤去した。v0.1 のコードは tag `v0.1-archive` にあり、ミニ PC にだけあったブランチは tag `v0.1-minipc/<ブランチ名>` にある。

## 1. 機械

- GMKtec M8。CPU は AMD Ryzen 5 PRO 6650H（12 スレッド）。OS から見えるメモリは 12 GiB、スワップは 4 GiB。SSD は 452 GB で、LVM の 1 ボリュームをルートに割り当てている。
- Ubuntu Server 26.04.1 LTS（カーネル 7.0）。2026-12-09 に 24.04.5 LTS から `do-release-upgrade` で上げた。Docker の apt の取得元は `/etc/apt/sources.list.d/docker.sources` で、26.04（resolute）向けにしてある。Docker Engine は 24.04 向けに作られた 29.10.1 で動いており、26.04 向けの同じバージョンへの入れ替えは次に `apt upgrade` を実行したときに入る。無線 LAN で接続し、LAN のアドレスは `192.168.0.59`。
- セキュリティ更新は unattended-upgrades が毎日自動で入れる。カーネルの更新は再起動するまで効かず、再起動が要るときは `/var/run/reboot-required` ができる。
- 利用者は `user`（UID 1000）。`docker` グループに入っている。sudo にはパスワードが要るので、root の権限が要る作業はオーナーが行う。
- ufw は無効。ホストの `0.0.0.0` で待ち受けるのは SSH（22）だけで、LAN から届くのはこれだけ。Compose の公開ポートは `127.0.0.1` に限っている。
- ユーザー単位の常駐はログアウト後も動く（linger 有効）。

## 2. 接続

### 2.1 開発 PC からの SSH

- 開発 PC は SSH の接続名 `agent-node` を持ち、tailnet のアドレス `100.69.167.33` の `user` へ鍵認証で入る。パスフレーズは要らない。ホスト鍵は LAN のアドレスの記録を使う（`HostKeyAlias 192.168.0.59`）。
- Tailscale が止まったときは、LAN の `192.168.0.59` へ入る接続名 `agent-node-lan` を使う。
- ミニ PC の sshd はパスワードでのログインを受け付けない（`/etc/ssh/sshd_config.d/10-pda-keys-only.conf`）。tailnet から来た接続は、sshd からは `127.0.0.1` からの接続に見える。
- 非ログインシェルの PATH には `~/.local/bin` が入らない。`ssh agent-node '<コマンド>'` で codex、claude、uv、node を使うときは、先に `export PATH="$HOME/.local/bin:$PATH"` を実行する。
- 開発 PC の Claude Code から `ssh agent-node` を実行するときは、サンドボックスの外で実行する。サンドボックスは `~/.ssh` を読めず、接続名を解決できない。

### 2.2 Tailscale

- 端末名は `pda-web`（`pda-web.tailaff53a.ts.net`）。公開範囲は tailnet の中だけ。
- ユーザー単位の常駐 `tailscale-pda.service` が、userspace networking で `tailscaled` を動かす。root の権限も TUN デバイスも使わない。本体は `~/.local/opt/tailscale-1.104.2/`、状態は `~/.local/share/tailscale-pda/`。
- 常駐の設定では、ユーザー名前空間を要する隔離の指定（`PrivateTmp`、`PrivateDevices`、`ProtectSystem`、`ProtectHome`、`ReadWritePaths`、`ProtectControlGroups`、`ProtectKernelModules`、`ProtectKernelTunables`）と `CapabilityBoundingSet=` をコメントにして外している。Ubuntu の AppArmor の制限（`kernel.apparmor_restrict_unprivileged_userns = 1`）の下では、ユーザー単位の systemd がこれらを適用できず、起動が `218/CAPABILITIES` で失敗するため。`NoNewPrivileges` などの名前空間を要しない指定は残している。
- CLI は `~/.local/bin/tailscale-pda`。常駐のソケットを指定して `tailscale` を呼ぶ。
- userspace networking の `tailscaled` は、tailnet から来た接続を `127.0.0.1` への接続としてミニ PC に渡す。`127.0.0.1` だけで待ち受けるもの（逆向きトンネルの 22037 など）にも tailnet から届くため、tailnet の規則で通す通信を次の 3 つに限っている。規則の正本は `deploy/tailscale/policy.hujson` で、IP で書いている。直し方と反映の仕方は `deploy/tailscale/README.md` にある。
  - 開発 PC から、ミニ PC の 22（SSH）、19114、18700、18800、18765
  - iPhone と Windows の PC から、ミニ PC の 19114、18700、18800、18765
  - Android XR の端末から、ミニ PC の 18765
- 19114 は T3 Code（`pda-t3code.service` の `127.0.0.1:18900`）に割り当てている。
- 個人の todo とスクラップ（`~/todo-scrap`）の画面を 18800 で、受け口と MCP の口を持つサーバーを 18700 で公開している。
- 公開設定（Serve）には v0.1 のサービスへの転送が残っている。転送先（`127.0.0.1` の 9120、9121、9122、18501〜18504）は撤去済みで、どの URL も応答しない。転送は `tailscale-pda serve` で変更する。

### 2.3 逆向きの SSH トンネル

ミニ PC から開発 PC の SSH へ入る経路。

- 開発 PC の LaunchAgent `com.pda.agent-node-reverse-ssh` が、ミニ PC の tailnet のアドレス `100.69.167.33` へ SSH で常時つなぎ、ミニ PC の `127.0.0.1:22037` を開発 PC の 22 番へ転送する。
- 開発 PC の sshd は、`127.0.0.1` と `::1` からの鍵認証だけを受け付ける（`/etc/ssh/sshd_config.d/000-pda-local-only.conf`）。LAN や tailnet から開発 PC の SSH には入れず、入口はこのトンネルだけ。
- ミニ PC から開発 PC へは `ssh -i ~/.ssh/id_ed25519_devpc -p 22037 fox4foofighter@127.0.0.1` で入る。
- 設定は `~/bootstrap-main-reverse-ssh.sh`（ミニ PC に置いてあり、開発 PC で実行するもの）が行う。このスクリプトが設定する内容は次のとおり。
  - 開発 PC の macOS のリモートログインを有効にする。
  - 開発 PC の authorized_keys に、ミニ PC の鍵を `127.0.0.1` からの接続に限り、ポート転送と端末の割り当てを禁じて登録する。
  - トンネル用の鍵を開発 PC に作り、ミニ PC の authorized_keys に、`127.0.0.1:22037` の待ち受けだけを許しコマンド実行を禁じて登録する。

## 3. 動いているもの

- システムのサービスは、Ubuntu Server の標準に Docker Engine と containerd を加えたもの。
- ユーザー単位の常駐は `tailscale-pda.service`、`claude-remote-control.service`、`todo-scrap-mcp.service`、`pda-pipeline.service`、`pda-t3code.service`（どれも自動起動が有効）。
- `pda-pipeline.service` は PDA のパイプライン（案 C の段階 1）の常駐で、`pda-t3code.service` はその画面になる T3 Code のサーバーである。T3 Code の本体とデータは `~/spike-t3code` にある。定義と手順は `deploy/pda-pipeline/`、設計は `docs/claude-unification/design-stage1.md` にある。
- 個人の todo とスクラップは、Git のリポジトリ（正本 `~/todo-scrap.git`、作業クローン `~/todo-scrap`）に Markdown で置く。画面は SilverBullet のコンテナ `todo-scrap-sb`、iPhone の共有シートから URL を受け取る受け口と、AI が読み書きするための MCP の口は 1 つのサーバー `todo-scrap-mcp.service`、編集を 5 分ごとにコミットするのはタイマー `todo-scrap-autocommit.timer`。PDA に付随する仕組みで、定義と手順は `deploy/todo-scrap/` にある。
- `claude-remote-control.service` は Claude Code の Remote Control の常駐で、claude.ai/code、モバイルアプリ、デスクトップアプリから環境 `mini-pc` を選ぶとミニ PC の `/home/user` でセッションが始まる。常駐の `HOME` は `~/.local/share/pda-agent-home` で、git と gh の設定はそこにある。個人契約の claude.ai のログインを使い、ログインの期限（ログインから約 29 日）が切れると止まる。
- 定期実行はユーザーのタイマー `claude-login-notify.timer` と `todo-scrap-autocommit.timer`。前者は毎日 10:30 に上のログインの期限を確かめ、残りが 3 日以下ならスマホへ ntfy で通知する。cron は使っていない。
- Remote Control の常駐とログインの期限の通知の定義、再ログインの手順は `deploy/claude-remote-control/` にある。
- コンテナは、SilverBullet の `todo-scrap-sb`（`--restart unless-stopped` で常駐）と v0.2 のもの。v0.2 のものは `~/pda/deploy/docker-compose.yaml` から立てる。Compose のプロジェクト名は `pda`（2026-09-23 に `pda-increment-2` から改めた）。
- 待ち受けるポートは次のとおり。22 以外は `127.0.0.1` だけで待ち受ける。
  - 22: SSH
  - 5000: Conductor UI（v0.2 の構成を立てているとき）
  - 5080: OpenObserve（同上）
  - 5081: 可視化の画面 `pda-view`（同上。認証なし）
  - 8080: Conductor API（同上）
  - 18700: todo とスクラップの受け口と MCP（`/mcp`）のサーバー（tailnet へは Serve の 18700 で公開）
  - 18800: todo とスクラップの画面 SilverBullet（tailnet へは Serve の 18800 で公開）
  - 18600: 音声認識サーバー（`~/.local/share/pda-asr`。常駐の設定は無く、再起動後は手で起動する。使っていた OpenClaw は撤去した）
  - 18900: T3 Code（`pda-t3code.service`。tailnet へは Serve の 19114 で公開）
  - 44105: Tailscale の通信
  - `127.0.0.1:22037`: 逆向きの SSH トンネル

## 4. 入っているツールと認証

- Docker Engine 29.9.2、Docker Compose v5.6.1。
- Codex CLI 0.172.0。`~/.local/bin/codex` は `~/.codex/packages/` への symlink。個人契約でログイン済み。使える認証は `~/.codex/auth.json`（2026-11-24 にログインし直した。`docs/claude-unification/spike-gate-models.md` の 5.1 節）で、PDA のパイプラインの判定はこの認証で Codex を呼ぶ。
  - サンドボックス (`-s read-only`) では、同梱の bubblewrap がサンドボックスを作れず、命令が `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` で動かない (`docs/claude-unification/spike-reply-gate.md` の 5.2 節)。
  - 混雑のときは、アカウント単位で数分呼び出しが止まることがある (`docs/claude-unification/rule-gates.md` の 6.10 節)。
- Claude Code CLI 2.1.293。`~/.local/bin/claude` は `~/.local/share/claude/versions/` への symlink。個人契約でログイン済みで、常駐の Remote Control が使う認証は `~/pda/secrets/claude/.credentials.json`（`CLAUDE_CONFIG_DIR=/home/user/pda/secrets/claude`）。
- OpenClaw は 2026-12-10 に常駐を止め、本体と作業場所（`~/v03`）を撤去した。
- GitHub CLI 2.102.0。本体は `~/.local/opt/gh-2.102.0/`、`~/.local/bin/gh` はその symlink。`~/.gitconfig` と Remote Control の `HOME` の `.gitconfig` は、GitHub への認証にこの gh を使う。
- v0.2 の実行器は、この 2 つの認証ファイルの複製を `~/pda/secrets/` に置いて使う。ホストの `~/.codex` と `~/.claude` はマウントしない。手順は `docs/runbook/increment-3.md` の 2〜3 節。
- uv 0.13.5（`~/.local/bin/uv`）と、uv が管理する Python 3.11.17（`~/.local/bin/python3.11`）。OS の `python3` は 3.14.4。todo-scrap のサーバーの環境は uv が管理する Python 3.12.15 で作っている。
- Node.js 24.22.1。nvm で入れたもので、`~/.local/bin/node`、`npm`、`npx` はその symlink。止めてある `beauty-passport-web.service` が直接指す 24.18.0 も nvm に残している。
- git 2.53.0。

## 5. ホームの置き方

- ホーム直下に置くのは次のものだけ。
  - PDA の中核: `~/pda`、`~/pda.git`
  - 常駐の本体とデータ: `~/todo-scrap`、`~/todo-scrap.git`、`~/spike-t3code`
  - 開発成果物の置き場: `~/dev`
  - OS が作るもの: `~/snap`（snapd が `lxd` のスナップのために作る利用者ごとのデータ）
  - 2.3 節の `~/bootstrap-main-reverse-ssh.sh`
- 開発成果物のリポジトリは `~/dev/<名前>` に置く。PDA のパイプラインは、案件の名前からリポジトリを探すときに `~/dev` を見る（`deploy/pda-pipeline/pda_pipeline/config.py` の `project_roots`）。
- 常駐が使う道具は `~/.local/bin` と `~/.local/opt`、常駐の状態とデータは `~/.local/share` に置く。
- 試しや検証の作業場所は、作業が終わったら片付ける。

## 6. v0.2 のリポジトリ

- `~/pda.git`: bare リポジトリ。開発 PC のリポジトリでは remote `minipc`（`ssh://agent-node/home/user/pda.git`）として登録している。
- `~/pda`: 作業クローン。origin は `~/pda.git`。`secrets/` と `deploy/.env` は Git の管理外で、このクローンにだけある。

## 7. 使うときの制約

- メモリは 12 GiB。全試験の並列実行のような重い処理は、直列で `nice` を付けて行う。メモリが尽きると SSH も含めてホスト全体が応答しなくなる。
- v0.2 の構成を立てる前に `free -h` で空きを確かめる（`docs/runbook/increment-3.md` の 1 節）。
