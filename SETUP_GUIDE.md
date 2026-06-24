# Telegram Mail Bot - Python Conversion Guide

## Overview
This is a complete conversion of the PHP Telegram bot to Python. The bot manages email addresses with a credit system, payment verification, and mail transfer functionality.

## Key Features
- 📧 Generate temporary email addresses
- 💰 Credit-based system with UPI payments
- 🔄 Transfer mail between users
- 📊 Dashboard with user statistics
- 📜 Mail history tracking
- 💳 Payment verification with admin approval
- 📩 Email forwarding to Telegram

## Installation

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Database Setup
Ensure MySQL is running with the following tables:

```sql
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    telegram_id BIGINT UNIQUE,
    email_prefix VARCHAR(255),
    credits INT DEFAULT 0,
    transfer_code INT,
    pending_transfer_mail VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE mail_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    telegram_id BIGINT,
    email_address VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id)
);
```

### 3. Configuration
Update these values in `bot.py`:

```python
DB_CONFIG = {
    "host": "localhost",
    "user": "indiasal_mailbot",
    "password": "Mohit@54321",
    "database": "indiasal_mailbot"
}

BOT_TOKEN = "your_bot_token_here"
ADMIN_ID = 5341531335
DOMAIN = "sakky.world"
UPI_ID = "your_upi_id_here"
```

## Running the Bot

### Option 1: Direct Polling (Recommended for Testing)
```bash
python3 bot.py
```

### Option 2: With Systemd Service
Create `/etc/systemd/system/telegram-bot.service`:

```ini
[Unit]
Description=Telegram Mail Bot
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/bot
ExecStart=/usr/bin/python3 /path/to/bot/bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Then run:
```bash
sudo systemctl daemon-reload
sudo systemctl start telegram-bot
sudo systemctl enable telegram-bot
```

### Option 3: Email Forwarding (Postfix Integration)
For email forwarding, create `/etc/postfix/transport`:

```
@sakky.world    telegram_bot:[localhost]
```

Create a pipe script `/usr/local/bin/telegram-bot-pipe`:

```bash
#!/bin/bash
python3 /path/to/bot/bot.py
```

## Major Changes from PHP

### 1. **Database Connection**
- PHP: `mysqli` with direct query strings
- Python: `mysql.connector` with parameterized queries (safer against SQL injection)

### 2. **Telegram API**
- PHP: Direct HTTP requests using `file_get_contents()`
- Python: `python-telegram-bot` library (more robust, better error handling)

### 3. **Email Handling**
- PHP: `quoted_printable_decode()` and regex for extraction
- Python: Standard `re` module (compatible approach)

### 4. **Async/Await**
- The Python version uses async handlers for non-blocking operations
- Better performance under high load

### 5. **Error Handling**
- Added comprehensive logging with `logging` module
- Better exception handling throughout

## Command Reference

### User Commands
| Command | Action |
|---------|--------|
| `/start` | Initialize bot and show menu |
| `/accept <code>` | Accept mail transfer |
| `📧 Generate Mail` | Create new email address (costs 10 credits) |
| `📊 Dashboard` | View credits and active mail |
| `📜 History` | View all generated emails (last 10) |
| `💳 Add Credits` | Show UPI QR code for payment |
| `🔄 Transfer Mail` | Transfer email to another user |

### Admin Commands
- Send payment screenshot for verification
- Approve/reject with inline buttons

## Database Queries Used

### Select Operations
```python
# Get user by Telegram ID
SELECT credits, email_prefix FROM users WHERE telegram_id = %s

# Get mail history
SELECT email_address FROM mail_history WHERE telegram_id = %s ORDER BY id DESC LIMIT 10

# Find transfer request
SELECT telegram_id, pending_transfer_mail FROM users WHERE transfer_code = %s
```

### Insert Operations
```python
# Add new user
INSERT IGNORE INTO users (telegram_id, credits) VALUES (%s, 0)

# Add to mail history
INSERT INTO mail_history (telegram_id, email_address) VALUES (%s, %s)
```

### Update Operations
```python
# Update credits and email prefix
UPDATE users SET email_prefix = %s, credits = credits - 10 WHERE telegram_id = %s

# Set transfer code
UPDATE users SET transfer_code = %s, pending_transfer_mail = %s WHERE telegram_id = %s
```

## Security Notes

⚠️ **Important Security Improvements Made:**
1. ✅ All database queries use parameterized statements (prevents SQL injection)
2. ✅ Async operations prevent blocking attacks
3. ✅ Added logging for audit trail
4. ✅ Token and credentials should be moved to environment variables

### Recommended Improvements:
```python
import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_PASSWORD = os.getenv("DB_PASSWORD")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
```

Create `.env` file:
```
BOT_TOKEN=your_token
DB_PASSWORD=your_password
ADMIN_ID=5341531335
```

## Logging

Logs are sent to console with timestamps. To save to file:

```python
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)
```

## Troubleshooting

### Database Connection Failed
- Check MySQL is running: `sudo service mysql status`
- Verify credentials in `DB_CONFIG`
- Check user permissions: `GRANT ALL ON indiasal_mailbot.* TO 'indiasal_mailbot'@'localhost';`

### Bot Not Responding
- Verify `BOT_TOKEN` is correct
- Check internet connection
- Review logs for errors

### Email Forwarding Not Working
- Ensure Postfix is configured correctly
- Check pipe script permissions: `chmod +x /usr/local/bin/telegram-bot-pipe`
- Test with: `echo "test@sakky.world" | python3 bot.py`

## Performance Optimization

For production use:
1. Use webhook instead of polling (more efficient)
2. Add connection pooling for database
3. Implement caching for frequently accessed data
4. Monitor resource usage with `top` or `htop`

```python
# Example webhook setup (optional)
from telegram.ext import Application

app = Application.builder().token(BOT_TOKEN).build()
app.run_webhook(
    listen="0.0.0.0",
    port=8443,
    url_path="webhook",
    webhook_url=f"https://yourdomain.com/webhook"
)
```

## License & Credits
Converted from PHP to Python with improved security and error handling.
