#!/usr/bin/env python3
# Korn YERNG bot - SQL Database + Weather focused

import os
import datetime
import requests
import json
from typing import Dict, Optional
import mysql.connector
from mysql.connector import Error
import asyncio

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

# ---------------- CONFIG ----------------
TOKEN = os.environ.get("TELEGRAM_TOKEN", "8080309470:AAHTW7NnF54IfqIi83x7luMbRfxRmcN43n4")
WEATHER_API_KEY = os.environ.get("WEATHER_API_KEY", "3ce08f8e1de8bdaf8602c561b8a9b6c8")

# Database Configuration (Namecheap MySQL)
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'database': os.environ.get('DB_NAME', 'kornblvj_korn'),
    'user': os.environ.get('DB_USER', 'kornblvj_korn'),
    'password': os.environ.get('DB_PASSWORD', 'Korn9080!@#')
}

# Admin list
ADMINS = [1648793470]

# ---------------- DATABASE FUNCTIONS ----------------
def create_connection():
    """Create database connection"""
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

def init_database():
    """Initialize database tables"""
    connection = create_connection()
    if connection is None:
        return False
    
    try:
        cursor = connection.cursor()
        
        # Create users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                telegram_id VARCHAR(50) UNIQUE NOT NULL,
                username VARCHAR(100),
                first_name VARCHAR(100),
                last_name VARCHAR(100),
                is_paid BOOLEAN DEFAULT FALSE,
                payment_date DATE,
                subscription_end DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
        """)
        
        # Create user_settings table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                default_city VARCHAR(100),
                units VARCHAR(10) DEFAULT 'metric',
                language VARCHAR(10) DEFAULT 'en',
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        # Create activity_log table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS activity_log (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                action VARCHAR(100),
                details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        
        connection.commit()
        print("Database initialized successfully")
        return True
        
    except Error as e:
        print(f"Error initializing database: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def add_or_update_user(telegram_id: str, username: str, first_name: str, last_name: str = ""):
    """Add or update user in database"""
    connection = create_connection()
    if connection is None:
        return False
    
    try:
        cursor = connection.cursor()
        
        # Check if user exists
        cursor.execute("SELECT id FROM users WHERE telegram_id = %s", (telegram_id,))
        result = cursor.fetchone()
        
        if result:
            # Update existing user
            cursor.execute("""
                UPDATE users 
                SET username = %s, first_name = %s, last_name = %s, last_active = NOW()
                WHERE telegram_id = %s
            """, (username, first_name, last_name, telegram_id))
            user_id = result[0]
        else:
            # Insert new user
            cursor.execute("""
                INSERT INTO users (telegram_id, username, first_name, last_name)
                VALUES (%s, %s, %s, %s)
            """, (telegram_id, username, first_name, last_name))
            user_id = cursor.lastrowid
            
            # Create default settings for new user
            cursor.execute("""
                INSERT INTO user_settings (user_id)
                VALUES (%s)
            """, (user_id,))
        
        connection.commit()
        
        # Log the action
        log_activity(user_id, "user_login", f"User logged in: {first_name}")
        
        return True
        
    except Error as e:
        print(f"Error adding/updating user: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def get_user_status(telegram_id: str):
    """Get user payment status"""
    connection = create_connection()
    if connection is None:
        return False
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT u.*, us.default_city, us.units, us.language
            FROM users u
            LEFT JOIN user_settings us ON u.id = us.user_id
            WHERE u.telegram_id = %s
        """, (telegram_id,))
        
        user = cursor.fetchone()
        return user
        
    except Error as e:
        print(f"Error getting user status: {e}")
        return None
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def update_payment_status(telegram_id: str, is_paid: bool, days: int = 30):
    """Update user payment status"""
    connection = create_connection()
    if connection is None:
        return False
    
    try:
        cursor = connection.cursor()
        
        if is_paid:
            cursor.execute("""
                UPDATE users 
                SET is_paid = TRUE, 
                    payment_date = CURDATE(),
                    subscription_end = DATE_ADD(CURDATE(), INTERVAL %s DAY)
                WHERE telegram_id = %s
            """, (days, telegram_id))
        else:
            cursor.execute("""
                UPDATE users 
                SET is_paid = FALSE,
                    subscription_end = NULL
                WHERE telegram_id = %s
            """, (telegram_id,))
        
        connection.commit()
        
        # Get user ID for logging
        cursor.execute("SELECT id FROM users WHERE telegram_id = %s", (telegram_id,))
        user = cursor.fetchone()
        if user:
            action = "payment_approved" if is_paid else "payment_revoked"
            log_activity(user[0], action, f"Payment status: {is_paid}")
        
        return True
        
    except Error as e:
        print(f"Error updating payment status: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def get_all_users():
    """Get all users from database"""
    connection = create_connection()
    if connection is None:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT telegram_id, username, first_name, last_name, 
                   is_paid, payment_date, subscription_end,
                   created_at, last_active
            FROM users
            ORDER BY created_at DESC
        """)
        
        users = cursor.fetchall()
        return users
        
    except Error as e:
        print(f"Error getting all users: {e}")
        return []
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def update_user_setting(telegram_id: str, setting: str, value: str):
    """Update user setting"""
    connection = create_connection()
    if connection is None:
        return False
    
    try:
        cursor = connection.cursor()
        
        # Get user ID
        cursor.execute("SELECT id FROM users WHERE telegram_id = %s", (telegram_id,))
        user = cursor.fetchone()
        if not user:
            return False
        
        user_id = user[0]
        
        # Update setting
        if setting in ['default_city', 'units', 'language']:
            cursor.execute(f"""
                UPDATE user_settings 
                SET {setting} = %s
                WHERE user_id = %s
            """, (value, user_id))
        
        connection.commit()
        
        # Log the action
        log_activity(user_id, "setting_update", f"{setting} changed to {value}")
        
        return True
        
    except Error as e:
        print(f"Error updating user setting: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def log_activity(user_id: int, action: str, details: str = ""):
    """Log user activity"""
    connection = create_connection()
    if connection is None:
        return False
    
    try:
        cursor = connection.cursor()
        cursor.execute("""
            INSERT INTO activity_log (user_id, action, details)
            VALUES (%s, %s, %s)
        """, (user_id, action, details))
        
        connection.commit()
        return True
        
    except Error as e:
        print(f"Error logging activity: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

def delete_user(telegram_id: str):
    """Delete user from database"""
    connection = create_connection()
    if connection is None:
        return False
    
    try:
        cursor = connection.cursor()
        
        # Get user ID for logging before deletion
        cursor.execute("SELECT id FROM users WHERE telegram_id = %s", (telegram_id,))
        user = cursor.fetchone()
        
        if user:
            # Log deletion
            log_activity(user[0], "user_deleted", f"User deleted by admin")
            
            # Delete user (cascade will delete related records)
            cursor.execute("DELETE FROM users WHERE telegram_id = %s", (telegram_id,))
        
        connection.commit()
        return True
        
    except Error as e:
        print(f"Error deleting user: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

# ---------------- WEATHER FUNCTIONS ----------------
def get_weather(city: str, units: str = 'metric'):
    """Get weather data from OpenWeather API"""
    base_url = "http://api.openweathermap.org/data/2.5/weather"
    
    params = {
        'q': city,
        'appid': WEATHER_API_KEY,
        'units': units,
        'lang': 'en'
    }
    
    try:
        response = requests.get(base_url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if data.get('cod') != 200:
            return None
        
        # Extract relevant weather data
        weather_info = {
            'city': data['name'],
            'country': data['sys']['country'],
            'temperature': round(data['main']['temp']),
            'feels_like': round(data['main']['feels_like']),
            'humidity': data['main']['humidity'],
            'pressure': data['main']['pressure'],
            'description': data['weather'][0]['description'].title(),
            'icon': data['weather'][0]['icon'],
            'wind_speed': data['wind']['speed'],
            'wind_deg': data['wind'].get('deg', 0),
            'clouds': data['clouds']['all'],
            'sunrise': datetime.datetime.fromtimestamp(data['sys']['sunrise']).strftime('%H:%M'),
            'sunset': datetime.datetime.fromtimestamp(data['sys']['sunset']).strftime('%H:%M')
        }
        
        return weather_info
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching weather: {e}")
        return None
    except (KeyError, ValueError) as e:
        print(f"Error parsing weather data: {e}")
        return None

def get_weather_forecast(city: str, units: str = 'metric'):
    """Get 5-day weather forecast"""
    base_url = "http://api.openweathermap.org/data/2.5/forecast"
    
    params = {
        'q': city,
        'appid': WEATHER_API_KEY,
        'units': units,
        'cnt': 40  # 5 days * 8 forecasts per day
    }
    
    try:
        response = requests.get(base_url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if data.get('cod') != '200':
            return None
        
        # Process forecast data
        forecasts = []
        for item in data['list']:
            forecast_time = datetime.datetime.fromtimestamp(item['dt'])
            
            # Only include noon forecasts (12:00) for simplicity
            if forecast_time.hour == 12:
                forecast = {
                    'date': forecast_time.strftime('%Y-%m-%d'),
                    'day': forecast_time.strftime('%A'),
                    'temperature': round(item['main']['temp']),
                    'description': item['weather'][0]['description'].title(),
                    'icon': item['weather'][0]['icon'],
                    'humidity': item['main']['humidity'],
                    'wind_speed': item['wind']['speed']
                }
                forecasts.append(forecast)
                
                # Limit to 5 days
                if len(forecasts) >= 5:
                    break
        
        return forecasts[:5]  # Ensure only 5 days
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching forecast: {e}")
        return None

def format_weather_message(weather_data, units: str = 'metric'):
    """Format weather data into a readable message"""
    if not weather_data:
        return "❌ Could not fetch weather data. Please try again."
    
    temp_unit = "°C" if units == 'metric' else "°F"
    speed_unit = "m/s" if units == 'metric' else "mph"
    
    # Weather emoji mapping
    emoji_map = {
        'clear': '☀️',
        'clouds': '☁️',
        'rain': '🌧️',
        'drizzle': '🌦️',
        'thunderstorm': '⛈️',
        'snow': '❄️',
        'mist': '🌫️',
        'fog': '🌫️',
        'haze': '🌫️'
    }
    
    # Find appropriate emoji
    weather_emoji = '🌤️'  # default
    for key, emoji in emoji_map.items():
        if key in weather_data['description'].lower():
            weather_emoji = emoji
            break
    
    message = f"""
{weather_emoji} *Weather in {weather_data['city']}, {weather_data['country']}*

🌡️ Temperature: *{weather_data['temperature']}{temp_unit}*
   Feels like: *{weather_data['feels_like']}{temp_unit}*

📝 Conditions: *{weather_data['description']}*

💧 Humidity: *{weather_data['humidity']}%*
🌬️ Wind: *{weather_data['wind_speed']} {speed_unit}*
☁️ Clouds: *{weather_data['clouds']}%*

🌅 Sunrise: *{weather_data['sunrise']}*
🌇 Sunset: *{weather_data['sunset']}*
    
📍 *Location:* {weather_data['city']}, {weather_data['country']}
"""
    
    return message

# ---------------- HELPER FUNCTIONS ----------------
def escape_md(text: str) -> str:
    """Escape Markdown characters"""
    if not text:
        return ""
    text = text.replace("\\", "\\\\")
    for ch in "_*[]()~`>#+-=|{}.!/":
        text = text.replace(ch, f"\\{ch}")
    return text

def is_admin(user_id: int) -> bool:
    """Check if user is admin"""
    return user_id in ADMINS

# ---------------- TELEGRAM COMMANDS ----------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    user = update.effective_user
    chat_id = update.effective_chat.id
    
    # Add/update user in database
    add_or_update_user(
        str(user.id),
        user.username or "",
        user.first_name or "",
        user.last_name or ""
    )
    
    # Get user status
    user_data = get_user_status(str(user.id))
    
    # Create main menu
    keyboard = [
        [InlineKeyboardButton("🌤️ Get Weather", callback_data='weather')],
        [InlineKeyboardButton("📍 Set Default City", callback_data='set_city')],
        [InlineKeyboardButton("⚙️ Settings", callback_data='settings')]
    ]
    
    # Add admin buttons if user is admin
    if is_admin(user.id):
        keyboard.append([InlineKeyboardButton("👥 User Management", callback_data='admin_users')])
        keyboard.append([InlineKeyboardButton("📊 Statistics", callback_data='admin_stats')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    welcome_text = f"""
👋 Welcome *{escape_md(user.first_name or 'User')}*!

I'm Korn YERNG Bot, your personal assistant for:
• 🌤️ Weather information
• 👤 User management
• 📊 Statistics

Your subscription status: *{'✅ Active' if user_data and user_data['is_paid'] else '❌ Inactive'}*

Choose an option below:
"""
    
    await update.message.reply_text(
        escape_md(welcome_text),
        reply_markup=reply_markup,
        parse_mode="MarkdownV2"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command"""
    help_text = """
📖 *Available Commands:*

/start - Start the bot and show main menu
/help - Show this help message
/weather <city> - Get weather for a specific city
/set_city <city> - Set your default city for weather
/settings - Open settings menu
/status - Check your subscription status

*Admin Commands:*
/list_users - List all users (Admin only)
/approve <user_id> - Approve user payment (Admin only)
/revoke <user_id> - Revoke user payment (Admin only)
/stats - Show bot statistics (Admin only)

🌐 I will respond in English 🇺🇸
"""
    
    await update.message.reply_text(
        escape_md(help_text),
        parse_mode="MarkdownV2"
    )

async def weather_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /weather command"""
    user = update.effective_user
    chat_id = update.effective_chat.id
    
    # Get user data
    user_data = get_user_status(str(user.id))
    if not user_data:
        await update.message.reply_text("❌ User not found in database.")
        return
    
    # Check if user has provided city
    if context.args:
        city = " ".join(context.args)
    elif user_data['default_city']:
        city = user_data['default_city']
    else:
        await update.message.reply_text(
            "Please specify a city or set a default city first:\n"
            "Example: /weather London\n"
            "Or use: /set_city London"
        )
        return
    
    # Get units from user settings
    units = user_data['units'] or 'metric'
    
    # Show loading message
    loading_msg = await update.message.reply_text(f"⏳ Fetching weather for {city}...")
    
    # Get weather data
    weather_data = get_weather(city, units)
    
    if not weather_data:
        await loading_msg.edit_text(f"❌ Could not find weather data for *{escape_md(city)}*", parse_mode="MarkdownV2")
        return
    
    # Format and send weather message
    weather_msg = format_weather_message(weather_data, units)
    
    # Create forecast button
    keyboard = [[InlineKeyboardButton("📅 5-Day Forecast", callback_data=f'forecast_{city}')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await loading_msg.edit_text(
        escape_md(weather_msg),
        reply_markup=reply_markup,
        parse_mode="MarkdownV2"
    )
    
    # Log the action
    user_id = user_data['id']
    log_activity(user_id, "weather_request", f"City: {city}")

async def set_city_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /set_city command"""
    user = update.effective_user
    
    if not context.args:
        await update.message.reply_text(
            "Please specify a city:\n"
            "Example: /set_city London"
        )
        return
    
    city = " ".join(context.args)
    
    # Test if city exists by getting weather
    weather_data = get_weather(city)
    if not weather_data:
        await update.message.reply_text(f"❌ Could not find city: *{escape_md(city)}*", parse_mode="MarkdownV2")
        return
    
    # Update user setting
    if update_user_setting(str(user.id), 'default_city', city):
        await update.message.reply_text(
            f"✅ Default city set to: *{escape_md(city)}*, *{escape_md(weather_data['country'])}*",
            parse_mode="MarkdownV2"
        )
        
        # Log the action
        user_data = get_user_status(str(user.id))
        if user_data:
            log_activity(user_data['id'], "city_set", f"City: {city}")
    else:
        await update.message.reply_text("❌ Failed to update city setting.")

async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /settings command"""
    user = update.effective_user
    user_data = get_user_status(str(user.id))
    
    if not user_data:
        await update.message.reply_text("❌ User not found in database.")
        return
    
    # Create settings keyboard
    units = user_data['units'] or 'metric'
    new_units = 'imperial' if units == 'metric' else 'metric'
    
    keyboard = [
        [InlineKeyboardButton(f"🌡️ Switch to {new_units.upper()}", callback_data=f'switch_units_{new_units}')],
        [InlineKeyboardButton("📍 Change Default City", callback_data='change_city')],
        [InlineKeyboardButton("⬅️ Back to Menu", callback_data='back_to_menu')]
    ]
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    settings_text = f"""
⚙️ *Your Settings:*

🌍 Default City: *{escape_md(user_data['default_city'] or 'Not set')}*
🌡️ Units: *{units.upper()}* (Celsius/Fahrenheit)
💳 Subscription: *{'✅ Active' if user_data['is_paid'] else '❌ Inactive'}*

Choose an option to change:
"""
    
    await update.message.reply_text(
        escape_md(settings_text),
        reply_markup=reply_markup,
        parse_mode="MarkdownV2"
    )

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command"""
    user = update.effective_user
    user_data = get_user_status(str(user.id))
    
    if not user_data:
        await update.message.reply_text("❌ User not found in database.")
        return
    
    status_text = f"""
📋 *Your Status:*

👤 Name: *{escape_md(user_data['first_name'])} {escape_md(user_data['last_name'] or '')}*
📱 Username: *@{escape_md(user_data['username'] or 'None')}*
🆔 Telegram ID: *{escape_md(str(user_data['telegram_id']))}*

💳 Subscription: *{'✅ Active' if user_data['is_paid'] else '❌ Inactive'}*
📅 Joined: *{user_data['created_at'].strftime('%Y-%m-%d') if user_data['created_at'] else 'Unknown'}*
🔄 Last Active: *{user_data['last_active'].strftime('%Y-%m-%d %H:%M') if user_data['last_active'] else 'Unknown'}*
"""
    
    if user_data['is_paid'] and user_data['subscription_end']:
        days_left = (user_data['subscription_end'] - datetime.date.today()).days
        status_text += f"⏳ Subscription ends in: *{days_left} days*\n"
    
    await update.message.reply_text(
        escape_md(status_text),
        parse_mode="MarkdownV2"
    )

# ---------------- ADMIN COMMANDS ----------------
async def list_users_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /list_users command (Admin only)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text("⛔ You are not authorized to use this command.")
        return
    
    users = get_all_users()
    
    if not users:
        await update.message.reply_text("📂 No users found in database.")
        return
    
    # Paginate users (10 per page)
    page = int(context.args[0]) if context.args and context.args[0].isdigit() else 1
    start_idx = (page - 1) * 10
    end_idx = start_idx + 10
    paginated_users = users[start_idx:end_idx]
    
    message = f"👥 *Users List (Page {page})*\n\n"
    
    for i, user_data in enumerate(paginated_users, start=1):
        status = "✅" if user_data['is_paid'] else "❌"
        message += f"{i}. {status} {escape_md(user_data['first_name'])} (@{escape_md(user_data['username'] or 'none')})\n"
        message += f"   ID: {escape_md(str(user_data['telegram_id']))}\n"
        if user_data['is_paid'] and user_data['subscription_end']:
            days_left = (user_data['subscription_end'] - datetime.date.today()).days
            message += f"   📅 Subscription ends in {days_left} days\n"
        message += "\n"
    
    # Add navigation buttons if needed
    keyboard = []
    if page > 1:
        keyboard.append([InlineKeyboardButton("⬅️ Previous", callback_data=f'users_page_{page-1}')])
    if end_idx < len(users):
        keyboard.append([InlineKeyboardButton("Next ➡️", callback_data=f'users_page_{page+1}')])
    
    if keyboard:
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            escape_md(message),
            reply_markup=reply_markup,
            parse_mode="MarkdownV2"
        )
    else:
        await update.message.reply_text(escape_md(message), parse_mode="MarkdownV2")

async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /approve command (Admin only)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text("⛔ You are not authorized to use this command.")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /approve <telegram_user_id> [days]")
        return
    
    target_id = context.args[0].strip()
    days = int(context.args[1]) if len(context.args) > 1 and context.args[1].isdigit() else 30
    
    if update_payment_status(target_id, True, days):
        await update.message.reply_text(f"✅ Approved user {target_id} for {days} days.")
        
        # Notify the user
        try:
            await context.bot.send_message(
                chat_id=int(target_id),
                text=f"✅ Your subscription has been approved for {days} days! Use /start to access all features."
            )
        except:
            pass
    else:
        await update.message.reply_text(f"❌ Failed to approve user {target_id}.")

async def revoke_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /revoke command (Admin only)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text("⛔ You are not authorized to use this command.")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /revoke <telegram_user_id>")
        return
    
    target_id = context.args[0].strip()
    
    if update_payment_status(target_id, False):
        await update.message.reply_text(f"✅ Revoked subscription for user {target_id}.")
        
        # Notify the user
        try:
            await context.bot.send_message(
                chat_id=int(target_id),
                text="❌ Your subscription has been revoked. Please contact admin for assistance."
            )
        except:
            pass
    else:
        await update.message.reply_text(f"❌ Failed to revoke user {target_id}.")

async def delete_user_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /delete_user command (Admin only)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text("⛔ You are not authorized to use this command.")
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /delete_user <telegram_user_id>")
        return
    
    target_id = context.args[0].strip()
    
    # Confirm deletion
    keyboard = [
        [
            InlineKeyboardButton("✅ Yes, delete", callback_data=f'confirm_delete_{target_id}'),
            InlineKeyboardButton("❌ Cancel", callback_data='cancel_delete')
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"⚠️ Are you sure you want to delete user {target_id}? This action cannot be undone.",
        reply_markup=reply_markup
    )

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stats command (Admin only)"""
    user = update.effective_user
    
    if not is_admin(user.id):
        await update.message.reply_text("⛔ You are not authorized to use this command.")
        return
    
    connection = create_connection()
    if connection is None:
        await update.message.reply_text("❌ Database connection failed.")
        return
    
    try:
        cursor = connection.cursor()
        
        # Get total users
        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]
        
        # Get active subscribers
        cursor.execute("SELECT COUNT(*) FROM users WHERE is_paid = TRUE")
        active_users = cursor.fetchone()[0]
        
        # Get today's active users
        cursor.execute("SELECT COUNT(DISTINCT user_id) FROM activity_log WHERE DATE(timestamp) = CURDATE()")
        today_active = cursor.fetchone()[0]
        
        # Get most popular city
        cursor.execute("""
            SELECT default_city, COUNT(*) as count 
            FROM user_settings 
            WHERE default_city IS NOT NULL 
            GROUP BY default_city 
            ORDER BY count DESC 
            LIMIT 1
        """)
        popular_city = cursor.fetchone()
        
        # Get recent activities
        cursor.execute("""
            SELECT a.action, COUNT(*) as count 
            FROM activity_log a 
            WHERE a.timestamp >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            GROUP BY a.action 
            ORDER BY count DESC
            LIMIT 5
        """)
        recent_activities = cursor.fetchall()
        
        stats_text = f"""
📊 *Bot Statistics*

👥 Total Users: *{total_users}*
✅ Active Subscribers: *{active_users}*
🔥 Today's Active: *{today_active}*
"""
        
        if popular_city and popular_city[0]:
            stats_text += f"📍 Most Popular City: *{escape_md(popular_city[0])}* ({popular_city[1]} users)\n\n"
        
        stats_text += "📈 *Recent Activities (7 days):*\n"
        
        for action, count in recent_activities:
            stats_text += f"• {action}: *{count}*\n"
        
        await update.message.reply_text(
            escape_md(stats_text),
            parse_mode="MarkdownV2"
        )
        
    except Error as e:
        await update.message.reply_text(f"❌ Error getting statistics: {e}")
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

# ---------------- CALLBACK HANDLERS ----------------
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback queries"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    chat_id = query.message.chat.id
    user = query.from_user
    
    if data == 'weather':
        user_data = get_user_status(str(user.id))
        if user_data and user_data['default_city']:
            # Simulate weather command
            context.args = [user_data['default_city']]
            await weather_command(update, context)
        else:
            await query.edit_message_text(
                "Please set a default city first or use /weather <city>"
            )
    
    elif data == 'set_city':
        await query.edit_message_text(
            "Send me a city name to set as default:\n"
            "Example: London, UK"
        )
    
    elif data == 'settings':
        user_data = get_user_status(str(user.id))
        
        units = user_data['units'] or 'metric'
        new_units = 'imperial' if units == 'metric' else 'metric'
        
        keyboard = [
            [InlineKeyboardButton(f"🌡️ Switch to {new_units.upper()}", callback_data=f'switch_units_{new_units}')],
            [InlineKeyboardButton("📍 Change Default City", callback_data='change_city')],
            [InlineKeyboardButton("⬅️ Back to Menu", callback_data='back_to_menu')]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            "⚙️ *Settings*\n\nChoose an option to change:",
            reply_markup=reply_markup,
            parse_mode="MarkdownV2"
        )
    
    elif data.startswith('switch_units_'):
        new_units = data.split('_')[-1]
        if update_user_setting(str(user.id), 'units', new_units):
            await query.edit_message_text(
                f"✅ Units changed to *{new_units.upper()}*",
                parse_mode="MarkdownV2"
            )
        else:
            await query.edit_message_text("❌ Failed to update units.")
    
    elif data == 'change_city':
        await query.edit_message_text(
            "Send me a city name to set as default:\n"
            "Example: London, UK"
        )
    
    elif data.startswith('forecast_'):
        city = data.split('_', 1)[1]
        user_data = get_user_status(str(user.id))
        units = user_data['units'] if user_data else 'metric'
        
        forecasts = get_weather_forecast(city, units)
        
        if not forecasts:
            await query.edit_message_text(f"❌ Could not get forecast for {city}")
            return
        
        temp_unit = "°C" if units == 'metric' else "°F"
        forecast_text = f"📅 *5-Day Forecast for {city}*\n\n"
        
        for forecast in forecasts:
            forecast_text += f"*{forecast['day']} ({forecast['date']})*\n"
            forecast_text += f"🌡️ {forecast['temperature']}{temp_unit} - {forecast['description']}\n"
            forecast_text += f"💧 Humidity: {forecast['humidity']}%\n"
            forecast_text += f"🌬️ Wind: {forecast['wind_speed']} m/s\n\n"
        
        await query.edit_message_text(
            escape_md(forecast_text),
            parse_mode="MarkdownV2"
        )
    
    elif data.startswith('users_page_'):
        page = int(data.split('_')[-1])
        # Recreate the users list for the specified page
        users = get_all_users()
        start_idx = (page - 1) * 10
        end_idx = start_idx + 10
        paginated_users = users[start_idx:end_idx]
        
        message = f"👥 *Users List (Page {page})*\n\n"
        
        for i, user_data in enumerate(paginated_users, start=1):
            status = "✅" if user_data['is_paid'] else "❌"
            message += f"{i}. {status} {escape_md(user_data['first_name'])} (@{escape_md(user_data['username'] or 'none')})\n"
            message += f"   ID: {escape_md(str(user_data['telegram_id']))}\n"
            if user_data['is_paid'] and user_data['subscription_end']:
                days_left = (user_data['subscription_end'] - datetime.date.today()).days
                message += f"   📅 Subscription ends in {days_left} days\n"
            message += "\n"
        
        keyboard = []
        if page > 1:
            keyboard.append([InlineKeyboardButton("⬅️ Previous", callback_data=f'users_page_{page-1}')])
        if end_idx < len(users):
            keyboard.append([InlineKeyboardButton("Next ➡️", callback_data=f'users_page_{page+1}')])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            escape_md(message),
            reply_markup=reply_markup,
            parse_mode="MarkdownV2"
        )
    
    elif data.startswith('confirm_delete_'):
        target_id = data.split('_')[-1]
        if delete_user(target_id):
            await query.edit_message_text(f"✅ User {target_id} deleted successfully.")
        else:
            await query.edit_message_text(f"❌ Failed to delete user {target_id}.")
    
    elif data == 'cancel_delete':
        await query.edit_message_text("❌ User deletion cancelled.")
    
    elif data == 'back_to_menu':
        # Recreate main menu
        keyboard = [
            [InlineKeyboardButton("🌤️ Get Weather", callback_data='weather')],
            [InlineKeyboardButton("📍 Set Default City", callback_data='set_city')],
            [InlineKeyboardButton("⚙️ Settings", callback_data='settings')]
        ]
        
        if is_admin(user.id):
            keyboard.append([InlineKeyboardButton("👥 User Management", callback_data='admin_users')])
            keyboard.append([InlineKeyboardButton("📊 Statistics", callback_data='admin_stats')])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            "👋 Welcome back! Choose an option below:",
            reply_markup=reply_markup
        )
    
    elif data == 'admin_users':
        users = get_all_users()
        
        if not users:
            await query.edit_message_text("📂 No users found in database.")
            return
        
        message = "👥 *User Management*\n\n"
        message += "Available commands:\n"
        message += "/list_users - View all users\n"
        message += "/approve <id> [days] - Approve subscription\n"
        message += "/revoke <id> - Revoke subscription\n"
        message += "/delete_user <id> - Delete user\n"
        message += "/stats - View statistics\n\n"
        message += f"Total users: *{len(users)}*"
        
        await query.edit_message_text(
            escape_md(message),
            parse_mode="MarkdownV2"
        )
    
    elif data == 'admin_stats':
        # Show statistics
        connection = create_connection()
        if connection:
            cursor = connection.cursor()
            cursor.execute("SELECT COUNT(*) FROM users")
            total = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM users WHERE is_paid = TRUE")
            active = cursor.fetchone()[0]
            connection.close()
            
            stats = f"""
📊 *Quick Statistics*

👥 Total Users: *{total}*
✅ Active Subscribers: *{active}*
❌ Inactive Users: *{total - active}*

Use /stats for detailed statistics.
"""
            
            await query.edit_message_text(
                escape_md(stats),
                parse_mode="MarkdownV2"
            )
    
    else:
        await query.edit_message_text("Unknown option selected.")

# ---------------- MESSAGE HANDLER ----------------
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular text messages"""
    user = update.effective_user
    message_text = update.message.text
    
    # Check if user is setting a city
    user_data = get_user_status(str(user.id))
    if user_data and not user_data['default_city']:
        # Assume this is a city name for setting default city
        weather_data = get_weather(message_text)
        if weather_data:
            if update_user_setting(str(user.id), 'default_city', message_text):
                await update.message.reply_text(
                    f"✅ Default city set to: *{escape_md(message_text)}*, *{escape_md(weather_data['country'])}*",
                    parse_mode="MarkdownV2"
                )
            else:
                await update.message.reply_text("❌ Failed to set city.")
        else:
            await update.message.reply_text(f"❌ Could not find city: *{escape_md(message_text)}*", parse_mode="MarkdownV2")
    else:
        # Default response
        await update.message.reply_text(
            "I'm Korn YERNG Bot! Use /start to see available options or /help for commands."
        )

# ---------------- MAIN ----------------
def main():
    """Main function"""
    # Initialize database
    print("Initializing database...")
    if not init_database():
        print("Failed to initialize database. Please check your MySQL connection.")
        return
    
    # Create application
    application = Application.builder().token(TOKEN).build()
    
    # Add command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("weather", weather_command))
    application.add_handler(CommandHandler("set_city", set_city_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CommandHandler("status", status_command))
    
    # Admin commands
    application.add_handler(CommandHandler("list_users", list_users_command))
    application.add_handler(CommandHandler("approve", approve_command))
    application.add_handler(CommandHandler("revoke", revoke_command))
    application.add_handler(CommandHandler("delete_user", delete_user_command))
    application.add_handler(CommandHandler("stats", stats_command))
    
    # Callback query handler
    application.add_handler(CallbackQueryHandler(handle_callback))
    
    # Message handler
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Start the bot
    print("Bot is running...")
    application.run_polling()

if __name__ == "__main__":
    main()