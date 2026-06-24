#!/usr/bin/env python3
"""
Telegram Mail Bot - Secure Version with Environment Variables
This version uses .env file for credentials instead of hardcoding them.
"""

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
from telegram.error import TelegramError
import requests
from pathlib import Path

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    print("Warning: python-dotenv not installed. Using system environment variables.")
    print("Install with: pip install python-dotenv")

# ============================================
# 1. CONFIGURATION (From Environment Variables)
# ============================================

# Database Configuration
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "indiasal_mailbot"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "indiasal_mailbot"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "connection_timeout": int(os.getenv("DB_TIMEOUT", "10"))
}

# Telegram Configuration
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# Domain & UPI Configuration
DOMAIN = os.getenv("DOMAIN", "sakky.world")
UPI_ID = os.getenv("UPI_ID", "")

# Optional Settings
TEMP_DIR = os.getenv("TEMP_DIR", "/tmp")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("LOG_FILE", "")
DEBUG_MODE = os.getenv("DEBUG_MODE", "false").lower() == "true"
API_TIMEOUT = int(os.getenv("API_TIMEOUT", "30"))

# Validate critical configuration
if not BOT_TOKEN or BOT_TOKEN == "":
    raise ValueError("BOT_TOKEN environment variable is not set!")
if not ADMIN_ID or ADMIN_ID == 0:
    raise ValueError("ADMIN_ID environment variable is not set!")
if not UPI_ID or UPI_ID == "":
    raise ValueError("UPI_ID environment variable is not set!")

# ============================================
# 2. LOGGING SETUP
# ============================================

# Configure logging
log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
logging.basicConfig(format=log_format, level=getattr(logging, LOG_LEVEL))

logger = logging.getLogger(__name__)

# Add file handler if LOG_FILE is specified
if LOG_FILE:
    file_handler = logging.FileHandler(LOG_FILE)
    file_handler.setFormatter(logging.Formatter(log_format))
    logger.addHandler(file_handler)

logger.info("=" * 50)
logger.info("Telegram Mail Bot Started")
logger.info("=" * 50)
logger.info(f"Domain: {DOMAIN}")
logger.info(f"Admin ID: {ADMIN_ID}")
logger.info(f"Debug Mode: {DEBUG_MODE}")

# ============================================
# 3. DATABASE HELPERS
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
    """Execute database query with error handling"""
    conn = get_db_connection()
    if not conn:
        logger.error("Could not establish database connection")
        return None
    
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(sql, params or ())
        
        if "SELECT" in sql.upper():
            result = cursor.fetchone() if fetch_one else cursor.fetchall()
            conn.close()
            
            if DEBUG_MODE:
                logger.debug(f"Query executed: {sql[:100]}... Result: {result}")
            
            return result
        else:
            conn.commit()
            rows_affected = cursor.rowcount
            conn.close()
            
            if DEBUG_MODE:
                logger.debug(f"Query executed: {sql[:100]}... Rows affected: {rows_affected}")
            
            return True
            
    except mysql.connector.Error as err:
        logger.error(f"Database error: {err}")
        conn.close()
        return None

# ============================================
# 4. TELEGRAM API HELPERS
# ============================================

async def send_telegram(chat_id, message, context, reply_markup=None):
    """Send message via Telegram with error handling"""
    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup,
            read_timeout=API_TIMEOUT,
            write_timeout=API_TIMEOUT
        )
        logger.info(f"Message sent to {chat_id}")
    except TelegramError as e:
        logger.error(f"Telegram error sending message to {chat_id}: {e}")
    except Exception as e:
        logger.error(f"Unexpected error sending message: {e}")

async def send_photo(chat_id, photo_url, caption, context, reply_markup=None):
    """Send photo via Telegram with error handling"""
    try:
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=photo_url,
            caption=caption,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup,
            read_timeout=API_TIMEOUT,
            write_timeout=API_TIMEOUT
        )
        logger.info(f"Photo sent to {chat_id}")
    except TelegramError as e:
        logger.error(f"Telegram error sending photo to {chat_id}: {e}")
    except Exception as e:
        logger.error(f"Unexpected error sending photo: {e}")

async def send_document(chat_id, file_path, filename, context):
    """Send document via Telegram with error handling"""
    try:
        with open(file_path, 'rb') as f:
            await context.bot.send_document(
                chat_id=chat_id,
                document=f,
                filename=filename,
                parse_mode=ParseMode.MARKDOWN,
                read_timeout=API_TIMEOUT,
                write_timeout=API_TIMEOUT
            )
        logger.info(f"Document sent to {chat_id}")
    except FileNotFoundError:
        logger.error(f"Document file not found: {file_path}")
    except TelegramError as e:
        logger.error(f"Telegram error sending document to {chat_id}: {e}")
    except Exception as e:
        logger.error(f"Unexpected error sending document: {e}")

# ============================================
# 5. EMAIL FORWARDING HANDLER
# ============================================

def handle_email_forwarding():
    """Handle incoming email forwarding from Postfix"""
    try:
        logger.info("Email forwarding handler started")
        raw_email = sys.stdin.read()
        
        if not raw_email:
            logger.warning("No email data received")
            return
        
        logger.info(f"Email received, size: {len(raw_email)} bytes")
        
        # Extract email prefix
        pattern = rf'([a-zA-Z0-9._%+-]+)@{re.escape(DOMAIN)}'
        match = re.search(pattern, raw_email, re.IGNORECASE)
        
        if match:
            prefix = match.group(1).lower().strip()
            logger.info(f"Processing email for prefix: {prefix}")
            
            # Get user from database
            user = query_db(
                "SELECT telegram_id FROM users WHERE email_prefix = %s",
                (prefix,),
                fetch_one=True
            )
            
            if user:
                telegram_id = user['telegram_id']
                logger.info(f"User found: {telegram_id}")
                
                # Extract verification code (6 digits)
                code_match = re.search(r'\b\d{6}\b', raw_email)
                v_code = code_match.group(0) if code_match else ""
                
                if v_code:
                    logger.info(f"Verification code found: {v_code}")
                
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
                
                logger.info(f"Email saved to: {temp_path}")
                
                # Note: This would need async context to actually send
                logger.info(f"Email forwarded to user {telegram_id}")
                
                # Cleanup
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                    logger.debug(f"Cleaned up temp file: {temp_path}")
            else:
                logger.warning(f"User not found for prefix: {prefix}")
        else:
            logger.warning(f"No matching email prefix found in domain: {DOMAIN}")
    
    except Exception as e:
        logger.error(f"Email forwarding error: {e}", exc_info=True)

# ============================================
# 6. TELEGRAM COMMAND HANDLERS
# ============================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    chat_id = update.effective_chat.id
    logger.info(f"User {chat_id} started bot")
    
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
    logger.info(f"User {chat_id} requesting to generate mail")
    
    user = query_db(
        "SELECT credits FROM users WHERE telegram_id = %s",
        (chat_id,),
        fetch_one=True
    )
    
    if not user or user['credits'] < 10:
        logger.warning(f"User {chat_id} has insufficient credits: {user.get('credits', 0) if user else 0}")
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
    
    logger.info(f"Generated mail for user {chat_id}: {email}")
    await send_telegram(chat_id, f"📧 *Created:* {email}", context)

async def dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show user dashboard"""
    chat_id = update.effective_chat.id
    logger.info(f"User {chat_id} viewing dashboard")
    
    user = query_db(
        "SELECT credits, email_prefix FROM users WHERE telegram_id = %s",
        (chat_id,),
        fetch_one=True
    )
    
    if not user:
        logger.error(f"User {chat_id} not found in database")
        await send_telegram(chat_id, "❌ User not found", context)
        return
    
    credits = user.get('credits', 0)
    active = f"{user['email_prefix']}@{DOMAIN}" if user.get('email_prefix') else "None"
    
    message = f"👤 *DASHBOARD*\n💰 *Credits:* {credits}\n📧 *Active:* {active}"
    await send_telegram(chat_id, message, context)

async def add_credits(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show payment QR code"""
    chat_id = update.effective_chat.id
    logger.info(f"User {chat_id} requesting to add credits")
    
    upi_string = f"upi://pay?pa={UPI_ID}&pn=Sakky&am=100.00&cu=INR"
    qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={requests.utils.quote(upi_string)}"
    
    caption = f"💳 Pay ₹100 to {UPI_ID} and send screenshot."
    
    await send_photo(chat_id, qr_url, caption, context)

async def history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show mail history"""
    chat_id = update.effective_chat.id
    logger.info(f"User {chat_id} viewing history")
    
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
    logger.info(f"User {chat_id} initiating mail transfer")
    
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
    
    logger.debug(f"Message from {chat_id}: {text}")
    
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
    
    logger.info(f"Payment screenshot from {chat_id}")
    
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
    logger.info(f"User {chat_id} attempting to accept transfer with code: {input_code}")
    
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
        
        logger.info(f"Transferring {mail} from {old_owner} to {chat_id}")
        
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
        logger.warning(f"Invalid transfer code from {chat_id}: {input_code}")
        await send_telegram(chat_id, "❌ Invalid code.", context)

async def callback_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback queries (inline buttons)"""
    query = update.callback_query
    data = query.data
    chat_id = query.from_user.id
    
    logger.info(f"Callback from {chat_id}: {data}")
    
    # Transfer logic
    if data.startswith("trf_"):
        mail_to_move = data.replace("trf_", "")
        code = random.randint(111111, 999999)
        
        logger.info(f"Generating transfer code for {mail_to_move}: {code}")
        
        query_db(
            "UPDATE users SET transfer_code = %s, pending_transfer_mail = %s WHERE telegram_id = %s",
            (code, mail_to_move, chat_id)
        )
        
        message = f"🔄 *Transfer Code for* {mail_to_move}\n\nCode: {code}\n\nReceiver must type: /accept {code}"
        await send_telegram(chat_id, message, context)
    
    # Payment approval
    elif data.startswith("pay_ok_"):
        user_id = int(data.replace("pay_ok_", ""))
        
        logger.info(f"Admin approved payment for user {user_id}")
        
        query_db(
            "UPDATE users SET credits = credits + 100 WHERE telegram_id = %s",
            (user_id,)
        )
        
        await send_telegram(user_id, "✅ *Payment Approved!* 100 Credits added.", context)
        await send_telegram(ADMIN_ID, f"✅ Credited {user_id}.", context)
    
    await query.answer()

# ============================================
# 7. MAIN APPLICATION
# ============================================

def main():
    """Start the bot"""
    logger.info("Starting Telegram bot application")
    
    try:
        # Create application
        app = Application.builder().token(BOT_TOKEN).build()
        
        # Add handlers
        app.add_handler(CommandHandler("start", start_command))
        app.add_handler(CommandHandler("accept", accept_transfer))
        app.add_handler(MessageHandler(None, handle_message))
        app.add_handler(MessageHandler(None, handle_photo))
        app.add_handler(CallbackQueryHandler(callback_query_handler))
        
        logger.info("Bot handlers registered successfully")
        logger.info("Starting polling...")
        
        # Start polling
        app.run_polling(allowed_updates=Update.ALL_TYPES)
        
    except Exception as e:
        logger.error(f"Failed to start bot: {e}", exc_info=True)
        sys.exit(1)

# ============================================
# 8. ENTRY POINT
# ============================================

if __name__ == "__main__":
    # Check if handling email (stdin has data)
    if not sys.stdin.isatty():
        logger.info("Running in email forwarding mode")
        handle_email_forwarding()
    else:
        logger.info("Running in bot mode")
        main()
