@echo off
chcp 65001 > nul
cd /d "%~dp0"
title 工事点検アプリ
python app.py %*
if errorlevel 1 (
  echo.
  echo 起動できませんでした。上の表示を確認してください。
  pause
)
