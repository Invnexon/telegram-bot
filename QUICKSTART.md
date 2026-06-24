# Quick Start Guide - Python Telegram Mail Bot

## 🚀 5 Minute Setup

### Step 1: Install Python (if needed)
```bash
# Check if Python 3 is installed
python3 --version

# If not, install it:
# Ubuntu/Debian
sudo apt-get install python3 python3-pip

# macOS
brew install python3

# Windows
# Download from https://www.python.org/downloads/
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt

# Or install individually:
pip install python-telegram-bot==21.0.1
pip install mysql-connector-python==8.2.0
pip install requests==2.31.0
```

### Step 3: Set Up Environment Variables

**Option A: Using .env file (Recommended)**
```bash
# Copy template to actual .env
cp .env.template .env

# Edit .env with your values
nano .env
```

Or manually create `.env`:
```
DB_HOST=localhost
DB_USER=indiasal_mailbot
DB_PASSWORD=your_password
DB_NAME=indiasal_mailbot
BOT_TOKEN=your_bot_token
ADMIN_ID=your_admin_id
DOMAIN=sakky.world
UPI_ID=your_upi_id
```

**Option B: Hardcoded (Less secure)**
Edit `bot.py` lines 35-45 with your values.

### Step 4: Test Database Connection
```bash
python3 << 'EOF'
import mysql.connector

config = {
    'host': 'localhost',
    'user': 'indiasal_mailbot',
    'password': 'your_password',
    'database': 'indiasal_mailbot'
}

try:
    conn = mysql.connector.connect(**config)
    print("✅ Database connected successfully!")
    conn.close()
except Exception as e:
    print(f"❌ Connection failed: {e}")
EOF
```

### Step 5: Run the Bot
```bash
# Using standard version (hardcoded config)
python3 bot.py

# Using secure version (environment variables)
python3 bot_secure.py
```

You should see:
```
====================================================
Telegram Mail Bot Started
====================================================
Domain: sakky.world
Admin ID: 5341531335
Debug Mode: False
```

---

## ✅ Testing Your Bot

### Test 1: Send /start Command
1. Open Telegram
2. Search for your bot username
3. Send `/start`
4. You should see the main menu with buttons

### Test 2: Generate Mail
1. Click "📧 Generate Mail"
2. Should see "📧 *Created:* user123@sakky.world"

### Test 3: View Dashboard
1. Click "📊 Dashboard"
2. Should show credits and active email

---

## 🔧 Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'telegram'"
**Solution:**
```bash
pip install python-telegram-bot
```

### Issue: "Database connection failed"
**Solution:**
```bash
# Check MySQL is running
sudo service mysql status

# Or on macOS:
brew services list | grep mysql

# Check credentials in .env or bot.py
```

### Issue: "BOT_TOKEN environment variable is not set"
**Solution:**
```bash
# Make sure .env file exists and is in same directory as bot.py
ls -la .env

# If using bot_secure.py, install python-dotenv:
pip install python-dotenv
```

### Issue: Bot doesn't respond to commands
**Solution:**
```bash
# 1. Check bot is running (should show "Starting polling...")
# 2. Verify BOT_TOKEN is correct
# 3. Check bot has webhook/polling enabled in BotFather
# 4. Check logs for errors (if DEBUG_MODE=true)
```

---

## 📊 Bot Versions Comparison

### Standard Version (`bot.py`)
- ✅ Simpler setup
- ✅ Hardcoded credentials
- ❌ Less secure
- **Best for:** Development, testing

### Secure Version (`bot_secure.py`)
- ✅ Environment variables (safer)
- ✅ Enhanced logging
- ✅ Better error handling
- ❌ Requires python-dotenv
- **Best for:** Production, shared servers

---

## 🎯 Essential Commands Reference

| Command | What It Does |
|---------|-------------|
| `/start` | Initialize bot, show menu |
| `/accept CODE` | Accept transferred mail |
| `📧 Generate Mail` | Create new email (costs 10 credits) |
| `📊 Dashboard` | View credits and active mail |
| `📜 History` | List all generated emails |
| `💳 Add Credits` | Show payment QR code |
| `🔄 Transfer Mail` | Transfer email to another user |

---

## 💡 Common Tasks

### Task: Change Bot Menu Items
Edit `start_command()` function around line 230:
```python
keyboard = [
    [KeyboardButton("📧 Generate Mail"), KeyboardButton("📊 Dashboard")],
    [KeyboardButton("📜 History"), KeyboardButton("💳 Add Credits")],
    [KeyboardButton("🔄 Transfer Mail")]
]
```

### Task: Change Mail Price
Edit `generate_mail()` function around line 260:
```python
if not user or user['credits'] < 10:  # Change 10 to desired cost
    # ...
    "UPDATE users SET credits = credits - 10..."  # Change 10 here too
```

### Task: Change Domain
Edit `.env`:
```
DOMAIN=yourdomain.com
```

Or edit `bot.py` line 43:
```python
DOMAIN = "yourdomain.com"
```

### Task: Enable Debug Logging
Edit `.env`:
```
DEBUG_MODE=true
LOG_LEVEL=DEBUG
```

---

## 🚀 Deployment Options

### Option 1: Run in Background (Linux)
```bash
# Using nohup
nohup python3 bot_secure.py > bot.log 2>&1 &

# Using screen
screen -S telegram-bot
python3 bot_secure.py
# Press Ctrl+A then D to detach

# Using tmux
tmux new-session -d -s telegram-bot
tmux send-keys -t telegram-bot "python3 bot_secure.py" Enter
```

### Option 2: Run as Service (Linux)
```bash
# Create service file
sudo nano /etc/systemd/system/telegram-bot.service
```

Paste this:
```ini
[Unit]
Description=Telegram Mail Bot
After=network.target mysql.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/home/user/telegram-bot
ExecStart=/usr/bin/python3 /home/user/telegram-bot/bot_secure.py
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
sudo systemctl status telegram-bot
```

---

## 📈 Monitoring

### Check Bot Status
```bash
# View service status
sudo systemctl status telegram-bot

# View last 50 lines of log
sudo journalctl -u telegram-bot -n 50 -f

# View nohup log
tail -f bot.log
```

### Monitor Resource Usage
```bash
# Find Python process
ps aux | grep python3

# Monitor memory/CPU
top -p [PID]

# Check database connections
mysql -u indiasal_mailbot -p
show processlist;
```

---

## 🔐 Security Checklist

Before going live:
- [ ] Use `bot_secure.py` (environment variables)
- [ ] Create `.env` file with secrets
- [ ] Add `.env` to `.gitignore`
- [ ] Change database password from default
- [ ] Change bot token if compromised
- [ ] Enable logs for audit trail
- [ ] Use HTTPS for webhook (if applicable)
- [ ] Restrict database user permissions
- [ ] Run bot as non-root user
- [ ] Regular backups of database

---

## 📞 Support & Help

### Get Your Telegram IDs
1. **Bot Token:** Ask @BotFather on Telegram
2. **Admin ID:** Send any message to your bot, check logs for `chat_id` or use @userinfobot

### Common Errors & Solutions
```
Error: "404 Not Found"
→ Check BOT_TOKEN is correct

Error: "Connection timeout"
→ Check internet connection, firewall

Error: "Access denied for user"
→ Check database password and username

Error: "Table doesn't exist"
→ Run database setup SQL script
```

### Get Bot Updates
```bash
# Check current version
git log --oneline -5

# Update to latest
git pull origin main
```

---

## Next Steps

1. ✅ Get bot working locally
2. ✅ Test all commands
3. ✅ Configure payment system
4. ✅ Set up email forwarding
5. ✅ Deploy to production
6. ✅ Monitor and maintain

---

## 🎓 Learning Resources

- **Telegram Bot API:** https://core.telegram.org/bots/api
- **Python Telegram Bot:** https://github.com/python-telegram-bot/python-telegram-bot
- **MySQL Connector:** https://dev.mysql.com/doc/connector-python/en/
- **Async Python:** https://realpython.com/async-io-python/

---

**Happy Botting!** 🤖

For detailed information, see:
- `SETUP_GUIDE.md` - Complete setup & configuration
- `PHP_TO_PYTHON_COMPARISON.md` - Differences from PHP version
- `.env.template` - Environment variable reference
