@echo off
chcp 65001 > nul
echo ====================================
echo RusAdmin + YandexGPT Setup
echo ====================================
echo.

set /p OAUTH="Введите Yandex OAuth токен (y0_...): "
set /p FOLDER="Введите Folder ID (b1...): "

echo provider: yandexgpt > %USERPROFILE%\.rusadmin.yaml
echo api_key: %OAUTH% >> %USERPROFILE%\.rusadmin.yaml
echo folder_id: %FOLDER% >> %USERPROFILE%\.rusadmin.yaml
echo model: yandexgpt-lite >> %USERPROFILE%\.rusadmin.yaml
echo defaults: >> %USERPROFILE%\.rusadmin.yaml
echo.  os: astra >> %USERPROFILE%\.rusadmin.yaml
echo.  db: postgrespro >> %USERPROFILE%\.rusadmin.yaml
echo.  cloud: yandex >> %USERPROFILE%\.rusadmin.yaml
echo.  crypto: cryptopro >> %USERPROFILE%\.rusadmin.yaml
echo options: >> %USERPROFILE%\.rusadmin.yaml
echo.  save_history: true >> %USERPROFILE%\.rusadmin.yaml
echo.  confirm_dangerous: true >> %USERPROFILE%\.rusadmin.yaml

echo.
echo Конфигурация сохранена в %USERPROFILE%\.rusadmin.yaml
echo.
echo Проверка установки...
ra --version 2> nul || echo ra не найден в PATH. Установите: pip install -e .
echo.
echo Готово! Запустите: ra tui
pause
