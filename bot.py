#!/usr/bin/env python3

import sys
import json
import logging
import mysql.connector
import random
import re
import os
from datetime import datetime
from email.mime.text import MIMEText
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ParseMode
import requests
from pathlib import Path

# ============================================
# 1. CONFIGURATION
# ============================================

DB_CONFIG = {
    "host": "localhost",
    "user": "indiasal_mailbot",
    "password": "Mohit@54321",
    "database": "indiasal_mailbot"
}

BOT_TOKEN = "8798782568:AAGUh-hetIUmad7U2P78VcFuqv8emyk139M"
ADMIN_ID = 5341531335
DOMAIN = "sakky.world"
UPI_ID = "BHARATPE2A0Y0Y1X6Z79633@unitype"
TEMP_DIR = "/tmp"

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ============================================
# 2. DATABASE HELPERS
# ============================================

def get_db_connection():
    """Create and return database connection"""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except mysql.connector.Error as err:
        logger.error(f"Database connection error: {err}")
        return None

def query_db(sql, params=None, fetch_one=False):
    """Execute database query"""
    conn = get_db_connection()
    if not conn:
        return None
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params or ())
        if "SELECT" in sql.upper():
            result = cursor.fetchone() if fetch_one else cursor.fetchall()
            conn.close()
            return result
        else:
            conn.commit()
            conn.close()
            return True
    except mysql.connector.Error as err:
        logger.error(f"Database error: {err}")
        conn.close()
        return None

# ============================================
# 3. TELEGRAM API HELPERS
# ============================================

async def send_telegram(chat_id, message, context, reply_markup=None):
    """Send message via Telegram"""
    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    except Exception as e:
        logger.error(f"Error sending message: {e}")

async def send_photo(chat_id, photo_url, caption, context, reply_markup=None):
    """Send photo via Telegram"""
    try:
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=photo_url,
            caption=caption,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    except Exception as e:
        logger.error(f"Error sending photo: {e}")

async def send_document(chat_id, file_path, filename, context):
    """Send document via Telegram"""
    try:
        with open(file_path, 'rb') as f:
            await context.bot.send_document(
                chat_id=chat_id,
                document=f,
                filename=filename,
                parse_mode=ParseMode.MARKDOWN
            )
    except Exception as e:
        logger.error(f"Error sending document: {e}")

# ============================================
# 4. EMAIL FORWARDING HANDLER
# ============================================

def handle_email_forwarding():
    """Handle incoming email forwarding"""
    try:
        raw_email = sys.stdin.read()
        
        if not raw_email:
            return
        
        # Extract email prefix
        pattern = rf'([a-zA-Z0-9._%+-]+)@{re.escape(DOMAIN)}'
        match = re.search(pattern, raw_email, re.IGNORECASE)
        
        if match:
            prefix = match.group(1).lower().strip()
            
            # Get user from database
            user = query_db(
                "SELECT telegram_id FROM users WHERE email_prefix = %s",
                (prefix,),
                fetch_one=True
            )
            
            if user:
                telegram_id = user['telegram_id']
                
                # Extract verification code (6 digits)
                code_match = re.search(r'\b\d{6}\b', raw_email)
                v_code = code_match.group(0) if code_match else ""
                
                # Clean text from email
                clean_text = re.sub(r'<[^>]+>', '', raw_email)
                clean_text = re.sub(r'\s+', ' ', clean_text).strip()[:800]
                
                # Extract HTML if exists
                html_match = re.search(r'<html.*?>.*?</html>', raw_email, re.IGNORECASE | re.DOTALL)
                if html_match:
                    html_content = html_match.group(0)
                else:
                    html_content = f"<html><body><pre>{clean_text}</pre></body></html>"
                
                # Save HTML to temp file
                temp_path = os.path.join(TEMP_DIR, f"mail_{int(datetime.now().timestamp())}.html")
                with open(temp_path, 'w') as f:
                    f.write(html_content)
                
                # Prepare message
                msg = f"📩 *New Message for* {prefix}\n" + "-" * 42 + "\n\n"
                if v_code:
                    msg += f"🔑 *Code:* {v_code}\n\n"
                msg += f"📄 *Summary:* {clean_text}\n\n📂 _Full version attached below_"
                
                # Note: This would need to be called from async context
                logger.info(f"Email forwarded to {telegram_id}: {msg}")
                
                # Cleanup
                if os.path.exists(temp_path):
                    os.remove(temp_path)
    
    except Exception as e:
        logger.error(f"Email forwarding error: {e}")

# ============================================
# 5. TELEGRAM COMMAND HANDLERS
# ============================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    chat_id = update.effective_chat.id
    
    # Insert user if not exists
    query_db("INSERT IGNORE INTO users (telegram_id, credits) VALUES (%s, 0)", (chat_id,))
    
    # Create keyboard
    keyboard = [
        [KeyboardButton("📧 Generate Mail"), KeyboardButton("📊 Dashboard")],
        [KeyboardButton("📜 History"), KeyboardButton("💳 Add Credits")],
        [KeyboardButton("🔄 Transfer Mail")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await send_telegram(
        chat_id,
        "👋 *Sakky Premium Mail*",
        context,
        reply_markup=reply_markup
    )

async def generate_mail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Generate new email address"""
    chat_id = update.effective_chat.id
    
    user = query_db(
        "SELECT credits FROM users WHERE telegram_id = %s",
        (chat_id,),
        fetch_one=True
    )
    
    if not user or user['credits'] < 10:
        await send_telegram(chat_id, "❌ Low Credits!", context)
        return
    
    # Generate random prefix
    prefix = f"user{random.randint(111, 999)}"
    email = f"{prefix}@{DOMAIN}"
    
    # Update database
    query_db(
        "UPDATE users SET email_prefix = %s, credits = credits - 10 WHERE telegram_id = %s",
        (prefix, chat_id)
    )
    query_db(
        "INSERT INTO mail_history (telegram_id, email_address) VALUES (%s, %s)",
        (chat_id, email)
    )
    
    await send_telegram(chat_id, f"📧 *Created:* {email}", context)

async def dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show dashboard"""
    chat_id = update.effective_chat.id
    
    user = query_db(
        "SELECT credits, email_prefix FROM users WHERE telegram_id = %s",
        (chat_id,),
        fetch_one=True
    )
    
    if not user:
        await send_telegram(chat_id, "❌ User not found", context)
        return
    
    credits = user.get('credits', 0)
    active = f"{user['email_prefix']}@{DOMAIN}" if user.get('email_prefix') else "None"
    
    message = f"👤 *DASHBOARD*\n💰 *Credits:* {credits}\n📧 *Active:* {active}"
    await send_telegram(chat_id, message, context)

async def add_credits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show payment QR code"""
    chat_id = update.effective_chat.id
    
    qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={requests.utils.quote(f'upi://pay?pa={UPI_ID}&pn=Sakky&am=100.00&cu=INR')}"
    
    caption = f"💳 Pay ₹100 to {UPI_ID} and send screenshot."
    
    await send_photo(chat_id, qr_url, caption, context)

async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show mail history"""
    chat_id = update.effective_chat.id
    
    results = query_db(
        "SELECT email_address FROM mail_history WHERE telegram_id = %s ORDER BY id DESC LIMIT 10",
        (chat_id,)
    )
    
    if results:
        msg = "📜 *Your Mail IDs:*\n" + "-" * 18 + "\n"
        for row in results:
            msg += f"📧 {row['email_address']}\n"
    else:
        msg = "📜 *History:* No mail IDs generated yet."
    
    await send_telegram(chat_id, msg, context)

async def transfer_mail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show transfer options"""
    chat_id = update.effective_chat.id
    
    results = query_db(
        "SELECT email_address FROM mail_history WHERE telegram_id = %s",
        (chat_id,)
    )
    
    if not results:
        await send_telegram(chat_id, "❌ No mail history found to transfer.", context)
        return
    
    # Create inline keyboard
    keyboard = []
    for row in results:
        email = row['email_address']
        keyboard.append([
            InlineKeyboardButton(
                f"Transfer {email}",
                callback_data=f"trf_{email}"
            )
        ])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await send_telegram(
        chat_id,
        "🎯 *Select the Mail ID you want to transfer:*",
        context,
        reply_markup=reply_markup
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular messages"""
    text = update.message.text
    chat_id = update.effective_chat.id
    
    if text == "📧 Generate Mail":
        await generate_mail(update, context)
    elif text == "📊 Dashboard":
        await dashboard(update, context)
    elif text == "📜 History":
        await history(update, context)
    elif text == "💳 Add Credits":
        await add_credits(update, context)
    elif text == "🔄 Transfer Mail":
        await transfer_mail(update, context)
    elif text.startswith("/accept "):
        await accept_transfer(update, context)

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle payment screenshot"""
    chat_id = update.effective_chat.id
    file_id = update.message.photo[-1].file_id
    
    # Send to admin for approval
    keyboard = [[InlineKeyboardButton("✅ Approve", callback_data=f"pay_ok_{chat_id}")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await context.bot.send_photo(
        chat_id=ADMIN_ID,
        photo=file_id,
        caption=f"🚨 *PAYMENT* from {chat_id}",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=reply_markup
    )
    
    await send_telegram(chat_id, "⏳ Verifying...", context)

async def accept_transfer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Accept mail transfer"""
    chat_id = update.effective_chat.id
    text = update.message.text
    
    # Extract code
    input_code = text.replace("/accept ", "").strip()
    
    # Find transfer request
    giver = query_db(
        "SELECT telegram_id, pending_transfer_mail FROM users WHERE transfer_code = %s",
        (input_code,),
        fetch_one=True
    )
    
    if giver:
        mail = giver['pending_transfer_mail']
        old_owner = giver['telegram_id']
        
        # Extract prefix
        prefix = mail.replace(f"@{DOMAIN}", "")
        
        # Move mail
        query_db(
            "UPDATE users SET email_prefix = %s, transfer_code = NULL, pending_transfer_mail = NULL WHERE telegram_id = %s",
            (prefix, chat_id)
        )
        query_db(
            "INSERT INTO mail_history (telegram_id, email_address) VALUES (%s, %s)",
            (chat_id, mail)
        )
        
        # Clear from old owner
        query_db(
            "UPDATE users SET email_prefix = NULL WHERE telegram_id = %s",
            (old_owner,)
        )
        query_db(
            "DELETE FROM mail_history WHERE telegram_id = %s AND email_address = %s",
            (old_owner, mail)
        )
        
        await send_telegram(chat_id, f"✅ Success! You now own: {mail}", context)
        await send_telegram(old_owner, f"📤 Transfer Complete! {mail} has been moved.", context)
    else:
        await send_telegram(chat_id, "❌ Invalid code.", context)

async def callback_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback queries (inline buttons)"""
    query = update.callback_query
    data = query.data
    chat_id = query.from_user.id
    
    # Transfer logic
    if data.startswith("trf_"):
        mail_to_move = data.replace("trf_", "")
        code = random.randint(111111, 999999)
        
        query_db(
            "UPDATE users SET transfer_code = %s, pending_transfer_mail = %s WHERE telegram_id = %s",
            (code, mail_to_move, chat_id)
        )
        
        message = f"🔄 *Transfer Code for* {mail_to_move}\n\nCode: {code}\n\nReceiver must type: /accept {code}"
        await send_telegram(chat_id, message, context)
    
    # Payment approval
    elif data.startswith("pay_ok_"):
        user_id = int(data.replace("pay_ok_", ""))
        
        query_db(
            "UPDATE users SET credits = credits + 100 WHERE telegram_id = %s",
            (user_id,)
        )
        
        await send_telegram(user_id, "✅ *Payment Approved!* 100 Credits added.", context)
        await send_telegram(ADMIN_ID, f"✅ Credited {user_id}.", context)
    
    await query.answer()

# ============================================
# 6. MAIN APPLICATION
# ============================================

def main():
    """Start the bot"""
    # Create application
    app = Application.builder().token(BOT_TOKEN).build()
    
    # Add handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("accept", accept_transfer))
    app.add_handler(MessageHandler(None, handle_message))
    app.add_handler(MessageHandler(None, handle_photo))
    app.add_handler(CallbackQueryHandler(callback_query_handler))
    
    logger.info("Bot started successfully")
    
    # Start polling
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    # Check if handling email (stdin has data)
    if not sys.stdin.isatty():
        handle_email_forwarding()
    else:
        main()
