@echo off
cd /d "%~dp0"

uv run pyinstaller --noconfirm main.spec
if errorlevel 1 exit /b 1

xcopy /I /E /Y "%~dp0licenses" "%~dp0dist\main\licenses" >nul
copy /Y "%~dp0THIRD_PARTY_NOTICES.md" "%~dp0dist\main\" >nul
copy /Y "%~dp0LICENSE" "%~dp0dist\main\" >nul
copy /Y "%~dp0README.md" "%~dp0dist\main\" >nul

echo.
echo Build done: %~dp0dist\main\main.exe
