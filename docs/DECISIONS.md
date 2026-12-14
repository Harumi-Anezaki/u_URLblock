# 設計判断ログ・Non-Goals・負債バックログ（DECISIONS.md）

本ドキュメントは、`u_URLblock` のアーキテクチャ上の設計判断（ADR）、意図的に実装しない方針（Non-Goals）、および段階的に解消すべき技術的負債バックログを管理します。

---

## 1. 設計判断ログ（Architectural Decisions）

### ADR-001: Embeddable Python による完全ポータブル隔離構成
- **背景**: エンドユーザーの PC に Python 本体やグローバル環境変数（PATH）、レジストリ変更を要求せず、フォルダ配置だけで動作・完全削除できる商用ポータブル性が求められた。
- **判断**: `bin/` 配下に Windows Embeddable Python を構築し、Embeddable 版に同梱されない Tkinter 一式を `core/tkinter_files.zip` から展開する方式を採用した。

### ADR-002: Windows 2 アカウント分離＋NTFS 権限境界（`authenticated_users_kakikomi_true`）とオンデマンド UAC 保存
- **背景**: 単一アカウント上のソフト制限だけではユーザー自身がプロセス終了や設定書き換えを行えてしまう一方、常時システム保護フォルダだけに置くと標準ユーザー権限で日々の利用時間ログを更新できない。
- **判断**:
  1. 本番運用では「100 桁パスワード等で封印した Administrators」と「日常利用の Standard User」を分離し、アプリ全体は標準ユーザー `RX`（読み取り・実行のみ）、ランタイム領域 `authenticated_users_kakikomi_true/` のみ `M`（書き込み可）とする NTFS 権限モデルを採用した。
  2. 設定変更（`core/config.json` 保存）時のみ `PermissionError` を検知し、`ShellExecuteW("runas")` で一時ファイルからの UAC 昇格コピーを実行する設計とした。

### ADR-003: 偽装ワーカー 4 プロセス相互監視と `run.vbs` 一括停止・バックオフ制御
- **背景**: 誤終了や単発のプロセス強制終了から自動復帰する自己修復性が必要だが、通常の再起動時にウォッチドッグ同士が復活し合う競合や、異常時の無限再起動ループを防ぐ必要があった。
- **判断**:
  - `pythonw.exe` を複製した 4 種の実行ファイル（`WinLogonAssist`, `AudioDG_helper`, `SpoolerSub_helper`, `FontHost_worker`）と名前付き Mutex による相互監視を採用。
  - `run.vbs` 起動時は WMI で対象 PID を一括収集して単一の `taskkill /F` で同時終了させてから再起動する方式とした。
  - 10 秒間に 3 回起動試行が続いた場合は 30 秒間待機するバックオフ制御を導入した。

### ADR-004: `usage_log.json` の難読化・二重署名とペナルティ初期化
- **背景**: `authenticated_users_kakikomi_true/` は標準ユーザーに書き込み権限を開放するため、テキストエディタでの秒数リセットやファイル削除による制限回避を防ぐ必要があった。
- **判断**: `usage_log.json` に zlib 圧縮・巡回 XOR・Base64・SHA-256/MD5 二重署名を適用し、ファイルの削除・破損・署名不一致を検知した場合は当日使用時間を `999999` 秒（即時 `Time Up`）にするペナルティ仕様を採用した。
- **セキュリティ境界の前提メモ**: 署名用ソルト（`secret_key1`, `secret_key2`）は `core/data_manager.py` 内に固定文字列として保持されているため、ソースコード閲覧者を相手に暗号学的秘匿性を保証するものではなく、日常利用時の衝動的なファイル編集・削除を無効化する改ざん抑止機構として位置づける。

### ADR-005: バイトコードキャッシュ（`__pycache__`）生成の抑止
- **背景**: `core/` が NTFS で読み取り専用に制限される環境において、`core/__pycache__` への書き込み試行やキャッシュ不整合を回避する必要がある。
- **判断**: `run.vbs` で `PYTHONDONTWRITEBYTECODE=1` を指定し、`monitor.pyw` でも `sys.dont_write_bytecode = True` を設定してバイトコード出力を抑止する方針とした。

### ADR-006: 裏デスクトップ（Cloaked Window）監視の撤去と再設計余地の保持
- **背景**: 過去に仮想デスクトップ上のウィンドウ検知（`win_utils.is_window_cloaked` / `pyvda`）を試行したが、意図通りに動作せず誤検知や判定上の課題が生じた（Git コミット履歴 `7536b35` 参照）。
- **判断**: 旧実装（`is_window_cloaked` / `pyvda`）は一旦コードベースから撤去し、`IsWindowVisible` とブラウザクラス名・タイトルによる可視ウィンドウ監視を現行基準とする。ただし裏デスクトップ対策自体は Non-Goal（永久廃止）とはせず、将来別アプローチで再設計する余地を残す。

---

## 2. Non-Goals（意図的に実装しない機能・方針）

### 確定済みの Non-Goals
- **システム汚染を伴うインストーラ化・レジストリ変更**: Windows レジストリへの自動起動登録やシステム PATH の書き換えは行わない（自動常駐は OS 標準のタスクスケジューラ登録で実現する）。
- **ブラウザ拡張機能・HTTPS プロキシ（MITM 証明書）方式**: ブラウザごとの拡張導入やローカルプロキシ証明書インストールに依存する通信傍受は行わず、OS レベルの Windows UI Automation とウィンドウ制御のみで完結させる。
- **外部クラウド同期・リモート管理サーバー・外部 API 連携**: 初回環境構築（`setup.bat`）での公式 Python / pip 取得を除き、日常稼働は **完全オフライン（ローカル完結）** を厳守する。外部通信機能を勝手に追加しない。
- **macOS / Linux へのクロスプラットフォーム展開**: Win32 API・Windows UI Automation・NTFS 権限制御／UAC 統合を前提とした **Windows 専用アプリ** として固定し、他 OS 対応のための抽象化や分岐は行わない。

### Non-Goal としない将来検討スコープ（拡張・再設計の余地あり）
※以下の項目は現時点では未実装または旧実装撤去済みだが、禁止事項（Non-Goals）ではなく将来の拡張・再設計対象として許容する：
- **対応ブラウザの拡張**: 現行は Chrome / Edge / Firefox の 3 ブラウザを対象としているが、将来的に Brave / Vivaldi / Opera 等の他ブラウザへ監視対象を拡張してよい。
- **仮想デスクトップ（裏デスクトップ）検知の再設計**: 旧 `is_window_cloaked` / `pyvda` 方式は動作不良のため撤去済みだが、将来安定動作する別方式で再設計・再導入する余地を残す。

---

## 3. 技術的負債・リファクタリングバックログ（Phase 4 抽出・実施状況）

### 完了済み項目（`cleanup_and_split` にて実施）
- [x] **Git 追跡中の不要テスト・ログ残骸の削除**: `test1.py` および `core/@AutomationLog.txt` を削除。
- [x] **プロセス監視・バックオフ再起動ロジックの重複解消**: `core/system_guard.pyw` に重複実装されていたプロセス列挙・Mutex確認・バックオフ再起動を `core/win_utils.py` の `ensure_processes_running()` へ一本化。
- [x] **未使用依存・未使用コード・残骸変数の削除**: `core/requirements.txt` の `pyvda`（`comtypes` は `uiautomation` 必須依存のため維持）、`core/win_utils.py` の `is_window_cloaked()`・`DWMWA_CLOAKED`・不要 `print`、`core/monitor.pyw` の `_is_limited()`・未使用 import、`core/ui.py` の未使用 import、`core/watcher.pyw` の二重代入、`run.vbs` の `strCacheDir` を整理。
- [x] **300 行超ファイル（`core/monitor.pyw`）の責務分割と型ヒント補完**: URL 抽出・タイトル推測・ドメイン境界一致を `core/url_extractor.py` へ分離し、`monitor.pyw` に型ヒント・docstring を補完（`core/ui.py` 約 326 行は単一クラス完結のため現状維持）。

### 残存・任意項目（将来の検討バックログ）
1. **旧 README パス誘導ファイルの整理判断（任意）**:
   - ルート 3 言語 README（`README.md`, `README.ja.md`, `README.zh-CN.md`）定着後、外部からの旧リンク互換が不要になった段階で `docs/README_ja.md` / `docs/README_zh.md`（現在リダイレクト案内のみ記載）を削除する。
2. **ポータブル Python バージョン表記の整合確認（任意）**:
   - `core/build_portable.ps1` の指定バージョン（Python 3.11.9）とローカル検証環境の `bin/` 状態（`*.old` ファイル等の残骸）をクリーン再構築で検証する。
3. **`core/settings_editor.pyw` の型ヒント・フォント統一（任意）**:
   - `core/settings_editor.pyw` に `typing` 型ヒントと docstring を補完し、フォント指定を `ui.py`（`Meiryo UI` / `Consolas`）と揃える。
