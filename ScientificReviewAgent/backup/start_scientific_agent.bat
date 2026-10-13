@echo off

cd /d "C:\Users\pavel\Documents\MEGA\ScientificReviewAgent"

call .venv\Scripts\activate.bat

streamlit run app.py

pause