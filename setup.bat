@echo off
chcp 932 >nul
echo 環境のセットアップを開始します...

if not exist "%~dp0core\config.json" (
    echo 設定ファイルを作成しています...
    echo { "WHITE_LIST": [], "TIME_LIMITS": {}, "BLOCK_LIST": [] } > "%~dp0core\config.json"
)

powershell -ExecutionPolicy Bypass -File "%~dp0core\build_portable.ps1"
echo セットアップが完了しました！
pause
