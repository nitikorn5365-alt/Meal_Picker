@echo off
chcp 65001 > nul
py -m venv .venv
call .venv\Scripts\activate
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo ติดตั้งเรียบร้อย กรุณาเปิดไฟล์ .env แล้วใส่ DISCORD_TOKEN และ GUILD_ID
pause
