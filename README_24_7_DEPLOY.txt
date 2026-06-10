INZO Telegram Margin Bot - 24/7 Deploy Guide

Recommended deployment: Render Background Worker

Important:
Do NOT upload the .env file to GitHub.
Set BOT_TOKEN inside Render Environment Variables only.

Render settings:
Service Type: Background Worker
Runtime: Python 3
Build Command: pip install -r requirements.txt
Start Command: python bot.py

Environment Variables:
BOT_TOKEN = your token from BotFather
PYTHON_VERSION = 3.11.11  (optional, .python-version is already included)

Steps:
1. Create a GitHub repository.
2. Upload these project files to the repository root.
3. Go to Render Dashboard.
4. Click New + then Background Worker.
5. Connect your GitHub repository.
6. Confirm Build Command and Start Command.
7. Add BOT_TOKEN under Environment Variables.
8. Deploy.
9. Open the bot in Telegram and send /start.

If the bot is also running locally on your computer, stop it first with CTRL + C before testing the cloud version.
