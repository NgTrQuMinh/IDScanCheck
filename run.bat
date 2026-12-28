@echo off
rem IDScanCheck - chay nhanh ung dung Streamlit tren Windows
chcp 65001 >nul
rem Chuyen ve dung thu muc chua file run.bat (goc du an)
cd /d "%~dp0"

rem Kiem tra moi truong ao venv da duoc tao chua
if not exist "venv\Scripts\activate.bat" (
    rem Bao loi de hieu neu thieu venv
    echo Khong tim thay moi truong ao venv.
    echo Hay mo PowerShell tai thu muc du an va chay:
    echo   python -m venv venv
    echo   .\venv\Scripts\python.exe -m pip install -r requirements.txt
    rem Giu cua so mo de nguoi dung doc thong bao
    pause
    exit /b 1
)

rem Kich hoat moi truong ao venv
call "venv\Scripts\activate.bat"
rem Dung lai neu kich hoat that bai
if errorlevel 1 (
    rem Thong bao loi kich hoat
    echo Khong kich hoat duoc moi truong ao venv.
    rem Giu cua so mo khi co loi
    pause
    exit /b 1
)

rem Chay ung dung Streamlit voi cac tham so:
rem - --server.address localhost: chi nhan ket noi tu may hien tai
rem - --browser.gatherUsageStats false: tat gui thong ke su dung
rem - --server.headless false: tu mo trinh duyet khi khoi dong
rem - --server.showEmailPrompt false: khong hoi email lan dau chay
python -m streamlit run app\app.py --server.address localhost --browser.gatherUsageStats false --server.headless false --server.showEmailPrompt false

rem Kiem tra ma thoat cua Streamlit de phat hien loi
if errorlevel 1 (
    rem Bao co loi khi Streamlit thoat bat thuong
    echo.
    echo Streamlit da thoat voi loi. Xem thong bao phia tren.
    rem Giu cua so mo khi co loi
    pause
)
