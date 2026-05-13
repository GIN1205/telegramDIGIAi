import os
import telebot
from flask import Flask, request
from openai import OpenAI
import logging
import sys

# Set up logging for better visibility in Render logs
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Initial Setup and Environment Variable Checks ---
try:
    # 1. Get Hugging Face API Token
    hf_token = os.environ.get("HF_TOKEN")
    if not hf_token:
        logger.critical("HF_TOKEN environment variable not set. Please set it in Render.com. Exiting.")
        sys.exit(1) # Exit if this critical variable is missing

    # Initialize OpenAI client with Hugging Face Router base_url
    # The 'model' is specified during the chat completion call.
    client = OpenAI(
        base_url="https://router.huggingface.co/v1",
        api_key=hf_token,
    )
    logger.info("OpenAI client (for Hugging Face) initialized successfully.")

    # 2. Initialize Flask App
    app = Flask(__name__)
    logger.info("Flask app initialized.")

    # 3. Get Telegram Bot Token
    bot_token = os.environ.get("BOT_TOKEN")
    if not bot_token:
        logger.critical("BOT_TOKEN environment variable not set. Please set it in Render.com. Exiting.")
        sys.exit(1) # Exit if this critical variable is missing

    # Initialize Telegram Bot
    bot = telebot.TeleBot(bot_token)
    logger.info("Telegram bot initialized.")

    # 4. Get WEBHOOK_URL for Render deployment
    webhook_url_base = os.environ.get("WEBHOOK_URL")
    if not webhook_url_base:
        logger.critical("WEBHOOK_URL environment variable not set. Please set it to your Render service URL (e.g., https://your-service.onrender.com/). Exiting.")
        sys.exit(1)
    
    # Ensure WEBHOOK_URL_BASE ends with a slash for correct concatenation
    if not webhook_url_base.endswith('/'):
        webhook_url_base += '/'
    
    full_webhook_url = webhook_url_base + bot_token
    logger.info(f"Constructed Full Webhook URL for Telegram: {full_webhook_url}")

except Exception as e:
    logger.critical(f"An unhandled error occurred during initial setup. Details: {e}", exc_info=True)
    sys.exit(1) # Ensure the process exits if setup fails

# --- Telegram Message Handler ---
@bot.message_handler(func=lambda message: True)
def handle_message(message):
    """
    Handles all incoming text messages to the Telegram bot.
    Sends the user's message to the Hugging Face model and replies with its response.
    """
    try:
        user_message = message.text
        logger.info(f"Received message from chat ID {message.chat.id} (User: {message.from_user.first_name}): '{user_message}'")

        # Call the Hugging Face model via OpenAI client
        chat_completion = client.chat.completions.create(
            # Using your specified model
            model="deepseek-ai/DeepSeek-R1:novita",
            messages=[
                {
                    "role": "user",
                    "content": user_message,
                },
            ],
            temperature=0.7, # Optional: Adjust creativity (0.0 to 1.0)
            max_tokens=500,  # Optional: Limit response length
        )

        bot_reply = chat_completion.choices[0].message.content
        logger.info(f"Sending reply to chat ID {message.chat.id}: '{bot_reply}'")
        bot.reply_to(message, bot_reply)

    except Exception as e:
        logger.error(f"Error handling message from chat ID {message.chat.id}. Details: {e}", exc_info=True)
        bot.reply_to(message, "Apologies! I encountered an error trying to process your request. Please try again later.")

# --- Flask Routes for Webhook ---
@app.route('/')
def index():
    """
    Root route to check if the Flask app is running.
    """
    logger.info("Root path '/' accessed. Bot service is operational.")
    return 'Telegram Bot service is running!'

@app.route('/' + bot_token, methods=['POST'])
def webhook():
    """
    Webhook endpoint for Telegram updates.
    Telegram sends updates to this URL.
    """
    if request.headers.get('content-type') == 'application/json':
        json_string = request.get_data().decode('utf-8')
        try:
            update = telebot.types.Update.de_json(json_string)
            bot.process_new_updates([update])
            logger.info("Successfully processed a Telegram update via webhook.")
            return '!', 200 # Telegram expects a 200 OK response
        except Exception as e:
            logger.error(f"Error processing Telegram update JSON. Details: {e}", exc_info=True)
            return 'Error processing update', 500
    else:
        logger.warning(f"Webhook received non-JSON request with Content-Type: {request.headers.get('content-type', 'N/A')}")
        return 'Invalid Content-Type', 403 # Only accept JSON updates

# --- Main Execution Block ---
if __name__ == "__main__":
    try:
        logger.info("Starting main execution block...")
        # Remove any existing webhooks before setting a new one
        logger.info("Attempting to remove any previously set webhooks...")
        bot.remove_webhook()
        logger.info("Previous webhooks removed (if any).")

        # Set the new webhook URL for Telegram
        logger.info(f"Setting new webhook to URL: {full_webhook_url}")
        bot.set_webhook(url=full_webhook_url)
        logger.info("Telegram webhook set successfully.")

        # Get the port from environment variables (Render provides this)
        port = int(os.environ.get('PORT', 5000)) 
        logger.info(f"Starting Flask app to listen for webhooks on 0.0.0.0:{port}...")
        app.run(host="0.0.0.0", port=port)

    except Exception as e:
        logger.critical(f"A critical error occurred during webhook setup or Flask app execution. Details: {e}", exc_info=True)
        sys.exit(1) # Ensure the service fails if this critical step fails
