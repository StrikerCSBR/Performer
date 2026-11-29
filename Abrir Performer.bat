@echo off
rem Abre o Performer durante o desenvolvimento (sem janela de terminal)
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Criando ambiente pela primeira vez...
    py -3 -m venv .venv && .venv\Scripts\python.exe -m pip install -r requirements.txt
)
start "" ".venv\Scripts\pythonw.exe" -m performer
