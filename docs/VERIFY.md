# 動作確認・検証手順（VERIFY.md）

コード変更・リファクタリング・依存更新を行った際は、コミット前に必ず以下の検査とスモークテストを実施し、既存機能のデグレードや権限境界違反がないことを確認してください。

---

## 1. コミット前の静的チェック・シークレット検査

### 1-1. シークレットハードコード検査
ステージング済みの変更（または追跡対象ファイル）に API キー・トークン等が含まれていないことを確認します：

```powershell
python "$HOME/.gemini/config/scripts/check_secrets.py" --staged
```

※全体スキャン（`--all`）を実行する場合、ローカルに `bin/`（Embeddable Python パッケージ群）が存在するとサードパーティ製ライブラリの SPDX ライセンス文字列等が誤検知されることがあります。その場合は追跡ファイルおよび未無視ファイルに対象を絞って確認し、併せて個人名入りローカル絶対パスが混入していないか `git diff` で確認してください。

### 1-2. Python 構文コンパイル検査（バイトコード非生成）
`core/` 内に `__pycache__` を残さないよう `-B` オプション付きで全モジュールの構文エラー有無を検査します：

```powershell
.\bin\python.exe -B -m py_compile core\main.pyw core\monitor.pyw core\url_extractor.py core\watcher.pyw core\system_guard.pyw core\settings_editor.pyw core\data_manager.py core\ui.py core\win_utils.py
```

### 1-3. Flake8 リンター検査（環境に導入済みの場合）
```powershell
.\bin\python.exe -m flake8 --config=core/.flake8 core
```

---

## 2. 機能スモークテスト手順

### Step 1: サイレント起動と 4 プロセス常駐・書き込み境界の確認
1. プロジェクトルートの `run.vbs` をダブルクリック（または `wscript.exe //NoLogo run.vbs`）で実行する。
2. **確認ポイント**:
   - コマンドプロンプトの黒い画面が点滅せず、常駐ダッシュボード **`Time Keeper`** が最前面に表示されること。
   - 以下のコマンドで 4 つの保護ワーカープロセスすべてが稼働していること：
     ```powershell
     Get-Process AudioDG_helper, FontHost_worker, SpoolerSub_helper, WinLogonAssist
     ```
   - ランタイムファイル（`usage_log.json`, `status.txt`, `system.lock`, `@AutomationLog.txt` 等）がすべて `authenticated_users_kakikomi_true/` 配下のみに出力され、ルート直下や `core/` にログ・`__pycache__` が生成されていないこと。

### Step 2: ウォッチドッグ自己修復と安全な再起動の確認
1. タスクマネージャーまたは以下のコマンドで `AudioDG_helper`（GUI プロセス）単体を終了させる：
   ```powershell
   Stop-Process -Name AudioDG_helper -Force
   ```
2. **確認ポイント**:
   - 約 1 秒以内に `AudioDG_helper.exe` が自動再起動し、`Time Keeper` ウィンドウが復帰すること。
   - 続いて `run.vbs` をもう一度実行した際、既存プロセス群が一括停止された上で多重起動せずクリーンに 4 プロセスへ再起動されること。

### Step 3: ブラウザ URL 監視とルール評価優先順位の確認
Chrome / Edge / Firefox のいずれか（URL 抽出変更時は 3 ブラウザすべて）を起動し、以下を順に確認します：
1. **通常サイト閲覧**: 制限対象外のページを開き、ダッシュボード下部のステータスが `✅ Safe Browsing`（青背景）になること。
2. **Allow List（`WHITE_LIST`）優先通過**: `Allow List` に登録したドメインを開き、`🛡️ Allowed: <ルール>`（緑背景）が表示され、ブロックも時間加算も行われないこと。
3. **Block List（`BLOCK_LIST`）即時遮断**: `Block List` に登録したドメインを開き、`🚫 BLOCKED: <ルール>`（赤背景）になると同時にアクティブタブ（`Ctrl+W`）またはバックグラウンドウィンドウが即座に閉じられること。
4. **Time Limits（日次制限時間＆許可時間帯）**:
   - 許可時間帯（`Allowed Window`）内（または時間帯未指定）で対象ドメインを開いた際、`⏱ Counting: <ドメイン>`（橙背景）となり、残り時間カウントダウンと進捗バーが更新されること。
   - 制限時間を使い切った際（`⌛ TIME UP`）、または現在時刻が許可時間帯の範囲外である際（`🚫 TIME OUT (Window)`）、即座に対象タブが閉じられること。

### Step 4: GUI 設定エディタ保存・ホットリロード・UAC 昇格の確認
1. ダッシュボード右下の **`⚙️ Settings`** をクリックし、`Settings Editor` が起動することを確認する。
2. テスト用ルールの追加・削除を行い **`Save & Exit`** をクリックする。
3. **確認ポイント**:
   - `core/config.json` が整形された JSON として更新されること。
   - アプリを再起動することなく、数秒以内に `Time Keeper` の各タブ表示および `monitor.pyw` の監視判定へ変更内容が即時反映（ホットリロード）されること。
   - （NTFS 権限分離の本番環境で検証する場合）標準ユーザー環境で `Save & Exit` を押した瞬間にのみ UAC（管理者資格情報）プロンプトが表示され、承認後に保存が完了すること。

---

## 3. 検証終了時の全プロセス停止コマンド（開発環境用）

管理者権限または開発用アカウントで常駐ワーカー 4 プロセスを同時停止する場合は、以下のコマンドを実行します（1 プロセスずつ止めると相互復活するため一括指定します）：

```powershell
Stop-Process -Name WinLogonAssist, AudioDG_helper, FontHost_worker, SpoolerSub_helper -Force -ErrorAction SilentlyContinue
```
