# 💰 Cash Count Bot

Telegram bot for tracking income, expenses, and debts.

## Features

- 💰 **Income tracking** - Add and view income entries with descriptions
- 💸 **Expense tracking** - Log expenses with reasons
- 📋 **Debt management** - Track who owes you money and mark debts as returned
- 📊 **Balance overview** - View your current balance (income - expenses)
- 📝 **History** - View last 10 income/expense entries

## Tech Stack

- **Python 3.9+**
- **aiogram 3.x** - Telegram Bot Framework
- **aiosqlite** - Async SQLite database
- **pydantic-settings** - Configuration management

## Setup

1. **Clone or copy the project**

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Get Bot Token**
   - Open Telegram and message [@BotFather](https://t.me/BotFather)
   - Send `/newbot` and follow the instructions
   - Copy your bot token

5. **Configure environment**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and add your bot token:
   ```
   BOT_TOKEN=your_bot_token_here
   DATABASE_PATH=./data/cash_bot.db
   LOG_LEVEL=INFO
   ```

6. **Run the bot**
   ```bash
   python main.py
   ```

## Usage

After starting the bot, message it on Telegram and use the `/start` command. You'll see a menu with buttons:

| Button | Description |
|--------|-------------|
| 💰 Доход | Add income (amount + optional description) |
| 💸 Расход | Add expense (amount + reason required) |
| 📋 Долги | Manage debts (add, mark returned, view all) |
| 📊 Баланс | View current balance |
| 📝 История доходов | View last 10 income entries |
| 📝 История расходов | View last 10 expense entries |

## Project Structure

```
cash_count_bot/
├── main.py                 # Bot entry point
├── requirements.txt        # Python dependencies
├── .env.example           # Environment variables template
├── .gitignore             # Git ignore rules
├── src/
│   ├── config.py          # Settings configuration
│   ├── database/
│   │   ├── database.py    # Database class & models
│   │   └── models/        # (for future expansion)
│   ├── handlers/
│   │   ├── common.py      # /start, /help, /cancel
│   │   ├── income.py      # Income handlers
│   │   ├── expense.py     # Expense handlers
│   │   ├── debt.py        # Debt handlers
│   │   └── balance.py     # Balance handler
│   ├── keyboards/
│   │   └── keyboards.py   # Reply & inline keyboards
│   └── utils/             # (for future expansion)
└── tests/                 # (for future tests)
```

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Start the bot and show main menu |
| `/help` | Show help message |
| `/cancel` | Cancel current action |
