# AGENTS.md

本ドキュメントは、`u_URLblock` リポジトリにおける AI エージェント共通のプロジェクト地図・絶対制約・実装規約を定義します。編集前に必ず本ファイルおよび `docs/` 配下の仕様・設計判断を確認してください。

---

## 1. Project Core（地図と絶対制約）

### プロジェクト概要・種別
- **種別**: `standard`（Windows 10/11 向け自己完結型ポータブル Python デスクトップ常駐アプリ）
- **目的**: Google Chrome / Microsoft Edge / Mozilla Firefox のアクティブ URL をリアルタイム監視し、ホワイトリスト通過・即時ブロック・ドメイン別日次時間制限および許可時間帯（Allowed Windows）制御を行うセルフコントロール／ペアレンタルコントロール基盤。
- **外部 API 利用**: なし（完全ローカル完結。初回環境構築時の公式 Python / pip 取得のみ）。

### ディレクトリ構成
```text
u_URLblock/
 ├─ AGENTS.md               # AIエージェント向けプロジェクト地図・実装規約（本ファイル）
 ├─ setup.bat               # 初回ポータブル環境構築バッチ（config初期化＋build_portable.ps1起動）
 ├─ run.vbs                 # 日常起動用 VBScript サイレントランチャー（既存ワーカー一括停止＋再起動）
 ├─ README.md               # 英語版マニュアル（国際標準ルート）
 ├─ README.ja.md            # 日本語版マニュアル
 ├─ README.zh-CN.md         # 簡体字中国語版マニュアル
 ├─ docs/                   # 記憶・検証ドキュメント群
 │   ├─ SPEC.md             # 実装済み機能・プロセス構成・データ仕様（事実ベース正本）
 │   ├─ DECISIONS.md        # 設計判断ログ・Non-Goals（実装しない方針）・技術的負債バックログ
 │   └─ VERIFY.md           # 変更後のシークレット検査・スモークテスト手順
 ├─ bin/                    # [Git除外・自動生成] Embeddable Python 隔離実行環境＆偽装ワーカー .exe 群
 ├─ authenticated_users_kakikomi_true/ # [Git除外・自動生成] 標準ユーザー書き込み許可ランタイム領域（暗号化ログ・IPC）
 └─ core/                   # アプリケーション本体ロジック（本番運用時は標準ユーザー読み取り専用）
     ├─ .flake8             # Flake8 静的解析設定
     ├─ requirements.txt    # pip 依存パッケージ定義
     ├─ build_portable.ps1  # ポータブル Python 環境＆偽装プロセス自動構築スクリプト
     ├─ tkinter_files.zip   # Embeddable Python 向け Tkinter / Tcl/Tk 補完アーカイブ
     ├─ config.json         # [Git除外] ルール設定データ（GUI設定エディタから自動管理）
     ├─ main.pyw            # GUI エントリポイント（AudioDG_helper.exe として稼働）
     ├─ monitor.pyw         # マルチブラウザ URL 監視・時間計測・タブ遮断エンジン（SpoolerSub_helper.exe）
     ├─ url_extractor.py    # ブラウザ URL 抽出・タイトル推測・ドメイン境界一致モジュール
     ├─ watcher.pyw         # サブプロセス死活監視ワーカー（FontHost_worker.exe）
     ├─ system_guard.pyw    # Mutex マスターシステムガード（WinLogonAssist.exe）
     ├─ settings_editor.pyw # ルール編集用 CustomTkinter GUI（保存時オンデマンド UAC 昇格対応）
     ├─ ui.py               # 常駐オーバーレイ「Time Keeper」画面クラス（OverlayApp）
     ├─ data_manager.py     # 設定読み書き・UAC保存・フォルダロック・暗号化利用時間管理（UsageManager）
     └─ win_utils.py        # Win32 API プロセス列挙・Mutex 確認・バックオフ再起動ユーティリティ
```

### 詳細ドキュメント参照先
- **機能・データ仕様**: `docs/SPEC.md`
- **設計判断・Non-Goals・負債バックログ**: `docs/DECISIONS.md`
- **検証・スモークテスト手順**: `docs/VERIFY.md`

### 絶対制約（厳守事項）
1. **シークレット・個人パスのハードコード厳禁**:
   - API キー・トークン・パスワード、およびローカル PC 固有の個人名入り絶対パスをソースコード・`AGENTS.md`・`docs/`・`README*` に一切記載しない。
2. **NTFS 権限境界（書き込み先制限）の厳守**:
   - 本番運用（管理者／標準ユーザーの 2 アカウント分離）では、アプリルートおよび `core/` は標準ユーザーに対して **読み取りと実行（RX）のみ** に制限され、`authenticated_users_kakikomi_true/` のみに書き込み権限（M）が付与される。
   - 常駐プロセスから `core/` やルート直下へログ・一時ファイル・`__pycache__` を出力するコードを絶対に実装しないこと（ランタイム出力はすべて `WRITABLE_DIR` = `authenticated_users_kakikomi_true/` に集約し、`core/config.json` 更新は `data_manager.save_config()` の UAC 昇格フォールバックを通すこと）。
3. **Non-Goals の再実装禁止**:
   - `docs/DECISIONS.md` に記録された「実装しない方針（Non-Goals）」を承認なく実装しない。
4. **公開クリーン構成の維持**:
   - リポジトリ内に `.agents/` フォルダや個人環境依存のフック設定ファイルを生成しない。

---

## 2. Coding & UI Conventions（現行コード基準の実装規約）

### 命名規則
- **ファイル名**: `snake_case` を使用する。コンソール非表示で直接プロセス起動されるエントリポイントは `.pyw`、他ファイルから import される共有モジュールは `.py` とする。
- **クラス名**: `PascalCase`（例: `OverlayApp`, `SettingsEditor`, `URLMonitor`, `UsageManager`, `FolderLocker`）。
- **関数・メソッド・変数名**: `snake_case`（クラス内部専用の補助メソッドは `_extract_url`, `_xor_crypt` のように先頭 `_` を付与）。
- **定数・設定 JSON キー**: `UPPER_SNAKE_CASE`（例: `WHITE_LIST`, `TIME_LIMITS`, `BLOCK_LIST`, `BASE_DIR`, `ROOT_DIR`, `WRITABLE_DIR`, `TARGETS`, `MUTEX_MAP`）。
- **名前付き Mutex と偽装プロセス名**:
  - `URLBlocker_<Role>_Mutex_<Ver>` および 4 種の偽装実行ファイル名（`AudioDG_helper.exe`, `SpoolerSub_helper.exe`, `FontHost_worker.exe`, `WinLogonAssist.exe`）は `run.vbs` / `core/build_portable.ps1` / `core/main.pyw` / `core/watcher.pyw` / `core/system_guard.pyw` / `core/win_utils.py` 間で相互参照されているため、単独ファイルだけで名称変更しないこと。
- **型ヒント・Docstring**:
  - 現行多数派（`data_manager.py`, `main.pyw`, `ui.py`, `win_utils.py`, `system_guard.pyw`, `watcher.pyw`）に合わせ、新規・改修関数には `typing` 型ヒントと簡潔な docstring を付与する。
  - *現行の外れ値メモ*: `core/settings_editor.pyw` は型ヒント・docstring 未適用。また許可リストの内部 JSON キーは `WHITE_LIST` だが、ユーザー向け GUI タブ名は `"Allow List"` で統一されている。

### 状態管理の正本
- **ルール設定の正本**: `core/config.json`
  - 読み書きは必ず `core/data_manager.py` の `load_config()` / `save_config()` を使用する。
  - 設定変更後のプロセス間同期はファイルの更新日時（`os.path.getmtime`）監視によるホットリロード方式とする。
- **日次利用時間の正本**: `authenticated_users_kakikomi_true/usage_log.json`
  - `UsageManager` が `filelock.FileLock` で排他制御し、zlib 圧縮＋巡回 XOR＋Base64＋SHA-256/MD5 二重署名を検証・保存する。署名不一致・ファイル欠損・ロックタイムアウト時にペナルティ値（`999999` 秒）へ遷移する改ざん防止仕様を壊さないこと。
- **監視ステータスの正本（IPC）**: `authenticated_users_kakikomi_true/status.txt`
  - `monitor.pyw` が書き込み、`ui.py` が 200ms 周期で読み取ってステータスバー表示を更新する。

### UI トーン基準
- **テーマ・スケーリング**: `CustomTkinter` の `"Dark"` モード＋`"blue"` カラーテーマを標準とし、Windows 高 DPI 環境での滲みを防ぐため `SetProcessDpiAwareness(2)` を維持する。
- **配色トークン（現行パレット）**:
  - プライマリアクセント／通常稼働ステータス: `#1f538d`（ホバー `#3b73b5`）
  - カード背景／ボーダー: `#2b2b2b` ／ `#444444`（または `gray25`）
  - ブロック・時間切れ・エラー警告（赤）: `#ff4a4a`（削除ボタン `#a83232`、ホバー `#802626`）
  - カウント中・残り時間 20% 未満警告（橙）: `#e6a23c`
  - ホワイトリスト許可表示（緑）: `#4caf50`（ステータスバー）／ `#198754`（リスト文字）
- **フォント**:
  - 見出し・日本語 UI ラベル: `"Meiryo UI"`
  - カウントダウンタイマー（`MM:SS`）・ドメイン一覧項目: `"Consolas"`
  - *現行の外れ値メモ*: `core/settings_editor.pyw` はフォントファミリ未指定のデフォルト `CTkFont` を使用。

### ファイル分割閾値・静的解析基準
- **行数目安**: 1 ファイル **300行目安**。機能追加により 300 行を大きく超える場合は責務ごとのモジュール分割を検討する（*現行の外れ値メモ*: `core/ui.py` が約 326 行で 300 行をわずかに超過）。
- **Flake8 準拠**: `core/.flake8`（`max-line-length = 150`, `ignore = E501,F841,W293`）を基準とし、GC 回避のために保持する Mutex や `FolderLocker` 変数には `# noqa: F841` を明記する。
