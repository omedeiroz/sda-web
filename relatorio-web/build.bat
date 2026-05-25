@echo off
REM ─────────────────────────────────────────────────────────────────────────
REM build.bat — Instala dependências e gera o build de produção do frontend.
REM Rode UMA VEZ (ou sempre que mexer no frontend).
REM ─────────────────────────────────────────────────────────────────────────

setlocal

echo.
echo [1/3] Backend: criando venv e instalando dependencias Python...
echo.
cd backend
if not exist .venv (
    python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 goto erro
call .venv\Scripts\deactivate.bat
cd ..

echo.
echo [2/3] Frontend: instalando dependencias Node...
echo.
cd frontend
call npm install
if errorlevel 1 goto erro

echo.
echo [3/3] Frontend: gerando build de producao...
echo.
call npm run build
if errorlevel 1 goto erro
cd ..

echo.
echo ─────────────────────────────────────────────
echo  Tudo pronto. Agora rode: start.bat
echo ─────────────────────────────────────────────
echo.
pause
exit /b 0

:erro
echo.
echo ERRO durante o build. Verifique a saida acima.
pause
exit /b 1
