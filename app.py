import os
import threading
from flask import Flask
import asyncio
import sys

# Импортируем твой бот
from bot import dp, bot, main

app = Flask(__name__)

# Эндпоинт для Render (чтобы он не ругался)
@app.route('/')
def home():
    return "Бот работает!"

@app.route('/health')
def health():
    return "OK"

# Функция запуска бота в отдельном потоке
def run_bot():
    asyncio.run(main())

if __name__ == "__main__":
    # Запускаем бота в фоновом потоке
    bot_thread = threading.Thread(target=run_bot)
    bot_thread.daemon = True
    bot_thread.start()
    
    # Запускаем Flask сервер для Render
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)