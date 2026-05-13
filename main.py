import os
import telebot
from flask import Flask, request
from openai import OpenAI
import logging
import sys

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Initial Setup and Environment Variable Checks ---
try:
    hf_token = os.environ.get("HF_TOKEN")
    if not hf_token:
        logger.critical("HF_TOKEN environment variable not set. Exiting.")
        sys.exit(1) # Exit if critical environment variable is missing

    client = OpenAI(
        base_url="https://router.huggingface.co/v1",
        api_key=hf_token,
    )
    logger.info("OpenAI client initialized.")

    app = Flask(__name__)
    logger.info("Flask app initialized.")

    bot_token = os.environ.get("BOT_TOKEN")
    if not bot_token:
        logger.critical("BOT_TOKEN environment variable not set. Exiting.")
        sys.exit(1) # Exit if critical environment variable is missing

    bot = telebot.TeleBot(bot_token)
    logger.info("Telegram bot initialized.")

    # Get WEBHOOK_URL and ensure it's set and correctly formatted
    webhook_url_base = os.environ.get("WEBHOOK_URL")
    if not webhook_url_base:
        logger.critical("WEBHOOK_URL environment variable not set. Exiting.")
        sys.exit(1) # Exit if critical environment variable is missing
    
    # Ensure WEBHOOK_URL ends with a slash for correct concatenation
    if not webhook_url_base.endswith('/'):
        webhook_url_base += '/'
    
    full_webhook_url = webhook_url_base + bot_token
    logger.info(f"Constructed Full Webhook URL: {full_webhook_url}")

except Exception as e:
    logger.critical(f"Unhandled error during initial setup: {e}", exc_info=True)
    sys.exit(1)

# --- Telegram Message Handler ---
@bot.message_handler(func=lambda message: True)
def handle_message(message):
    try:
        user_message = message.text
        logger.info(f"Received message from {message.chat.id} ({message.from_user.first_name}): '{user_message}'")

        chat_completion = client.chat.completions.create(
            model="deepseek-ai/DeepSeek-V4-Pro:novita",
            messages=[
                {
                    "role": "user",
                    "content": user_message,
                },
            ],
        )
        bot_reply = chat_completion.choices[0].message.content
        logger.info(f"Sending reply to {message.chat.id}: '{bot_reply}'")
        bot.reply_to(message, bot_reply)

    except Exception as e:
        logger.error(f"Error handling message from {message.chat.id}: {e}", exc_info=True)
        bot.reply_to(message, "An error occurred while processing your request. Please try again later.")

# --- Flask Routes ---
@app.route('/')
def index():
    logger.info("Root path '/' accessed.")
    return 'Bot is running!'

@app.route('/' + bot_token, methods=['POST'])
def webhook():
    if request.headers.get('content-type') == 'application/json':
        json_string = request.get_data().decode('utf-8')
        try:
            update = telebot.types.Update.de_json(json_string)
            bot.process_new_updates([update])
            logger.info("Processed Telegram update successfully.")
            return '!', 200
        except Exception as e:
            logger.error(f"Error processing Telegram update: {e}", exc_info=True)
            return 'Error processing update', 500
    else:
        logger.warning(f"Received webhook request with invalid Content-Type: {request.headers.get('content-type')}")
        return 'Invalid Content-Type', 403

# --- Main Execution Block ---
if __name__ == "__main__":
    try:
        logger.info("Attempting to remove previous webhooks...")
        bot.remove_webhook()
        logger.info("Previous webhooks removed. Attempting to set new webhook...")
        bot.set_webhook(url=full_webhook_url)
        logger.info(f"Webhook set successfully to: {full_webhook_url}")

        port = int(os.environ.get('PORT', 5000)) # Render usually provides PORT
        logger.info(f"Starting Flask app on 0.0.0.0:{port}...")
        app.run(host="0.0.0.0", port=port)
    except Exception as e:
        logger.critical(f"Critical error during webhook setup or Flask app run: {e}", exc_info=True)
        sys.exit(1)
