import os 
import telebot
from flask import Flask, request
from openai import OpenAI

# Initialize OpenAI client
client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=os.environ.get("HF_TOKEN"),
)

# Initialize Flask app
app = Flask(__name__)

# Initialize your Telegram bot
bot = telebot.TeleBot(os.environ.get("BOT_TOKEN"))

@bot.message_handler(func=lambda message: True)
def handle_message(message):
    try:
        # Get user's message
        user_message = message.text

        # Create chat completion with the Hugging Face model
        chat_completion = client.chat.completions.create(
            model="deepseek-ai/DeepSeek-V4-Pro:novita",
            messages=[
                {
                    "role": "user",
                    "content": user_message,
                },
            ],
        )

        # Get the bot's reply
        bot_reply = chat_completion.choices[0].message.content

        # Send the reply back to the user
        bot.reply_to(message, bot_reply)

    except Exception as e:
        bot.reply_to(message, f"An error occurred: {e}")

@app.route('/')
def index():
    return 'Bot is running!'

@app.route('/' + os.environ.get("BOT_TOKEN"), methods=['POST'])
def webhook():
    json_string = request.get_data().decode('utf-8')
    update = telebot.types.Update.de_json(json_string)
    bot.process_new_updates([update])
    return '!', 200

if __name__ == "__main__":
    # Set up webhook (for Render.com deployment)
    bot.remove_webhook()
    bot.set_webhook(url=os.environ.get("WEBHOOK_URL") + os.environ.get("BOT_TOKEN"))
    app.run(host="0.0.0.0", port=int(os.environ.get('PORT', 5000)))
