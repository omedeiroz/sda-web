@echo off
REM ─────────────────────────────────────────────────────────────────────────
REM start.bat — Sobe o servidor escutando em todas as interfaces de rede.
REM Os colegas acessam http://SEU-IP:8001 enquanto isso roda.
REM ─────────────────────────────────────────────────────────────────────────

setlocal

cd backend
if not exist .venv (
    echo.
    echo Voce ainda nao rodou build.bat. Rode primeiro!
    echo.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo.
echo ─────────────────────────────────────────────────────────────
echo  Gerador de Relatorio
echo ─────────────────────────────────────────────────────────────
echo  Acesso local:   http://localhost:8001
echo  Acesso na LAN:  http://192.168.6.79:8001
echo.
echo  (compartilhe o link acima com seus colegas)
echo  Pressione Ctrl+C para parar.
echo ─────────────────────────────────────────────────────────────
echo.

python -m uvicorn app:app --host 0.0.0.0 --port 8001
