# 実装仕様書（SPEC.md）

本ドキュメントは、現行ソースコードから事実ベースで抽出した `u_URLblock` の実装済み機能・プロセス構成・画面仕様・データ構造を定義します。

---

## 1. システム概要

`u_URLblock` は、Windows 環境で稼働する完全ポータブル型のブラウザ URL 監視・利用時間制限アプリケーションです。Embeddable Python による隔離ランタイム（`bin/`）と、互いに死活監視を行う 4 つのバックグラウンドプロセスによって自己修復型の常駐保護を提供します。

- **対応 OS**: Windows 10 / 11（64-bit）
- **監視対象ブラウザ**: Google Chrome、Microsoft Edge、Mozilla Firefox

---

## 2. 環境構築・起動・マルチプロセス仕様

### 初回セットアップ（`setup.bat` → `core/build_portable.ps1`）
1. `core/config.json` が未存在の場合、空の初期 JSON（`WHITE_LIST`, `TIME_LIMITS`, `BLOCK_LIST`）を生成する。
2. Windows Embeddable Python（スクリプト規定は `python-3.11.9-embed-amd64.zip`）を `bin/` に展開し、`core/tkinter_files.zip` を上書き展開して Tkinter / Tcl/Tk を補完する。
3. `python311._pth` の `import site` を有効化し、`get-pip.py` で `pip` を導入後、`core/requirements.txt` の依存パッケージを `bin/` 内にインストールする。
4. `bin/pythonw.exe` を複製し、以下の 4 種の偽装実行ファイルを生成する。

### サイレント起動（`run.vbs`）
1. WMI クエリにより、既存の 4 種の偽装プロセスおよびコマンドラインに `u_URLblock` を含む `python.exe` / `pythonw.exe` の PID を収集し、単一の `taskkill /F` で同時終了させる（相互復活の競合防止）。
2. Mutex 解放のため 1 秒待機した後、プロセス環境変数 `PYTHONDONTWRITEBYTECODE=1` を設定し、`bin\python.exe core\system_guard.pyw` を完全非表示（`vbHide`）で起動する。

### 4 プロセス相互監視（ウォッチドッグ）構成
| 実行ファイル名（`bin/`） | スクリプト（`core/`） | 名前付き Mutex | 主な責務・監視周期 |
| :--- | :--- | :--- | :--- |
| `WinLogonAssist.exe` | `system_guard.pyw` | `URLBlocker_Guard_Mutex_08` | マスターガード。0.2 秒周期で全ワーカーの稼働と Mutex を確認し、停止時に自動再起動する。 |
| `AudioDG_helper.exe` | `main.pyw` | `URLBlocker_Exe_Mutex_07` | High-DPI 有効化、`FolderLocker` 保持、`OverlayApp`（Time Keeper GUI）実行、および 0.5 秒周期の補助ウォッチドッグスレッドを実行する。 |
| `SpoolerSub_helper.exe` | `monitor.pyw` | `URLBlocker_Monitor_Mutex_07` | 1 秒周期でブラウザ URL の抽出・ルール判定・利用時間加算・タブ強制閉鎖・`status.txt` 更新を行う。 |
| `FontHost_worker.exe` | `watcher.pyw` | `URLBlocker_Watcher_Mutex_07` | サブウォッチドッグ。0.2 秒周期で他プロセスの死活監視と自動再起動を行う。 |

- **クラッシュループ防止（バックオフ制限）**: 同一プロセスが 10 秒以内に 3 回再起動された場合、30 秒間はそのプロセスの再起動試行を一時停止する。

---

## 3. URL 監視・マッチング・遮断仕様（`core/monitor.pyw` / `core/url_extractor.py`）

### 対象ウィンドウ検出とキャッシュ
- Win32 `EnumWindows` で可視ウィンドウ（`IsWindowVisible`）を走査し、ウィンドウタイトルに `Google Chrome` / `Microsoft Edge` / `Mozilla Firefox` / `Firefox`（ゼロ幅スペース除去後）を含み、かつウィンドウクラス名が `Chrome_WidgetWin_1` または `MozillaWindowClass` に一致する HWND を抽出する。
- `(hwnd, title)` のタプルをキーとして抽出 URL をメモリキャッシュし、同一タブ表示中の UIAutomation 呼び出し負荷を抑える。

### URL 抽出フォールバック順序（`core/url_extractor.py`: `extract_url` / `extract_url_from_title`）
1. **Firefox 系ウィンドウ**:
   - UIAutomation で `ComboBoxControl(AutomationId="urlbar-input", searchDepth=10)` の `ValuePattern` を取得。
   - 取得できない場合、`DocumentControl(searchDepth=10)` の値に `http://` / `https://` / `about:` が含まれていれば採用。
2. **Chrome / Edge 系ウィンドウ**:
   - UIAutomation で `EditControl(AccessKey="Ctrl+L")` → `Name="アドレスと検索バー"` → `Name="Address and search bar"` → `window.EditControl()` の順に検索し、`ValuePattern` を取得。
3. **タイトルからのドメイン推測（`extract_url_from_title`）**:
   - UIAutomation で URL が取得できなかった場合のフォールバック。
   - 主要サイト固定判定（YouTube / YouTube Shorts / X / TikTok / Instagram / DuckDuckGo / Yahoo!知恵袋 / Yahoo 等）を優先判定。
   - 次に `BLOCK_LIST` と `TIME_LIMITS` の登録ドメインから TLD サフィックスや汎用ストップワードを除外して主要キーワードを抽出し、空白除去済みタイトルと照合する（誤検知防止のため `notion` を含むドメインはタイトル推測対象外）。

### ドメイン一致判定とルール評価優先順位
- **境界一致（`is_domain_match`）**: 正規表現 `(?:^|[^a-zA-Z0-9_-])<rule>(?:$|[^a-zA-Z0-9_-])`（大文字小文字無視）により単語・ドメイン境界で判定する。
- **評価順序（上から優先）**:
  1. **ホワイトリスト（`WHITE_LIST` / Allow List）**: クエリパラメータを除いた `url_base` に一致した場合、一切のブロック・時間計測を行わず通過させる（ステータス: `🛡️ Allowed: <rule>`）。
  2. **完全ブロックリスト（`BLOCK_LIST` / Block List）**: `url_base` に一致した場合、即座に遮断を実行する（ステータス: `🚫 BLOCKED: <rule>`）。
  3. **時間・時間帯制限（`TIME_LIMITS` / Time Limits）**: `current_url` に一致した場合：
     - **許可時間帯（`allow_windows`）判定**: 時間帯（`start`〜`end`、`HH:MM` 形式、深夜跨ぎ対応）が設定されており現在時刻がいずれの範囲外でもある場合、時間外アクセスとして即座に遮断する（ステータス: `🚫 TIME OUT (Window): <domain>`）。
     - **日次累計時間（`max_seconds`）判定**: 許可時間帯内（または時間帯指定なし）の場合、1 ループあたりドメインごとに 1 回だけ経過秒数を加算する。当日累計秒数が `max_seconds` 以上に達していれば即座に遮断し（ステータス: `⌛ TIME UP: <domain>`）、未満であれば計測中表示とする（ステータス: `⏱ Counting: <domain>`）。
  4. **通常閲覧**: 上記いずれにも該当しない URL は `✅ Safe Browsing`、対象ブラウザ未稼働・URL 未検出時は `💤 Idle` とする。

### 遮断アクション（`_perform_block`）
- 対象ブラウザがフォアグラウンドウィンドウ（`GetForegroundWindow() == hwnd`）の場合は、UIAutomation でフォーカスを当てて `{Ctrl}w` を送信しアクティブタブのみを閉じる。
- バックグラウンドウィンドウの場合は、`PostMessageW(hwnd, WM_CLOSE, 0, 0)` を送信してウィンドウを閉じる。

---

## 4. GUI 画面・操作仕様

### 常駐ダッシュボード「Time Keeper」（`core/ui.py`）
- **ウィンドウ特性**: CustomTkinter ダークテーマ、最前面固定（`-topmost`）、初期サイズ `280x450+50+50`（最小 `250x400`、リサイズ可）、閉じるボタン（`WM_DELETE_WINDOW`）無効化。
- **表示内容（200ms 周期更新）**:
  - **Time Limits タブ**: ドメインごとのカード（ドメイン名、残り時間 `MM:SS` または `Time Up`、上限分数と許可時間帯サマリ、進捗バー）。進捗バー色は通常 `#1f538d`（青）、使用率 80% 超で `#e6a23c`（橙）、上限到達で `#ff4a4a`（赤）に変化する。
  - **Block List タブ**: 完全ブロック対象の一覧と件数表示。
  - **Allow List タブ**: ホワイトリスト対象の一覧（緑文字）と件数表示。
  - **下部ステータスバー**: `status.txt` の状態に応じたテキストと背景色（青／緑／橙／赤）を表示し、右端の `⚙️ Settings` ボタンから設定エディタを起動する。

### 設定エディタ「Settings Editor」（`core/settings_editor.pyw`）
- **ウィンドウ特性**: サイズ `700x750`、`Time Limits` / `Block List` / `Allow List` の 3 タブ構成。
- **編集項目**:
  - `Time Limits`: ドメインの追加・削除、1 日の制限時間（`min` / `sec`）、および複数の許可時間帯（`Allowed Window: HH:MM ~ HH:MM`）の追加・削除。
  - `Block List` / `Allow List`: ドメインまたはキーワード行の追加・削除。
- **保存・即時反映・UAC 昇格**:
  - `Save & Exit` 押下時に数値および時刻フォーマット（`^\d{1,2}:\d{2}$`）を検証し、`data_manager.save_config()` で `core/config.json` を更新する。
  - `core/config.json` への直接書き込みで `PermissionError` が発生した場合（NTFS 権限分離環境）、一時ファイルを生成した上で `ShellExecuteW(None, "runas", "cmd.exe", ...)` を呼び出し、OS 標準の UAC 管理者昇格プロンプト経由で上書き保存する。
  - 保存完了後、`monitor.pyw` と `ui.py` が `core/config.json` の更新時刻（`mtime`）変化を自動検知し、プロセス再起動なしで最新ルールを即時反映する。

---

## 5. 設定・ランタイムデータ仕様（`core/data_manager.py`）

### `core/config.json` データ構造
```json
{
  "WHITE_LIST": [
    "docs.example.com"
  ],
  "TIME_LIMITS": {
    "youtube.com": {
      "max_seconds": 1800,
      "allow_windows": [
        { "start": "12:00", "end": "13:00" },
        { "start": "20:00", "end": "21:30" }
      ]
    }
  },
  "BLOCK_LIST": [
    "bad-site.example"
  ]
}
```
※後方互換として、`TIME_LIMITS` の値が整数秒（例: `"youtube.com": 1800`）で記載されていた場合も、`load_config()` 読み込み時に上記オブジェクト形式へ自動正規化される。

### `authenticated_users_kakikomi_true/` ランタイムファイル一覧
| ファイル名 | 用途 |
| :--- | :--- |
| `usage_log.json` / `usage_log.json.lock` | 日付（ISO `YYYY-MM-DD`）とドメイン別累計使用秒数の暗号化データおよび `filelock` 排他ロックファイル。zlib 圧縮 → 16進文字列 → 巡回 XOR → Base64 変換した `payload` に対し、SHA-256（`signature1`）と MD5（`signature2`）の二重署名を保持する。日付変更時は `0` 秒にリセットされ、**ファイル欠損・署名不一致・復号エラー・ロックタイムアウト時は改ざんペナルティとして全制限ドメインに `999999` 秒（即時 Time Up）を設定して保存する**。 |
| `status.txt` | `monitor.pyw` から `ui.py` へ現在の監視ステータス文字列を伝達する IPC ファイル。 |
| `system.lock` | `FolderLocker` がオープン状態で保持し、`attrib +h` で隠し属性を付与するロックファイル。 |
| `@AutomationLog.txt` | `uiautomation` ライブラリのログ出力先（読み取り専用フォルダでの権限エラー回避のため同ディレクトリへ固定）。 |
| `error_log.txt` / `monitor_error.log` / `loop_error.txt` / `guard_fatal.txt` / `monitor_slow.txt` | 各プロセスの例外トレースバックおよび 1 秒超過ループの診断ログ（発生時のみ出力）。 |
