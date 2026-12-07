@echo off
cd /d C:\Users\Administrator\Desktop\dropbot
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
C:\Users\Administrator\AppData\Local\Programs\Python\Python310\python.exe -m uvicorn webapp.main:app --host 127.0.0.1 --port 8080 >> C:\Users\Administrator\Desktop\dropbot\uvicorn_boxdate.out.log 2>> C:\Users\Administrator\Desktop\dropbot\uvicorn_boxdate.err.log
