@echo off
cd /d "%~dp0"
if not exist venv (
  echo Instalando por primera vez, espera unos minutos...
  python -m venv venv
  venv\Scripts\pip install -r requirements.txt
)
venv\Scripts\streamlit run app.py
