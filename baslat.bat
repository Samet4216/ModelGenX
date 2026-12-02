@echo off
setlocal
cd /d "%~dp0"

rem Once proje ortamini dene. Eski veya tasinmis bir venv uygulamayi engellemesin.
if exist ".\poyraz.env\Scripts\python.exe" (
    ".\poyraz.env\Scripts\python.exe" -c "import customtkinter" >nul 2>&1
    if not errorlevel 1 (
        ".\poyraz.env\Scripts\python.exe" "baslat.py"
        if errorlevel 1 (
            echo.
            echo [HATA] Uygulama baslatilamadi. Yukaridaki hata mesajini kontrol edin.
            pause
        )
        exit /b))

if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" -c "import customtkinter" >nul 2>&1
    if not errorlevel 1 (
        "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" "baslat.py"
        if errorlevel 1 (
            echo.
            echo [HATA] Uygulama baslatilamadi. Yukaridaki hata mesajini kontrol edin.
            pause
        )
        exit /b))

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" -c "import customtkinter" >nul 2>&1
    if not errorlevel 1 (
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "baslat.py"
        if errorlevel 1 (
            echo.
            echo [HATA] Uygulama baslatilamadi. Yukaridaki hata mesajini kontrol edin.
            pause
        )
        exit /b))

where py >nul 2>&1
if not errorlevel 1 (
    py -3.13 -c "import customtkinter" >nul 2>&1
    if not errorlevel 1 (
        py -3.13 "baslat.py"
        if errorlevel 1 (
            echo.
            echo [HATA] Uygulama baslatilamadi. Yukaridaki hata mesajini kontrol edin.
            pause
        )
        exit /b))

where python >nul 2>&1
if not errorlevel 1 (
    python -c "import customtkinter" >nul 2>&1
    if not errorlevel 1 (
        python "baslat.py"
        if errorlevel 1 (
            echo.
            echo [HATA] Uygulama baslatilamadi. Yukaridaki hata mesajini kontrol edin.
            pause
        )
        exit /b))

echo [HATA] customtkinter kurulu bir Python bulunamadi.
echo Kurulum icin: "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" -m pip install customtkinter
pause
exit /b 1
endlocal
