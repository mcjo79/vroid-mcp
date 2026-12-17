# VRoid Studio 用 MCP ブリッジ

[English](README.md) | [Français](README-fr.md) | **日本語** | [简体中文](README-zh.md)

VRoid Studio で開いているモデルを AI（Claude Code、Claude Desktop、DeepSeek Harness など）から読み取り・編集するローカル MCP ブリッジです。

このページは概要です。完全なドキュメントは英語の [README.md](README.md) にあります。

## 必要環境

- Windows 10 / 11 と VRoid Studio 2.16（Steam）
- **Python 3.12、numpy、Pillow を同梱**。Python のインストールも PATH の設定も不要です。
- BepInEx 6 IL2CPP（インストーラーが導入）
- 管理者権限は不要です。
- Linux では Steam Proton でも動作します（`docs/PROTON.md`、英語/フランス語）。VRoid と BepInEx は Proton のプレフィックス内、MCP サーバーは Linux ネイティブで動きます。Linux では `VRoidMcp-Linux-v<version>.tar.gz` を展開し `./install-linux.sh` を実行します。

## インストール

1. GitHub Releases から **`VRoidMcp-Setup-v<version>.exe`** を取得します。
2. **VRoid Studio と Claude Desktop を完全に終了**します（Claude Desktop はトレイから終了）。
3. インストーラーを実行します。日本語を含む 4 言語対応、管理者権限不要、コンソールなしです。
   - Claude Code / Claude Desktop、DeepSeek Harness、BepInEx の再インストールを選択できます。
   - VRoid Studio のフォルダーは Steam ライブラリから自動検出されます（見つからない場合は「参照」）。
4. VRoid Studio を起動します（BepInEx 初回起動は 1〜2 分余分にかかります）。
5. Claude Code / Claude Desktop / DeepSeek Harness を再起動し、`vroid_status` を呼びます。

インストーラーは BepInEx 6、プラグイン、MCP サーバー、Python 3.12、numpy、Pillow、既定のドキュメントを配置します。Windows の「設定 → アプリ」に登録され、アンインストーラーとスタートメニューのショートカットが作成されます。ログは `%TEMP%\VRoidMcp-install.log` にあります。

サイレントインストール:

```bat
VRoidMcp-Setup-v<version>.exe /S /GAMEDIR="<VRoid Studio フォルダー>" /NOCLAUDE /NODSH
```

アンインストール:

```bat
Uninstall-VRoidMcp.exe /S /REMOVEBEPINEX /REMOVECACHE
```

## 0.18 の新機能

- **Codex と Google Antigravity**：Windows / Linux のインストーラーが、検出された Codex（`$CODEX_HOME/config.toml`、既定 `~/.codex/config.toml`）と Antigravity（`~/.gemini/config/mcp_config.json`）に、同じローカル stdio サーバー（`vroid-mcjo79`）を登録するようになりました。ウィザードとコマンドラインに個別のオプトアウトがあり、既存の設定は保持され、アンインストールはインストーラーが書き込んだものだけを削除します。
- **テスト状況**：設定の編集と stdio ハンドシェイクは単体テストと CI の専用 `windows-registration` ジョブでカバーされています。**Windows ウィザードの完全なインストール／アンインストールと、Codex/Antigravity クライアント UI の実際のスモークテストは行っていません。**
- **63 ツール**。

## 0.17 の新機能

- **ファイルアクセスの制限**：ファイルを読み書きするすべてのコマンド（open、save-as、VRM 書き出し、レイヤー PNG、カスタムアイテム）は、許可フォルダー内のパスのみ受け付けます。既定は `~/Documents/VRoidMcp`、`out/`、`work/`。`config/allowed_roots.json` または環境変数 `VROID_ALLOWED_ROOTS`（OS のパス区切りで列挙、`*` で解除）で変更できます。相対パス・ネットワーク・デバイス・制御文字を含むパスは拒否されます（vroidstudio-mcp、MIT に着想）。
- **`vroid_set_params`**：同じカテゴリの 1〜64 件の変更を一度に適用。対象・重複・有限値・setter を適用前に検証し、変化しない値はスキップ。setter 実行中は VRoid の model updater を止めるため、リビルドは 1 回で済みます。非原子的で、失敗時は適用済みの先頭部分を返します。
- **`vroid_clear_slot`**：VRoid の Clear 項目と同じように衣装スロットを空にします（Outfit/Tops、Bottoms、Onepiece、InnerTop、Socks、Shoes...）。元に戻せます。
- **63 ツール**。ドキュメントを VRoid Studio 2.17.1 に合わせました。

## 0.16 の新機能

- **読みやすいプリセット名**：1,363 個の英語ラベル（例「White High Collar Top」「High Soft Blush」）を `config/preset_labels_en.json` に同梱し、プリセットキャッシュの自動ラベル（「Tops 001」）を置き換えます。手動アノテーションは優先されます。[brainrom/vroid-studio-mcp](https://github.com/brainrom/vroid-studio-mcp)（MIT）から取り込み。
- **数値ガード**：すべてのツール引数と HTTP ブリッジで NaN / Infinity を拒否（NaN は VRoid の再構築ループを止めることがあります）。
- **`vroid_probe`**：VRoid のメインスレッドのキューを通らずに応答する生存確認（VRM 書き出しや長いバッチ中でも応答、`alive`・`busy`・`pending`・`secondsSinceLastPump`）。
- **`vroid_frame`**：`body`・`face`・`head`・`upper`・`legs`・`feet` の領域を、`front`・`back`・`left`・`right`・`threequarter_left`・`threequarter_right` の角度で 1 回の呼び出しでカメラに収めます。
- **63 ツール**。

## 0.15 の新機能

- **髪の細部調整**：ブラシで描いた毛束の制御点の読み取り・移動、毛束の複製（オフセット付き）、グループ／毛束への共有ヘアマテリアル割り当て、ヘアボーングループの読み取り・設定（ボーン数、バネ根元率、硬さ、重力、コライダー半径）。63 ツール。
- `vroid_list_hair_groups` はブラシグループの `strandIds` を返すようになりました。

## 0.14 の新機能

- 衣装・アクセサリーの形状スライダー（スカートの細く/広く/短く/長く、袖、幅、丈、フードなど）を読み書きできるようになりました。`vroid_get_item_params` の `sliders`（0..100）で取得し、`vroid_set_blendshape` に `template:...` キーを渡して変更します（元に戻せます）。
- 53 ツール：新しい `vroid_get_item_params`。

## 0.13 の新機能

- Claude Code と DeepSeek Harness 向けの `vroid-studio` スキル（VRoid の話題のときだけ読み込まれる作業ガイド）。
- MCP プロンプト `start`・`character`・`export_vrm`（Claude Code では `/mcp__vroid__*` コマンド）。
- 英語のエージェントリファレンスを MCP リソース `vroid://agent/...` としてセクション単位で提供。

## 0.12 の新機能

- **Windows インストーラー（NSIS）**: `Installer.cmd` の代わりに、4 言語の標準ウィザード。管理者権限もコンソールも不要です。
- **Python 3.12 + numpy + Pillow を同梱**: ネットワークも `pip` も不要。0.11 の「Python 3.8+ を PATH に」という条件はなくなりました。
- **DeepSeek Harness コネクター**: Web / Desktop のすべてのプロファイルに `vroid` サーバーを登録します。
- **VRoid Studio 2.16 / Unity 6 の安定性**: セッション最初のエディター読み込みを最大 120 秒待機します。
- **プリセットキャッシュ保護**: VRoid がモデル選択画面にあるときやカスタム項目を読めないときに、既存のキャッシュを「削除済み」にしません。

## アシスタントでの使い方

インストール前に Claude Desktop を完全に終了してください（タスクトレイ → 終了）。起動中に追加した設定は終了時に上書きされることがあります。
インストール後、VRoid Studio を起動し、Claude Code / Claude Desktop / DeepSeek Harness を再起動して、「VRoid が応答するか確認して」のように日本語で依頼します。
アシスタントには、サーバーの指示、`vroid-studio` スキル（`~/.claude/skills` と `~/.dsh/skills`）、MCP リソース `vroid://agent/...`、プロンプト（`start`・`character`・`export_vrm`・`help`）が自動で提供されます。

## 主な機能（63 ツール）

- セクション／カテゴリ／パラメータの読み取りと編集
- テクスチャとレイヤーの書き出し・再読み込み・色変更
- 髪の色、手続き型ヘア、プリセットと共有キャッシュ
- カメラ、3D キャプチャ、表情プレビュー
- **VRM 書き出し**（VRM 1.0 / 0.x、透明メッシュ削除、ポリゴン・マテリアル・ボーン削減）
- VRoid を最小化したまま操作（バックグラウンド動作は常時有効）

## ドキュメント

- **エージェント向け英語リファレンス**: [AGENT_REFERENCE_EN.md](docs/AGENT_REFERENCE_EN.md) — 63 ツール、全セクション／カテゴリのパラメータ、身体寸法、表情の制限
- [MCP リファレンス](docs/REFERENCE.md)（フランス語）
- [テクスチャ編集](docs/TEXTURES.md)（フランス語）
- [Web サイト](https://mcjo79.github.io/vroid-mcp/ja/)
- `vroid_help topic=export lang=ja` で VRM 書き出しのヘルプ

## ライセンス

MIT。第三者通知は [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) を参照してください。
