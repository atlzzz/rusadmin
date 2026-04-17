@echo off
echo Installing RusAdmin...

python -m pip install -e ".[dev]" || goto :error

echo.
echo Installation complete!
echo Run 'rusadmin --help' or 'ra --help' to get started.
echo.
exit /b 0

:error
echo Installation failed!
pause
exit /b 1
