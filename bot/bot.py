import os
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

API_URL = "http://api:5000"
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я бот File Organizer.\n\n"
        "Доступные команды:\n"
        "/status — статус файлов\n"
        "/organize — запустить сортировку"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/status — показать статистику\n"
        "/organize — отсортировать файлы"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    r = requests.get(f"{API_URL}/status")
    await update.message.reply_text(r.text)

async def organize(update: Update, context: ContextTypes.DEFAULT_TYPE):
    r = requests.post(f"{API_URL}/organize")
    await update.message.reply_text(r.text)

def main():
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN не задан")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("organize", organize))

    app.run_polling()

if __name__ == "__main__":
    main()
