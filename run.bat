@echo off
REM Lance l'interface Richepin sur http://localhost:8000 (Python requis)
cd /d "%~dp0"
start "" http://localhost:8000/
python -m http.server 8000
