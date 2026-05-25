@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  Limpador de Planilhas - Build (onefile, otimizado)
echo ============================================================
echo.

if exist "venv\Scripts\activate.bat" (
    call "venv\Scripts\activate.bat"
) else (
    echo [aviso] venv nao encontrada, usando Python global.
)

REM Garante que Pillow esta instalado pra gerar a splash
python -c "import PIL" 2>NUL
if errorlevel 1 (
    echo Instalando Pillow para gerar splash...
    pip install Pillow >NUL
)

echo Gerando splash screen...
python gen_splash.py
echo.

echo Limpando builds anteriores...
if exist "build" rmdir /s /q "build"
if exist "dist\LimpadorPlanilhas.exe" del /q "dist\LimpadorPlanilhas.exe"
if exist "dist\LimpadorPlanilhas" rmdir /s /q "dist\LimpadorPlanilhas"

echo.
echo Compilando onefile...
pyinstaller --clean --noconfirm LimpadorPlanilhas.spec
if errorlevel 1 (
    echo.
    echo [ERRO] Build falhou.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Build pronto: dist\LimpadorPlanilhas.exe
echo ============================================================
echo.
echo  E um arquivo unico - mande direto para os colegas.
echo  Splash screen aparece imediatamente ao abrir.
echo.
pause
