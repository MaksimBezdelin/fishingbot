import re
import requests
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ChatMemberHandler,
)
from openai import OpenAI  # pip install openai

TELEGRAM_TOKEN = '8325178757:AAF1XsffF7qimv3IY3BZaQnLYe34GpCn-JE'
PERPLEXITY_API_KEY = 'a36fe180-521b-4678-96cf-dd10ef835aaf'  # Замените на Perplexity ключ

# Инициализация Perplexity клиента
perplexity_client = OpenAI(
    api_key=PERPLEXITY_API_KEY,
    base_url="https://api.perplexity.ai"
)

def extract_site_name(url: str) -> str:
    """Извлекает имя сайта из URL"""
    try:
        # Улучшенное регулярное выражение для извлечения домена
        match = re.search(r'https?://(?:www\.)?([a-zA-Z0-9-]+\.[a-zA-Z]{2,})', url)
        return match.group(1).lower() if match else ""
    except Exception as e:
        print(f"Ошибка при извлечении домена: {e}")
        return ""

def contains_suspicious_characters(url: str) -> bool:
    """Проверяет URL на наличие подозрительных символов"""
    try:
        suspicious_patterns = [
            r'@',                    # Обман пользователей (user@domain.com)
            r'\[\.\]|\(\.\)',        # Замаскированные точки
            r'\\x|%2e|%2E',          # Кодированные символы
            r'\s',                   # Пробелы в URL
            r'--|__',                # Двойные дефисы/подчеркивания
            r'\.\.',                 # Двойные точки
            r'[<>]',                 # HTML-теги
            r'\|\|',                 # Двойные вертикальные черты
            r'javascript:',          # JavaScript в URL
            r'data:',                # Data URI
            r'redirect|url=|\?',     # Перенаправления
        ]
        
        for pattern in suspicious_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                print(f"Найден подозрительный паттерн: {pattern} в URL: {url}")
                return True
        
        # Проверка на чрезмерную длину
        if len(url) > 150:
            print(f"URL слишком длинный: {len(url)} символов")
            return True
        
        return False
    except Exception as e:
        print(f"Ошибка при проверке символов: {e}")
        return False

def query_perplexity(site_name: str) -> bool:
    """Запрос к Perplexity API для проверки на фишинг"""
    if not site_name:
        return False
        
    try:
        prompt = f"Проанализируй домен {site_name} и определи, является ли он фишинговым или подозрительным. Ответь только 'да' или 'нет'."
        messages = [{"role": "user", "content": prompt}]
        
        response = perplexity_client.chat.completions.create(
            model="sonar-small-online",
            messages=messages,
            temperature=0.1,
            max_tokens=10
        )
        
        print(f"Perplexity API статус: 200")
        content = response.choices[0].message.content.lower()
        print(f"Perplexity ответ: {content}")
        return "да" in content or "фишинг" in content or "опас" in content
        
    except Exception as e:
        print(f"Ошибка при запросе к Perplexity: {e}")
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_text = (
        "👋 Привет! Я бот для защиты от фишинговых ссылок.\n\n"
        "🔒 **Мои функции:**\n"
        "• Проверяю ссылки на безопасность\n"
        "• Обнаруживаю фишинговые сайты\n"
        "• Защищаю от подозрительных URL\n\n"
        "💡 **Добавь меня в группу и дай права администратора для полного функционала!**"
    )
    await update.message.reply_text(welcome_text)

async def greet_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Приветствие при добавлении в группу"""
    try:
        chat = update.effective_chat
        old_status = update.my_chat_member.old_chat_member.status
        new_status = update.my_chat_member.new_chat_member.status

        if old_status in ['left', 'kicked'] and new_status == 'member':
            text = (
                f"👋 Привет участникам группы «{chat.title}»!\n\n"
                "🛡️ **Я ваш защитник от фишинга!**\n\n"
                "🔍 **Что я проверяю:**\n"
                "• HTTP ссылки (небезопасные)\n"
                "• Подозрительные символы в URL\n"
                "• Фишинговые сайты через AI\n\n"
                "⚡ **Для полной работы мне нужны:**\n"
                "• Права администратора\n"
                "• Разрешение удалять сообщения\n\n"
                "Теперь ваша группа под защитой! ✅"
            )
            await context.bot.send_message(chat_id=chat.id, text=text)
    except Exception as e:
        print(f"Ошибка в greet_group: {e}")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик всех сообщений"""
    try:
        message = update.message
        if not message or not message.text:
            return
        
        print(f"Получено сообщение: {message.text}")
        
        # Улучшенное регулярное выражение для поиска URL
        links = re.findall(r'https?://[^\s<>"]+|www\.[^\s<>"]+', message.text)
        
        if not links:
            print("URL не найдены в сообщении")
            return
        
        print(f"Найдены ссылки: {links}")
        
        for link in links:
            # Нормализация URL
            if link.startswith('www.'):
                link = 'http://' + link
            
            print(f"Проверяем ссылку: {link}")
            
            # Проверка 1: HTTP протокол
            if link.startswith('http://'):
                print("Обнаружен HTTP - удаляем сообщение")
                await context.bot.delete_message(chat_id=message.chat.id, message_id=message.message_id)
                warning_msg = await context.bot.send_message(
                    chat_id=message.chat.id,
                    text="❌ Сообщение удалено: используется НЕЗАЩИЩЕННОЕ HTTP соединение! ⚠️"
                )
                return
            
            # Проверка 2: Подозрительные символы
            if contains_suspicious_characters(link):
                print("Обнаружены подозрительные символы - удаляем сообщение")
                await context.bot.delete_message(chat_id=message.chat.id, message_id=message.message_id)
                warning_msg = await context.bot.send_message(
                    chat_id=message.chat.id,
                    text="❌ Сообщение удалено: ссылка содержит подозрительные символы! ⚠️"
                )
                return
            
            # Проверка 3: AI анализ через Perplexity
            site_name = extract_site_name(link)
            print(f"Извлечен домен: {site_name}")
            
            if site_name and query_perplexity(site_name):
                print("Perplexity определил как фишинг - удаляем сообщение")
                await context.bot.delete_message(chat_id=message.chat.id, message_id=message.message_id)
                warning_msg = await context.bot.send_message(
                    chat_id=message.chat.id,
                    text="❌ Сообщение удалено: ссылка идентифицирована как ФИШИНГОВАЯ! 🚫"
                )
                return
            else:
                print("Ссылка безопасна")
                safe_msg = await context.bot.send_message(
                    chat_id=message.chat.id,
                    text="✅ Ссылка проверена и безопасна"
                )
                
    except Exception as e:
        print(f"Ошибка в handle_message: {e}")
        # В случае ошибки отправляем сообщение об ошибке
        try:
            await context.bot.send_message(
                chat_id=message.chat.id,
                text="⚠️ Произошла ошибка при проверке ссылки"
            )
        except:
            pass

async def check_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для проверки работы бота"""
    await update.message.reply_text("🤖 Бот активен и работает! Отправьте мне ссылку для проверки.")

if __name__ == "__main__":
    print("🚀 Запуск бота...")
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    # Добавляем обработчики
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("check", check_bot))
    app.add_handler(ChatMemberHandler(greet_group, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    
    print("✅ Бот запущен и готов к работе!")
    app.run_polling()
