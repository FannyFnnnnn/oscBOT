# ============ 模組導入 ============
import asyncio
import sqlite3
import random
import os
import logging
import json
import sys
import re
from datetime import datetime, timedelta
from dotenv import load_dotenv
import aiosqlite

sys.stdout.reconfigure(encoding='utf-8')
load_dotenv('session/.env')
import nest_asyncio
nest_asyncio.apply()
import sniffio

original_current_async_library = sniffio.current_async_library
def patched_current_async_library():
    try:
        return original_current_async_library()
    except sniffio.AsyncLibraryNotFoundError:
        return 'asyncio'
sniffio.current_async_library = patched_current_async_library

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions, ChatMember, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ChatMemberHandler, filters
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# ============ 日誌配置 ============
logging.basicConfig(
    level=logging.DEBUG,  # 更改為 DEBUG 以顯示所有訊息
    format='%(asctime)s - %(levelname)s - %(message)s',
    encoding='utf-8',
    handlers=[
        logging.FileHandler('logs/bot.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)

# ============ 話題完整配置 ============
TOKEN = None
GROUP_ID = None
CHANNEL_ID = None  # 頻道 ID
OWNER_ID = 8755009995
ADMIN_IDS = [8589198195, 8495356432, OWNER_ID]

TOPIC_AD = 357          # 廣告版（對應 https://t.me/Taiwan_Games/357）
TOPIC_CHAT = 2
TOPIC_CHECKIN = 4
TOPIC_GAMBLE = 6
TOPIC_DICE = 212
TOPIC_BLACKLIST = 390      # 黑單版（新增）

preset_config = {}
ads_data = []
ad_index = 0
AD_THREAD_ID = TOPIC_AD
button_callback_map = {}
blacklist_data = []
prizes = []

# 异步数据库连接池
db_pool = None

# ============ 底部固定菜單鍵盤 ============
def get_main_menu_keyboard():
    """獲取底部主菜單鍵盤（固定按鈕）"""
    return ReplyKeyboardMarkup(
        [
            # 第一行：呼叫菜單、今日簽到、邀請好友
            [KeyboardButton("📋呼叫菜單"), KeyboardButton("📆今日簽到"), KeyboardButton("💌邀請好友")]
        ],
        resize_keyboard=True,
        one_time_keyboard=False
    )

def get_osc_main_keyboard(has_osc_account=False):
    """獲取 OSC 完整功能內聯鍵盤（動態按鈕）- 5行2列布局，根據帳號狀態動態顯示"""
    keyboard_rows = []

    # 第一行：根据账号状态显示不同按钮
    if has_osc_account:
        # 已绑定账号：进入游戏、我的账户
        keyboard_rows.append([
            InlineKeyboardButton("🎰進入遊戲", web_app={"url": f"https://www.osc168.com/#/?superid=JF8431&introducer=JF8431"}),
            InlineKeyboardButton("📋我的帳號", callback_data="my_account")
        ])
    else:
        # 未绑定账号：注册账号、绑定账号
        keyboard_rows.append([
            InlineKeyboardButton("📝註冊帳號", web_app={"url": "https://www.osc168.com/#/register?superid=JF8431&introducer=JF8431"}),
            InlineKeyboardButton("🔗綁定帳號", callback_data="bind_account")
        ])

    # 第三行：充值中心、提现中心
    keyboard_rows.append([
        InlineKeyboardButton("💰充值中心", web_app={"url": "https://www.osc168.com/#/deposit?superid=JF8431&introducer=JF8431"}),
        InlineKeyboardButton("💳提現中心", web_app={"url": "https://www.osc168.com/#/withdraw?superid=JF8431&introducer=JF8431"})
    ])

    # 第四行：苹果下载、安卓下载
    keyboard_rows.append([
        InlineKeyboardButton("🍎蘋果下載", url="https://www.osc168.com/app/ios.mobileconfig"),
        InlineKeyboardButton("🤖安卓下載", url="https://www.osc168.com/app/android.apk")
    ])

    # 第五行：优惠活动、群组签到
    keyboard_rows.append([
        InlineKeyboardButton("📢優惠活動", web_app={"url": "https://www.osc168.com/#/activity?superid=JF8431&introducer=JF8431"}),
        InlineKeyboardButton("📆群組簽到", callback_data="do_signin")
    ])

    # 第六行：关注频道、关注群组、客服专员
    keyboard_rows.append([
        InlineKeyboardButton("💭關注頻道", url="https://t.me/OSC_SmartChannel"),
        InlineKeyboardButton("📢關注群組", url="https://t.me/Taiwan_Games"),
        InlineKeyboardButton("👤客服專員", url="https://t.me/osc_168")
    ])

    # 第七行：返回主选单
    keyboard_rows.append([
        InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main")
    ])

    return InlineKeyboardMarkup(keyboard_rows)

# ============ 配置載入函數 ============
def load_preset_config(file_path):
    config = {}
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        for topic in data['topics']:
            topic_id = topic['id']
            image = topic.get('image')
            if image:
                image = image.replace('@KooTinLBoT\\', '').replace('@KooTinLBoT/', '')
            config[topic_id] = {
                'name': topic['name'],
                'image': image,
                'buttons': topic.get('buttons', []),
                'text': topic.get('text', '')
            }
            text_len = len(config[topic_id]['text'])
            logging.info(f"話題 {topic_id}（{topic['name']}）載入成功，文宣長度: {text_len}")
        logging.info(f"共載入 {len(config)} 個話題預設配置")
    except Exception as e:
        logging.error(f"讀取預設圖文JSON失敗: {e}")
    return config

def load_ads_from_json(file_path):
    ads = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        ads = data.get('ads', [])
        for ad in ads:
            if ad.get('image'):
                ad['image'] = ad['image'].replace('@KooTinLBoT\\', '').replace('@KooTinLBoT/', '')
        logging.info(f"已從 {file_path} 載入 {len(ads)} 則廣告")
    except Exception as e:
        logging.error(f"讀取廣告輪播JSON失敗: {e}")
    return ads

def load_button_mappings(file_path):
    global button_callback_map
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        mappings = data.get('button_mappings', [])
        for item in mappings:
            if 'callback_data' in item and 'handler' in item:
                button_callback_map[item['callback_data']] = item['handler']
        logging.info(f"已從 {file_path} 載入 {len(button_callback_map)} 個按鈕回調映射")
    except Exception as e:
        logging.error(f"讀取按鈕響應JSON失敗: {e}")

def load_blacklist_from_json(file_path):
    blacklist = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        blacklist = data.get('blacklist', [])
        for entry in blacklist:
            if 'images' in entry:
                entry['images'] = [
                    img.replace('@KooTinLBoT\\', '').replace('@KooTinLBoT/', '')
                    for img in entry['images']
                ]
        logging.info(f"已從 {file_path} 載入 {len(blacklist)} 則黑名單")
    except Exception as e:
        logging.error(f"讀取黑名單 JSON 失敗: {e}")
    return blacklist

def build_preset_keyboard(topic_id):
    if topic_id not in preset_config:
        return None
    buttons = preset_config[topic_id]['buttons']
    if not buttons:
        return None
    
    # 骰子版、黑單版每行2個，其他話題每行3個
    max_per_row = 2 if topic_id in (TOPIC_DICE, TOPIC_BLACKLIST) else 3
    
    keyboard = []
    row = []
    for btn in buttons:
        if btn.get('url'):
            row.append(InlineKeyboardButton(btn['text'], url=btn['url']))
        elif btn.get('type') == 'callback' and btn.get('data'):
            # 直接使用 JSON 中的 callback_data，不經過 button_callback_map 轉換
            row.append(InlineKeyboardButton(btn['text'], callback_data=btn['data']))
        
        if len(row) == max_per_row:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    return InlineKeyboardMarkup(keyboard) if keyboard else None

def build_ad_keyboard(buttons):
    if not buttons:
        return None
    keyboard = []
    row = []
    for btn in buttons:
        row.append(InlineKeyboardButton(btn['text'], url=btn['url']))
        if len(row) == 3:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    return InlineKeyboardMarkup(keyboard) if keyboard else None

def log_sent_message(chat_id, thread_id, content_type, content_summary, extra=""):
    """記錄機器人發送的所有訊息"""
    thread_info = f"話題{thread_id}" if thread_id else "私聊/預設"
    logging.debug(f"[發送] 目標: {chat_id} ({thread_info}) | 類型: {content_type} | 內容: {content_summary} {extra}")

# ============ 核心功能 ============
def load_prizes():
    global prizes
    try:
        with open('docs/prizes.json', 'r', encoding='utf-8') as f:
            prizes = json.load(f)
        logging.info("獎品配置載入成功")
    except Exception as e:
        logging.error(f"載入獎品失敗: {e}")
        prizes = [
            ["銘謝惠顧", 40.00], ["15點數", 29.39], ["50點數", 15.00],
            ["100點數", 7.00], ["獎包 B (IG/WA/Line)", 3.00],
            ["獎包 A (TG/FB)", 3.00], ["10USDT", 1.00],
            ["30USDT", 0.50], ["50USDT", 0.10], ["100USDT", 0.01]
        ]

async def init_db():
    global db_pool
    os.makedirs('logs', exist_ok=True)
    db_pool = await aiosqlite.connect('logs/bot.db')
    db_pool.row_factory = aiosqlite.Row

    # 启用 WAL 模式以提高并发性能
    await db_pool.execute('PRAGMA journal_mode=WAL')
    await db_pool.execute('PRAGMA synchronous=NORMAL')
    await db_pool.execute('PRAGMA cache_size=-64000')  # 64MB 缓存

    await db_pool.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        points INTEGER DEFAULT 0,
        last_signin TEXT,
        streak INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        osc_username TEXT,
        osc_password TEXT,
        osc_balance REAL DEFAULT 0.0
    )''')
    await db_pool.commit()
    logging.info("數據庫初始化完成，啟用優化設置")
    logging.info("資料庫初始化完成")

# ============ 指令處理函數 ============
async def help_command(update, context):
    user = update.effective_user
    chat = update.effective_chat
    # 立即刪除指令訊息
    try:
        await update.message.delete()
    except Exception as e:
        logging.warning(f"無法刪除指令訊息: {e}")
    help_text = """📖 台水群管.v1 使用教程：

1. /start：啟動機器人，根據不同話題顯示對應功能
2. /help：顯示本教程
3. /adsup：無視時間限制，直接發布下一則廣告到廣告版（限管理員）
4. /Sign：立即執行今日簽到（相當於點擊簽到按鈕）
5. /blacklist：發送黑名單到聊天版（限管理員）
6. 簽到積分：每滿 20 積分可轉動輪盤，積分可透過每日簽到累積
7. 廣告輪播：廣告版每小時自動輪播一則廣告，夜間（0-7點）暫停"""
    await context.bot.send_message(
        chat_id=chat.id,
        message_thread_id=update.message.message_thread_id,
        text=help_text,
        parse_mode='HTML',
        disable_web_page_preview=True
    )
    log_sent_message(chat.id, update.message.message_thread_id, "text", help_text[:50])
    logging.info(f"[話題{update.message.message_thread_id}] 用戶 {user.first_name} {user.id} 觸發 /help")

async def adsup_command(update, context):
    user = update.effective_user
    chat = update.effective_chat
    # 立即刪除指令訊息
    try:
        await update.message.delete()
    except Exception as e:
        logging.warning(f"無法刪除指令訊息: {e}")

    if user.id not in ADMIN_IDS and user.id != OWNER_ID:
        msg = await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="無權限"
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", "無權限", f"Message ID: {msg.message_id}")
        return
    global ad_index
    if not ads_data:
        msg = await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="廣告配置尚未載入"
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", "廣告配置尚未載入", f"Message ID: {msg.message_id}")
        return
    current_ad = ads_data[ad_index]
    keyboard = build_ad_keyboard(current_ad.get('buttons', []))
    try:
        if current_ad.get('image'):
            img_path = current_ad['image']
            if img_path.endswith(('.MOV', '.mp4')):
                with open(img_path, 'rb') as f:
                    msg = await context.bot.send_video(
                        chat_id=GROUP_ID,
                        message_thread_id=AD_THREAD_ID,
                        video=f,
                        caption=current_ad['content'],
                        reply_markup=keyboard,
                        parse_mode='HTML'
                    )
                    log_sent_message(GROUP_ID, AD_THREAD_ID, "video", current_ad['content'][:50], f"Message ID: {msg.message_id}")
            else:
                with open(img_path, 'rb') as f:
                    msg = await context.bot.send_photo(
                        chat_id=GROUP_ID,
                        message_thread_id=AD_THREAD_ID,
                        photo=f,
                        caption=current_ad['content'],
                        reply_markup=keyboard,
                        parse_mode='HTML'
                    )
                    log_sent_message(GROUP_ID, AD_THREAD_ID, "photo", current_ad['content'][:50], f"Message ID: {msg.message_id}")
        else:
            msg = await context.bot.send_message(
                chat_id=GROUP_ID,
                message_thread_id=AD_THREAD_ID,
                text=current_ad['content'],
                reply_markup=keyboard,
                parse_mode='HTML',
                disable_web_page_preview=True
            )
            log_sent_message(GROUP_ID, AD_THREAD_ID, "text", current_ad['content'][:50], f"Message ID: {msg.message_id}")
        logging.info(f"[話題{AD_THREAD_ID}] 管理員 {user.first_name} {user.id} 手動發送廣告 #{ad_index + 1} - {current_ad.get('id', '')}")
        ad_index = (ad_index + 1) % len(ads_data)
    except Exception as e:
        logging.error(f"手動發送廣告失敗: {e}")

async def sign_command(update, context):
    user = update.effective_user
    chat = update.effective_chat
    # 立即刪除指令訊息
    try:
        await update.message.delete()
    except Exception as e:
        logging.warning(f"無法刪除指令訊息: {e}")

    if chat.type != "private" and (chat.id != GROUP_ID or update.message.message_thread_id != TOPIC_CHECKIN):
        msg = await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="請在簽到版或私訊中執行此指令"
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", "請在簽到版或私訊中執行此指令", f"Message ID: {msg.message_id}")
        return
    now = datetime.now()
    today = now.strftime('%Y-%m-%d')

    # 异步数据库操作
    async with db_pool.cursor() as cursor:
        await cursor.execute('SELECT last_signin, streak, points FROM users WHERE user_id = ?', (user.id,))
        row = await cursor.fetchone()

        if row:
            last_signin, streak, points = row[3], row[4], row[2]  # 根据列索引获取数据
            if last_signin == today:
                msg = await context.bot.send_message(
                    chat_id=chat.id,
                    message_thread_id=update.message.message_thread_id,
                    text="今日已簽到，請勿重複操作"
                )
                log_sent_message(chat.id, update.message.message_thread_id, "text", "今日已簽到，請勿重複操作", f"Message ID: {msg.message_id}")
                return
            if last_signin == (now - timedelta(days=1)).strftime('%Y-%m-%d'):
                streak += 1
            else:
                streak = 1
            gained = 1 if streak <= 4 else 2 if streak <= 6 else 3
            points += gained
            await cursor.execute('UPDATE users SET last_signin = ?, streak = ?, points = ? WHERE user_id = ?',
                               (today, streak, points, user.id))
        else:
            streak = 1
            points = 1
            gained = 1
            await cursor.execute('INSERT INTO users (user_id, username, points, last_signin, streak) VALUES (?, ?, ?, ?, ?)',
                               (user.id, user.username, points, today, streak))

    await db_pool.commit()
    button_text = "🗯️解除限制" if streak == 1 else "🗯️來去聊天"
    text = f"""🔰{user.first_name}({user.id}) ✅簽到成功
-
<b>🌟{now.strftime('%Y/%m/%d %H:%M:%S')}</b>

👛<code>此次積分 {gained} 點</code>
📆<code>連續簽到 {streak} 日</code>
⚡<code>目前總分 {points} 點</code>"""
    keyboard = [[
        InlineKeyboardButton(button_text, url="https://t.me/Taiwan_Games/2"),
        InlineKeyboardButton("🎲幸運輪盤", callback_data="spin_wheel"),
        InlineKeyboardButton("👤個人詳情", callback_data="profile")
    ]]
    await context.bot.send_message(
        chat_id=chat.id,
        message_thread_id=update.message.message_thread_id,
        text=text,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='HTML'
    )
    log_sent_message(chat.id, update.message.message_thread_id, "text", text[:50])
    logging.info(f"[話題{update.message.message_thread_id}] 用戶 {user.first_name} {user.id} 透過/Sign指令簽到成功，獲得 {gained} 積分")

async def blacklist_command(update, context):
    user = update.effective_user
    chat = update.effective_chat
    # 立即刪除指令訊息
    try:
        await update.message.delete()
    except Exception as e:
        logging.warning(f"無法刪除指令訊息: {e}")

    if user.id not in ADMIN_IDS and user.id != OWNER_ID:
        msg = await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="無權限"
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", "無權限", f"Message ID: {msg.message_id}")
        return
    global blacklist_data
    if not blacklist_data:
        msg = await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="黑名單配置尚未載入"
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", "黑名單配置尚未載入", f"Message ID: {msg.message_id}")
        return
    for entry in blacklist_data:
        try:
            if entry.get('images'):
                for img_path in entry['images']:
                    if not os.path.exists(img_path):
                        logging.error(f"黑名單圖片不存在: {img_path}")
                        continue
                    with open(img_path, 'rb') as f:
                        msg = await context.bot.send_photo(
                            chat_id=GROUP_ID,
                            message_thread_id=TOPIC_BLACKLIST,
                            photo=f,
                            caption=entry.get('text', ''),
                            parse_mode='HTML'
                        )
                        log_sent_message(GROUP_ID, TOPIC_BLACKLIST, "photo", entry.get('text', '')[:50], f"Message ID: {msg.message_id}")
            else:
                msg = await context.bot.send_message(
                    chat_id=GROUP_ID,
                    message_thread_id=TOPIC_BLACKLIST,
                    text=entry.get('text', ''),
                    parse_mode='HTML',
                    disable_web_page_preview=True
                )
                log_sent_message(GROUP_ID, TOPIC_BLACKLIST, "text", entry.get('text', '')[:50], f"Message ID: {msg.message_id}")
            logging.info(f"[話題{TOPIC_BLACKLIST}] 已發送黑名單 #{entry.get('id', '')}")
        except Exception as e:
            logging.error(f"發送黑名單失敗: {e}")

async def reload_command(update, context):
    user = update.effective_user
    chat = update.effective_chat
    # 立即刪除指令訊息
    try:
        await update.message.delete()
    except Exception as e:
        logging.warning(f"無法刪除指令訊息: {e}")

    if user.id != OWNER_ID:
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="無權限"
        )
        return
    try:
        load_prizes()
        global preset_config, ads_data, blacklist_data
        preset_config = load_preset_config('script/預設圖文.json')
        ads_data = load_ads_from_json('script/廣告輪播.json')
        load_button_mappings('script/按鈕響應.json')
        blacklist_data = load_blacklist_from_json('script/黑名單.json')
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="內容已更新"
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", "內容已更新")
        logging.info(f"群長 {user.first_name} {user.id} 執行 /reload，配置已更新")
    except Exception as e:
        msg = await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text="更新失敗"
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", "更新失敗", f"Message ID: {msg.message_id}")
        logging.error(f"Reload 失敗: {e}")

# ============ 事件處理函數 ============
async def new_member(update, context):
    for member in update.message.new_chat_members:
        if not member.is_bot:
            full_name = f"{member.first_name} {member.last_name}".strip() if member.last_name else member.first_name
            perms = ChatPermissions(
                can_send_messages=False,
                can_send_other_messages=True,  # 允許按鈕點擊和其他交互
                can_add_web_page_previews=False
            )
            await context.bot.restrict_chat_member(
                chat_id=update.effective_chat.id,
                user_id=member.id,
                permissions=perms
            )
            keyboard = [[InlineKeyboardButton("🔰開始驗證", url="https://t.me/KooTinLBoT")]]
            text = f"<b>你好 ! {full_name} <code>{member.id}</code> 歡迎來到台水群！</b>\n<i>請點擊下方按鈕開始驗證流程！</i>"
            msg = await context.bot.send_message(
                chat_id=update.effective_chat.id,
                message_thread_id=TOPIC_CHECKIN,
                text=text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='HTML'
            )
            log_sent_message(update.effective_chat.id, TOPIC_CHECKIN, "text", text[:50], f"Message ID: {msg.message_id}")
            await update.message.delete()
            thread_id = getattr(update.effective_chat, 'message_thread_id', None) or 'main'
            logging.info(f"[話題{thread_id}] 新成員 {full_name} {member.id} 已限制發話")

async def left_member(update, context):
    try:
        await update.message.delete()
        member = update.message.left_chat_member
        thread_id = getattr(update.effective_chat, 'message_thread_id', None) or 'main'
        logging.info(f"[話題{thread_id}] 成員 {member.first_name} {member.id} 已離開")
    except Exception as e:
        logging.error(f"處理離開訊息失敗: {e}")

async def channel_member_join(update, context):
    """處理用戶加入頻道的事件（發送歡迎訊息+签到按鈕）"""
    logging.info(f"=== channel_member_join triggered ===")
    logging.info(f"Update: {update}")
    logging.info(f"Chat member: {update.chat_member if hasattr(update, 'chat_member') else 'N/A'}")
    
    if not update.chat_member:
        logging.warning("channel_member_join: 沒有 chat_member 數據")
        return
    
    # 確保是頻道事件且為指定頻道
    if CHANNEL_ID == 0:
        logging.warning("CHANNEL_ID 未設置，跳過頻道處理")
        return
    
    chat = update.chat_member.chat
    logging.info(f"Channel ID: {chat.id} (expected: {CHANNEL_ID})")
    if chat.id != CHANNEL_ID:
        logging.debug(f"channel_member_join: 忽略其他頻道 {chat.id} (預期 {CHANNEL_ID})")
        return
    
    # 檢測用戶加入（從非成員變為成員）
    old_status = update.chat_member.old_chat_member.status
    new_status = update.chat_member.new_chat_member.status
    user = update.chat_member.new_chat_member.user
    
    logging.info(f"channel_member_join: 用戶 {user.first_name} ({user.id}) 狀態變化 {old_status} → {new_status}")
    
    # 只處理加入事件（從 left/kicked/restricted 變為 member）
    if old_status in ["left", "kicked", "restricted"] and new_status == "member":
        if user.is_bot:
            logging.debug(f"頻道成員 {user.first_name} 是機器人，忽略")
            return
        
        full_name = f"{user.first_name} {user.last_name}".strip() if user.last_name else user.first_name
        text = f"<b>🎉 歡迎 {full_name} 加入頻道！</b>\n\n✅ 請點擊下方按鈕開始签流程！"
        keyboard = [
            [InlineKeyboardButton("🗯️前往群組", url="https://t.me/Taiwan_Games/4")],
            [InlineKeyboardButton("📆開始签到", callback_data="start_checkin")]
        ]
        
        try:
            msg = await context.bot.send_message(
                chat_id=CHANNEL_ID,
                text=text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='HTML'
            )
            log_sent_message(CHANNEL_ID, None, "text", text[:50], f"Message ID: {msg.message_id}")
            logging.info(f"[頻道] 新成員 {full_name} {user.id} 已加入，發送歡迎訊息 (msg_id: {msg.message_id})")
        except Exception as e:
            logging.error(f"發送頻道歡迎訊息失敗: {e}")
    else:
        logging.debug(f"channel_member_join: 非加入事件，忽略")

async def delete_status_message(update, context):
    """刪除系統狀態訊息（置頂、話題操作、換群名、換群組頭像等）"""
    if not update.message:
        return
    try:
        await update.message.delete()
    except Exception as e:
        logging.warning(f"刪除狀態訊息失敗: {e}")

async def start(update, context):
    global ad_index
    user = update.effective_user
    chat = update.effective_chat

    # 立即刪除指令訊息
    try:
        await update.message.delete()
    except Exception as e:
        logging.warning(f"無法刪除指令訊息: {e}")

    # === 私聊：發送底部菜單 ===
    if chat.type == "private":
        text = f"👋 歡迎使用☻OSC 智能機器人\n\n🆔 您的 Telegram ID：<code>{user.id}</code>\n\n點擊下方菜單按鈕開始："

        # 内联按钮：关注频道
        inline_keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🔰關注頻道", url="https://t.me/OSC_SmartChannel")]
        ])

        await context.bot.send_message(
            chat_id=chat.id,
            text=text,
            reply_markup=get_main_menu_keyboard(),  # 底部固定菜单
            parse_mode='HTML'
        )

        # 发送内联按钮消息
        await context.bot.send_message(
            chat_id=chat.id,
            text="🔰 請點擊下方按鈕關注頻道：",
            reply_markup=inline_keyboard  # 内联按钮
        )

        log_sent_message(chat.id, None, "text", text[:50])
        logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 觸發 /start，發送歡迎訊息和底部菜單")
        return

    # === 群組處理 ===
    # 博彩版：發送廣告
    if chat.id == GROUP_ID and update.message.message_thread_id == TOPIC_GAMBLE:
        if not ads_data:
            msg = await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=update.message.message_thread_id,
                text="廣告配置尚未載入"
            )
            log_sent_message(chat.id, update.message.message_thread_id, "text", "廣告配置尚未載入", f"Message ID: {msg.message_id}")
            return
        current_ad = ads_data[ad_index]
        keyboard = build_ad_keyboard(current_ad.get('buttons', []))
        text = current_ad.get('content', '')
        if not text:
            text = "廣告內容載入失敗"
            logging.error(f"廣告 #{ad_index} 文宣為空")
        if current_ad.get('image'):
            img_path = current_ad['image']
            if img_path.endswith(('.MOV', '.mp4')):
                with open(img_path, 'rb') as f:
                    msg = await context.bot.send_video(
                        chat_id=chat.id,
                        message_thread_id=update.message.message_thread_id,
                        video=f,
                        caption=text,
                        reply_markup=keyboard,
                        parse_mode='HTML'
                    )
                    log_sent_message(chat.id, update.message.message_thread_id, "video", text[:50], f"Message ID: {msg.message_id}")
            else:
                with open(img_path, 'rb') as f:
                    msg = await context.bot.send_photo(
                        chat_id=chat.id,
                        message_thread_id=update.message.message_thread_id,
                        photo=f,
                        caption=text,
                        reply_markup=keyboard,
                        parse_mode='HTML'
                    )
                    log_sent_message(chat.id, update.message.message_thread_id, "photo", text[:50], f"Message ID: {msg.message_id}")
        else:
            msg = await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=update.message.message_thread_id,
                text=text,
                reply_markup=keyboard,
                parse_mode='HTML',
                disable_web_page_preview=True
            )
            log_sent_message(chat.id, update.message.message_thread_id, "text", text[:50], f"Message ID: {msg.message_id}")
        ad_index = (ad_index + 1) % len(ads_data)
        logging.info(f"[話題{TOPIC_GAMBLE}] 用戶 {user.first_name} {user.id} 觸發 /start，顯示廣告 #{ad_index}")
        return

    # 签到处：發送签到的介面
    if chat.id == GROUP_ID and update.message.message_thread_id == TOPIC_CHECKIN:
        keyboard = build_preset_keyboard(TOPIC_CHECKIN)
        text = preset_config.get(TOPIC_CHECKIN, {}).get('text', '')
        if not text:
            text = "🌟 每日签，好礼转不停！\n\n每日登录领点数，连续签到积分多更多\n每满 20 积分，即可转动轮盘乙次\n\n⚠️ 断签归零：记得天天来，中断一天积分重算 \n👇 点击底部按钮即可签"
            logging.error(f"签到版文宣为空，使用预设内容")
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id,
            text=text,
            reply_markup=keyboard,
            parse_mode='HTML',
            disable_web_page_preview=True
        )
        log_sent_message(chat.id, update.message.message_thread_id, "text", text[:50])
        logging.info(f"[话题{TOPIC_CHECKIN}] 用户 {user.first_name} {user.id} 触发 /start，显示签到界面")
        return

    # 骰子版
    if chat.id == GROUP_ID and update.message.message_thread_id == TOPIC_DICE:
        keyboard = build_preset_keyboard(TOPIC_DICE)
        text = preset_config.get(TOPIC_DICE, {}).get('text', '')
        if not text:
            text = "🎲 欢迎来到骰子娱乐场"
            logging.error(f"骰子版文宣为空，使用预设内容")
        if preset_config.get(TOPIC_DICE, {}).get('image'):
            img_path = preset_config[TOPIC_DICE]['image']
            with open(img_path, 'rb') as f:
                msg = await context.bot.send_photo(
                    chat_id=chat.id,
                    message_thread_id=update.message.message_thread_id,
                    photo=f,
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
                log_sent_message(chat.id, update.message.message_thread_id, "photo", text[:50], f"Message ID: {msg.message_id}")
        else:
            msg = await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=update.message.message_thread_id,
                text=text,
                reply_markup=keyboard,
                parse_mode='HTML',
                disable_web_page_preview=True
            )
            log_sent_message(chat.id, update.message.message_thread_id, "text", text[:50], f"Message ID: {msg.message_id}")
        logging.info(f"[话题{TOPIC_DICE}] 用户 {user.first_name} {user.id} 触发 /start")
        return

    # 黑单版
    if chat.id == GROUP_ID and update.message.message_thread_id == TOPIC_BLACKLIST:
        keyboard = build_preset_keyboard(TOPIC_BLACKLIST)
        text = preset_config.get(TOPIC_BLACKLIST, {}).get('text', '')
        if not text:
            text = "⚠️ 欢迎来到台水群 - 全网黑名单公告版"
            logging.error(f"黑单版文宣为空，使用预设内容")
        if preset_config.get(TOPIC_BLACKLIST, {}).get('image'):
            img_path = preset_config[TOPIC_BLACKLIST]['image']
            with open(img_path, 'rb') as f:
                msg = await context.bot.send_photo(
                    chat_id=chat.id,
                    message_thread_id=update.message.message_thread_id,
                    photo=f,
                    caption=text,
                    reply_markup=keyboard,
                    parse_mode='HTML'
                )
                log_sent_message(chat.id, update.message.message_thread_id, "photo", text[:50], f"Message ID: {msg.message_id}")
        else:
            msg = await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=update.message.message_thread_id,
                text=text,
                reply_markup=keyboard,
                parse_mode='HTML',
                disable_web_page_preview=True
            )
            log_sent_message(chat.id, update.message.message_thread_id, "text", text[:50], f"Message ID: {msg.message_id}")
        logging.info(f"[话题{TOPIC_BLACKLIST}] 用户 {user.first_name} {user.id} 触发 /start")
        return

    # 聊天版（其他）或私聊過來：验证并解除限制
    if chat.type == "private" or chat.id == GROUP_ID:
        # 如果是私聊用户，直接发送完整验证流程
        if chat.type == "private":
            keyboard = build_preset_keyboard(TOPIC_CHECKIN)
            text = preset_config.get(TOPIC_CHECKIN, {}).get('text', '')
            if not text:
                text = "🌟 每日签，好礼转不停！\n\n每日登录领点数，连续签到积分多更多\n每满 20 积分，即可转动轮盘乙次\n\n⚠️ 断签归零：记得天天来，中断一天积分重算 \n👇 点击底部按钮即可签"
            target_chat_id = chat.id
            target_thread_id = None
            log_prefix = "[私聊]"
        else:
            # 群组聊天版：验证并解除限制
            keyboard = build_preset_keyboard(TOPIC_CHAT)
            text = preset_config.get(TOPIC_CHAT, {}).get('text', '')
            if not text:
                text = "1️⃣ 关注官方 botan：台水养You 🔰群管 ☻\n2️⃣ 回群进行签：台水养You 🔰签版\n3️⃣ 点击解除限制：即可回到本群聊天版聊天"
                logging.error(f"聊天版文宣为空，使用预设内容")
            target_chat_id = GROUP_ID
            target_thread_id = TOPIC_CHAT
            
            # 解除用户发言限制
            perms = ChatPermissions(
                can_send_messages=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True
            )
            try:
                await context.bot.restrict_chat_member(
                    chat_id=GROUP_ID,
                    user_id=user.id,
                    permissions=perms
                )
                msg = await context.bot.send_message(
                    chat_id=GROUP_ID,
                    message_thread_id=TOPIC_CHAT,
                    text=f"{user.mention_html()} 已完成验证！解除您的发言限制囉！",
                    parse_mode='HTML'
                )
                log_sent_message(GROUP_ID, TOPIC_CHAT, "text", f"{user.first_name} 完成验证", f"Message ID: {msg.message_id}")
            except Exception as e:
                logging.warning(f"解除限制失败: {e}")
            thread_id = getattr(update.effective_chat, 'message_thread_id', None) or 'main'
            log_prefix = f"[话题{thread_id}]"
        
        msg = await context.bot.send_message(
            chat_id=target_chat_id,
            message_thread_id=target_thread_id,
            text=text,
            reply_markup=keyboard,
            parse_mode='HTML',
            disable_web_page_preview=True
        )
        log_sent_message(target_chat_id, target_thread_id, "text", text[:50], f"Message ID: {msg.message_id}")
        if chat.type == "private":
            logging.info(f"{log_prefix} 用户 {user.first_name} {user.id} 触发 /start，发送签到界面")
        else:
            logging.info(f"{log_prefix} 用户 {user.first_name} {user.id} 验证完成，解除限制")

# ============ 按鈕回調函數 ============
async def signin_callback(update, context):
    pass

async def do_signin_callback(update, context):
    query = update.callback_query
    await query.answer()  # 立即确认，避免超时
    user = query.from_user
    now = datetime.now()
    today = now.strftime('%Y-%m-%d')

    try:
        # 异步数据库操作，添加超时保护
        async with db_pool.cursor() as cursor:
            await cursor.execute('SELECT last_signin, streak, points FROM users WHERE user_id = ?', (user.id,))
            row = await cursor.fetchone()

            if row:
                last_signin, streak, points = row[3], row[4], row[2]  # 根据列索引获取数据
                if last_signin == today:
                    result = ('already_signed', streak, points)
                else:
                    if last_signin == (now - timedelta(days=1)).strftime('%Y-%m-%d'):
                        streak += 1
                    else:
                        streak = 1
                    gained = 1 if streak <= 4 else 2 if streak <= 6 else 3
                    points += gained
                    await cursor.execute('UPDATE users SET last_signin = ?, streak = ?, points = ? WHERE user_id = ?',
                                       (today, streak, points, user.id))
                    result = ('signed', streak, points, gained)
            else:
                streak = 1
                points = 1
                gained = 1
                await cursor.execute('INSERT INTO users (user_id, username, points, last_signin, streak) VALUES (?, ?, ?, ?, ?)',
                                   (user.id, user.username, points, today, streak))
                result = ('signed', streak, points, gained)

        await db_pool.commit()

    except Exception as e:
        logging.error(f"簽到處理數據庫錯誤 ({user.id}): {e}")
        # 返回错误结果，防止程序崩溃
        result = ('error', 0, 0)
    
    if result[0] == 'already_signed':
        streak, points = result[1], result[2]
        perms = ChatPermissions(
            can_send_messages=True,
            can_send_other_messages=True,
            can_add_web_page_previews=True
        )
        await context.bot.restrict_chat_member(
            chat_id=GROUP_ID,
            user_id=user.id,
            permissions=perms
        )
        button_text = "🗯️來去聊天"  # 已经签到，可以去聊天
        text = f"""🔰{user.first_name}({user.id}) 🛑請勿續簽
-
<b>🌟{now.strftime('%Y/%m/%d %H:%M:%S')}</b>

👛<code>此次積分 0 點</code>
📆<code>連續簽到 {streak} 日</code>
⚡<code>目前總分 {points} 點</code>"""
        keyboard = [[
            InlineKeyboardButton(button_text, url="https://t.me/Taiwan_Games/2"),
            InlineKeyboardButton("🎲幸運輪盤", callback_data="spin_wheel"),
            InlineKeyboardButton("👤個人詳情", callback_data="profile")
        ]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')
        logging.info(f"[話題{TOPIC_CHECKIN}] 用戶 {user.first_name} {user.id} 嘗試重複簽到")
        return
    
    # 签成功
    streak, gained, points = result[1], result[2], result[3]
    button_text = "🗯️解除限制" if streak == 1 else "🗯️來去聊天"
    text = f"""🔰{user.first_name}({user.id}) ✅簽到成功
-
<b>🌟{now.strftime('%Y/%m/%d %H:%M:%S')}</b>

👛<code>此次積分 {gained} 點</code>
📆<code>連續簽到 {streak} 日</code>
⚡<code>目前總分 {points} 點</code>"""
    keyboard = [[
        InlineKeyboardButton(button_text, url="https://t.me/Taiwan_Games/2"),
        InlineKeyboardButton("🎲幸運輪盤", callback_data="spin_wheel"),
        InlineKeyboardButton("👤個人詳情", callback_data="profile")
    ]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')
    logging.info(f"[話題{TOPIC_CHECKIN}] 用戶 {user.first_name} {user.id} 簽到成功，獲得 {gained} 積分")

async def points_callback(update, context):
    query = update.callback_query
    await query.answer()
    text = """*-🧧積分功能-*
一等奬 0.01% <code>100USDT</code>
二等奬 0.10% <code>50USDT</code>
三等奬 0.50% <code>30USDT</code>
四等奬 1.00% <code>10USDT</code>
帳號奬 3.00% <code>獎包 A (TG/FB)</code>
帳號奬 3.00% <code>獎包 B (IG/WA/Line)</code>
點數奬 7.00% <code>100點數</code>
點數奬 15.00% <code>50點數</code>
點數奬 29.39% <code>15點數</code>
再接再厲 40.00% <code>銘謝惠顧</code>"""
    keyboard = [[
        InlineKeyboardButton("🚩轉動輪盤", callback_data="spin_wheel"),
        InlineKeyboardButton("⬅️返回上頁", callback_data="back")
    ]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')

async def back_callback(update, context):
    query = update.callback_query
    await query.answer()
    text = "🌟 驗證成功！每日簽到，好禮轉不停！\n每日登入領點數，連續簽到積分多更多\n每滿 20 積分，即可轉動輪盤乙次\n⚠️ 斷簽歸零：記得天天來，中斷一天積分重算\n👇 點擊按鈕即可簽到"
    keyboard = [[InlineKeyboardButton("✈️前往簽到", callback_data="signin")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')

async def start_checkin_callback(update, context):
    """處理「我已關注，進入签到」按鈕點擊"""
    query = update.callback_query
    await query.answer()
    user = query.from_user

    try:
    
        # 直接發送簽到版歡迎訊息到簽到區
        keyboard = build_preset_keyboard(TOPIC_CHECKIN)
        text = preset_config.get(TOPIC_CHECKIN, {}).get('text', '')
        if not text:
            text = "🌟 每日签，好礼转不停！\n\n每日登录领点数，连续签到积分多更多\n每满 20 积分，即可转动轮盘乙次\n\n⚠️ 断签归零：记得天天来，中断一天积分重算 \n👇 点击底部按钮即可签"
            logging.error(f"签到版文宣为空，使用预设内容")

        msg = await context.bot.send_message(
            chat_id=GROUP_ID,
            message_thread_id=TOPIC_CHECKIN,
            text=text,
            reply_markup=keyboard,
            parse_mode='HTML',
            disable_web_page_preview=True
        )
        log_sent_message(GROUP_ID, TOPIC_CHECKIN, "text", text[:50], f"Message ID: {msg.message_id}")
        logging.info(f"[話題{TOPIC_CHECKIN}] 用戶 {user.first_name} {user.id} 通過引導進入簽到區")

    except Exception as e:
        logging.error(f"start_checkin_callback 錯誤 ({user.id}): {e}")
        await query.answer("操作失敗，請重試", show_alert=True)

async def invite_friends_callback(update, context):
    """處理邀請好友按鈕"""
    query = update.callback_query
    await query.answer()
    user = query.from_user
    
    # 生成邀請連結
    invite_link = f"https://t.me/USDTCOVIPBOT?start=invite-{user.id}"
    
    text = f"""💌 邀請好友賺取佣金

━━━━━━━━━━━━━━━

🚀 邀請您的好友，好友所有有效投注，您皆可獲得高額佣金返利！

🔗 您的專屬邀請連結：
<code>{invite_link}</code>

<i>💡 點擊上方連結即可複製，發送給好友即可建立代理關係</i>

━━━━━━━━━━━━━━━

📊 當前累計邀請人數：查詢中...
💰 待領取佣金：0 USDT"""
    
    keyboard = [[InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main")]]
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='HTML')
    logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 查看邀請好友")

async def back_to_main_callback(update, context):
    """返回主選單"""
    query = update.callback_query
    await query.answer()
    user = query.from_user
    
    text = f"👋 歡迎使用☻OSC 智能機器人\n\n🆔 您的 Telegram ID：<code>{user.id}</code>\n\n請選擇您要執行的操作："
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎰進入遊戲", web_app={"url": f"https://www.osc168.com/#/?superid=JF8431&introducer=JF8431"})],
        [
            InlineKeyboardButton("💰充值中心", web_app={"url": "https://www.osc168.com/#/deposit?superid=JF8431&introducer=JF8431"}),
            InlineKeyboardButton("💳提現中心", web_app={"url": "https://www.osc168.com/#/withdraw?superid=JF8431&introducer=JF8431"})
        ],
        [
            InlineKeyboardButton("👥邀請好友", callback_data="invite_friends"),
            InlineKeyboardButton("👤客服專員", url="https://t.me/osc_168")
        ],
        [
            InlineKeyboardButton("🍎蘋果下載", url="https://www.osc168.com/app/ios.mobileconfig"),
            InlineKeyboardButton("🤖安卓下載", url="https://www.osc168.com/app/android.apk")
        ],
        [
            InlineKeyboardButton("📢優惠活動", web_app={"url": "https://www.osc168.com/#/activity?superid=JF8431&introducer=JF8431"}),
            InlineKeyboardButton("💭關注頻道", url="https://t.me/OSC_SmartChannel")
        ],
        [
            InlineKeyboardButton("📢關注群組", url="https://t.me/Taiwan_Games"),
            InlineKeyboardButton("📆今日簽到", callback_data="do_signin")
        ]
    ])
    
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode='HTML')
    logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 返回主選單")

async def unrestrict_callback(update, context):
    query = update.callback_query
    await query.answer()
    user = query.from_user
    text = f"<b>✅ {user.first_name} 歡迎來到台水我養你系列群組！</b> <i>可以查看聊天版置頂資訊</i>\n🗯️也可以開啟你的話匣子囉！"
    await context.bot.send_message(
        chat_id=GROUP_ID,
        message_thread_id=TOPIC_CHAT,
        text=text,
        parse_mode='HTML'
    )

async def spin_wheel_callback(update, context):
    query = update.callback_query
    await query.answer()
    user = query.from_user

    # 异步数据库操作
    async with db_pool.cursor() as cursor:
        await cursor.execute('SELECT points FROM users WHERE user_id = ?', (user.id,))
        row = await cursor.fetchone()

        if not row or row[2] < 20:  # points column
            result = ('insufficient', None)
        else:
            points = row[2] - 20
            await cursor.execute('UPDATE users SET points = ? WHERE user_id = ?', (points, user.id))
            result = ('success', points)

    await db_pool.commit()
    
    if result[0] == 'insufficient':
        msg = await context.bot.send_message(
            chat_id=GROUP_ID,
            message_thread_id=TOPIC_CHECKIN,
            text="積分不足，無法轉動輪盤。",
            parse_mode='HTML'
        )
        log_sent_message(GROUP_ID, TOPIC_CHECKIN, "text", "積分不足，無法轉動輪盤。", f"Message ID: {msg.message_id}")
        return
    
    points = result[1]
    rand = random.random() * 100
    cumulative = 0
    prize = "銘謝惠顧"
    for p, prob in prizes:
        cumulative += prob
        if rand <= cumulative:
            prize = p
            break
    msg = await context.bot.send_message(
        chat_id=GROUP_ID,
        message_thread_id=TOPIC_CHECKIN,
        text=f"恭喜您獲得：{prize}！目前積分：{points}",
        parse_mode='HTML'
    )
    log_sent_message(GROUP_ID, TOPIC_CHECKIN, "text", f"恭喜您獲得：{prize}！", f"Message ID: {msg.message_id}")
    logging.info(f"[話題{TOPIC_CHECKIN}] 用戶 {user.first_name} {user.id} 轉盤獲得 {prize}，剩餘積分 {points}")

# ============ 底部菜單處理 ============
async def handle_menu_button(update, context):
    """處理用戶點擊底部菜單按鈕"""
    user = update.effective_user
    chat = update.effective_chat
    text = update.message.text
    
    # 根據點擊的按鈕文本執行相應操作
    if text == "📋呼叫菜單":
        # 顯示完整的 OSC 功能內聯鍵盤
        menu_text = "📋 ☻OSC 智能機器人 - 主選單\n\n請選擇您要執行的操作："
        msg = await context.bot.send_message(
            chat_id=chat.id,
            text=menu_text,
            reply_markup=get_osc_main_keyboard(),
            parse_mode='HTML'
        )
        log_sent_message(chat.id, None, "text", menu_text[:50], f"Message ID: {msg.message_id}")
    
    elif text == "📆今日簽到":
        # 觸發簽到流程 → 發送消息到簽到區
        keyboard = build_preset_keyboard(TOPIC_CHECKIN)
        preset_text = preset_config.get(TOPIC_CHECKIN, {}).get('text', '')
        if not preset_text:
            preset_text = "🌟 每日签，好礼转不停！"
        msg = await context.bot.send_message(
            chat_id=GROUP_ID,
            message_thread_id=TOPIC_CHECKIN,
            text=preset_text,
            reply_markup=keyboard,
            parse_mode='HTML',
            disable_web_page_preview=True
        )
        log_sent_message(GROUP_ID, TOPIC_CHECKIN, "text", preset_text[:50])
        await context.bot.send_message(
            chat_id=chat.id,
            text="✅ 已為您打開签到界面，請至群組簽到區操作！"
        )
        logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 通過菜單觸發签到")
    
    elif text == "💌邀請好友":
        # 生成邀請連結
        invite_link = f"https://t.me/USDTCOVIPBOT?start=invite-{user.id}"
        msg = await context.bot.send_message(
            chat_id=chat.id,
            text=f"""💌 邀請好友賺取佣金

━━━━━━━━━━━━━━━

🚀 邀請您的好友，好友所有有效投注，您皆可獲得高額佣金返利！

🔗 您的專屬邀請連結：
<code>{invite_link}</code>

<i>💡 點擊上方連結即可複製，發送給好友即可建立代理關係</i>

━━━━━━━━━━━━━━━

📊 當前累計邀請人數：查詢中...
💰 待領取佣金：0 USDT""",
            parse_mode='HTML'
        )
        log_sent_message(chat.id, None, "text", "💌 邀請好友賺取佣金", f"Message ID: {msg.message_id}")
        logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 查看邀請好友")
    
    # 其他功能已移至內聯菜單中，底部菜單只保留核心功能
    
    else:
        # 未知文本，忽略
        logging.debug(f"收到未知菜單文本: {text}")
        return
    
    logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 點擊底部菜單: {text}")

# ============ OSC 功能回調 ============
async def call_menu_callback(update, context):
    """呼叫菜單 - 顯示 OSC 完整功能內聯鍵盤（根據帳號狀態動態顯示）"""
    query = update.callback_query
    await query.answer()

    user = query.from_user

    # 異步檢查用戶是否已綁定 OSC 帳號
    has_osc_account = False
    try:
        async with db_pool.cursor() as cursor:
            await cursor.execute('SELECT osc_username FROM users WHERE user_id = ?', (user.id,))
            row = await cursor.fetchone()
            has_osc_account = row and row[0] is not None
    except Exception as e:
        logging.warning(f"檢查用戶帳號狀態失敗: {e}")

    text = "📋 ☻OSC 智能機器人 - 主選單\n\n請選擇您要執行的操作："
    await query.edit_message_text(
        text=text,
        reply_markup=get_osc_main_keyboard(has_osc_account),
        parse_mode='HTML'
    )

    logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 打開osc主選單 (帳號狀態: {'已綁定' if has_osc_account else '未綁定'})")

async def my_account_callback(update, context):
    """我的賬戶 - 顯示用戶信息（根據綁定狀態）"""
    query = update.callback_query
    await query.answer()
    user = query.from_user

    try:
        # 異步查詢用戶 OSC 賬號信息
        async with db_pool.cursor() as cursor:
            await cursor.execute('SELECT osc_username, osc_password, osc_balance FROM users WHERE user_id = ?', (user.id,))
            row = await cursor.fetchone()

        if row and row[0]:  # 有綁定
            osc_username, osc_password, osc_balance = row
            text = f"""👤 <b>會員資訊</b>

🆔 Telegram ID：<code>{user.id}</code>
👤 會員帳號：<code>{osc_username}</code>
🔑 會員密碼：<code>{osc_password}</code>
💎 會員等級：Normal
💰 會員餘額：<code>{osc_balance} USDT</code>

📊 數據更新時間：{datetime.now().strftime('%Y/%m/%d %H:%M:%S')}"""
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🎰進入遊戲", web_app={"url": f"https://www.osc168.com/#/?superid=JF8431&introducer=JF8431"})],
                [InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main")]
            ])
        else:
            text = f"""👤 <b>會員資訊</b>

🆔 Telegram ID：<code>{user.id}</code>
👤 會員帳號：<b>尚未綁定</b>
🔑 會員密碼：<b>尚未綁定</b>
💎 會員等級：<b>尚未綁定</b>
💰 會員餘額：<b>尚未綁定</b>

<i>💡 提示：請先註冊並綁定 OSC 帳號以查看完整資訊</i>"""
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("📝立即註冊", web_app={"url": "https://www.osc168.com/#/register?superid=JF8431&introducer=JF8431"})],
                [InlineKeyboardButton("🔗綁定帳號", callback_data="bind_account")],
                [InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main")]
            ])

        await query.edit_message_text(text, reply_markup=keyboard, parse_mode='HTML')
        logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 查看賬戶資訊")

    except Exception as e:
        logging.error(f"my_account_callback 錯誤 ({user.id}): {e}")
        await query.answer("查詢失敗，請重試", show_alert=True)

async def bind_account_callback(update, context):
    """綁定帳號 - 顯示綁定說明"""
    query = update.callback_query
    await query.answer()
    user = query.from_user
    
    text = """🔗 <b>綁定 OSC 帳號</b>

綁定後可同步您的餘額與遊戲數據！

<b>綁定方式：</b>
1️⃣ 點擊下方「📝 綁定指引」查看详细步骤
2️⃣ 完成绑定后即可在此查看完整信息

<i>💡 提醒：如果还没有注册，请先注册账号</i>"""
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝綁定指引", url="https://t.me/osc_support")],
        [InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main")]
    ])
    
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode='HTML')
    logging.info(f"[私聊] 用戶 {user.first_name} {user.id} 查看綁定說明")

# ============ 廣告輪播函數 ============
application = None

async def send_ad():
    global ad_index
    if not ads_data:
        logging.warning("廣告資料為空，跳過發送")
        return
    now = datetime.now()
    if 0 <= now.hour < 7:
        logging.info("夜間時間，跳過廣告發送")
        return
    try:
        current_ad = ads_data[ad_index]
        keyboard = build_ad_keyboard(current_ad.get('buttons', []))
        text = current_ad.get('content', '')
        if not text:
            text = "廣告內容載入失敗"
            logging.error(f"廣告 #{ad_index} 文宣為空")
        if current_ad.get('image'):
            img_path = current_ad['image']
            if img_path.endswith(('.MOV', '.mp4')):
                with open(img_path, 'rb') as f:
                    msg = await application.bot.send_video(
                        chat_id=GROUP_ID,
                        message_thread_id=AD_THREAD_ID,
                        video=f,
                        caption=text,
                        reply_markup=keyboard,
                        parse_mode='HTML'
                    )
                    log_sent_message(GROUP_ID, AD_THREAD_ID, "video", text[:50], f"Message ID: {msg.message_id}")
            else:
                with open(img_path, 'rb') as f:
                    msg = await application.bot.send_photo(
                        chat_id=GROUP_ID,
                        message_thread_id=AD_THREAD_ID,
                        photo=f,
                        caption=text,
                        reply_markup=keyboard,
                        parse_mode='HTML'
                    )
                    log_sent_message(GROUP_ID, AD_THREAD_ID, "photo", text[:50], f"Message ID: {msg.message_id}")
        else:
            msg = await application.bot.send_message(
                chat_id=GROUP_ID,
                message_thread_id=AD_THREAD_ID,
                text=text,
                reply_markup=keyboard,
                parse_mode='HTML',
                disable_web_page_preview=True
            )
            log_sent_message(GROUP_ID, AD_THREAD_ID, "text", text[:50], f"Message ID: {msg.message_id}")
        logging.info(f"[話題{AD_THREAD_ID}] 已發送廣告 #{ad_index + 1} - {current_ad.get('id', '')}")
        ad_index = (ad_index + 1) % len(ads_data)
    except Exception as e:
        logging.error(f"發送廣告失敗: {e}")

# ============ 主程序 ============
async def main():
    global TOKEN, GROUP_ID, application, preset_config, ads_data, blacklist_data
    await init_db()
    load_prizes()
    preset_config = load_preset_config('script/預設圖文.json')
    ads_data = load_ads_from_json('script/廣告輪播.json')
    load_button_mappings('script/按鈕響應.json')
    blacklist_data = load_blacklist_from_json('script/黑名單.json')

    TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    GROUP_ID = int(os.getenv("GROUP_ID"))
    CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))  # 可选的频道ID
    application = Application.builder().token(TOKEN).build()

    await application.bot.send_message(chat_id=OWNER_ID, text="🤖 機器人已啟動並運行")
    
    for topic_id in preset_config:
        config = preset_config[topic_id]
        keyboard = build_preset_keyboard(topic_id)
        text = config['text']
        if not text:
            logging.error(f"話題 {topic_id} 文宣為空，跳過發送")
            continue
        try:
            if config.get('image'):
                img_path = config['image']
                if not os.path.exists(img_path):
                    logging.error(f"話題 {topic_id} 圖片不存在: {img_path}")
                    continue
                if img_path.endswith(('.MOV', '.mp4')):
                    with open(img_path, 'rb') as f:
                        msg = await application.bot.send_video(
                            chat_id=GROUP_ID,
                            message_thread_id=topic_id,
                            video=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode='HTML'
                        )
                        log_sent_message(GROUP_ID, topic_id, "video", text[:50], f"Message ID: {msg.message_id}")
                else:
                    with open(img_path, 'rb') as f:
                        msg = await application.bot.send_photo(
                            chat_id=GROUP_ID,
                            message_thread_id=topic_id,
                            photo=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode='HTML'
                        )
                        log_sent_message(GROUP_ID, topic_id, "photo", text[:50], f"Message ID: {msg.message_id}")
            else:
                msg = await application.bot.send_message(
                    chat_id=GROUP_ID,
                    message_thread_id=topic_id,
                    text=text,
                    reply_markup=keyboard,
                    parse_mode='HTML',
                    disable_web_page_preview=True
                )
                log_sent_message(GROUP_ID, topic_id, "text", text[:50], f"Message ID: {msg.message_id}")
            logging.info(f"[話題{topic_id}] 已發送置頂訊息，文宣長度: {len(text)}")
        except Exception as e:
            logging.error(f"發送話題 {topic_id} 置頂訊息失敗: {e}")
    
    logging.info("所有話題置頂訊息已發送")

    # 开机时立即发送一则广告
    try:
        await send_ad()
        logging.info("開機廣告已發送")
    except Exception as e:
        logging.error(f"開機廣告發送失敗: {e}")

    # 发布频道文章
    if CHANNEL_ID != 0:
        try:
            channel_text = """1️⃣ 關注機器人👉 ㍿ 𝙊𝙎𝘾一槍過群管 ☻ (https://t.me/KooTinLBoT)
2️⃣ 關注官方頻道👉 ㍿ 𝙊𝙎𝘾智能頻道 ☻ (https://t.me/OSC_SmartChannel)
3️⃣ 返回官方群組👉 ㍿ 𝙊𝙎𝘾台水簽到版 ☻  (https://t.me/Taiwan_Games/4)

🚫 聊天版塊嚴禁事項：
• 嚴禁未經許可的私發廣告或導流連結。
• 涉及詐騙、造謠或惡意攻擊者，直接封禁。
• ☻ 轉帳交易請務必先與主帳 8755009995 通話確認，切勿私下匯款。

• 獲取積分請至：📅 簽到版
• 獲取最新聊天：📰 聊天版
━━━━━━━━━━━━━━
⚠️ 資訊繁雜，請自行甄別內容真偽！"""

            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🗯️前往群組", url="https://t.me/Taiwan_Games/4")]])

            img_path = "account/2-1-1.png"
            if os.path.exists(img_path):
                with open(img_path, 'rb') as f:
                    msg = await application.bot.send_photo(
                        chat_id=CHANNEL_ID,
                        photo=f,
                        caption=channel_text,
                        reply_markup=keyboard,
                        parse_mode='HTML'
                    )
                    log_sent_message(CHANNEL_ID, None, "photo", channel_text[:50], f"Message ID: {msg.message_id}")
                    logging.info(f"[頻道] 已發布歡迎文章，Message ID: {msg.message_id}")
            else:
                logging.warning(f"頻道圖片不存在: {img_path}")
        except Exception as e:
            logging.error(f"發送頻道文章失敗: {e}")

    async def error_handler(update, context):
        logging.error(f"錯誤: {context.error}")
        if "Query is too old" not in str(context.error):
            logging.exception("詳細錯誤:")
    application.add_error_handler(error_handler)

    application.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, new_member))
    application.add_handler(MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, left_member))
    # 自動刪除其他系統狀態訊息（置頂、話題建立/編輯/關閉/ reopen、換群名、換群組頭像等）
    application.add_handler(MessageHandler(
        filters.StatusUpdate.ALL & ~filters.StatusUpdate.NEW_CHAT_MEMBERS & ~filters.StatusUpdate.LEFT_CHAT_MEMBER,
        delete_status_message
    ))
    # 頻道成員加入事件處理（需機器人為頻道管理員）
    if CHANNEL_ID != 0:
        application.add_handler(ChatMemberHandler(channel_member_join))
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("adsup", adsup_command))
    application.add_handler(CommandHandler("Sign", sign_command))
    application.add_handler(CommandHandler("blacklist", blacklist_command))
    application.add_handler(CommandHandler("reload", reload_command))
    application.add_handler(CallbackQueryHandler(signin_callback, pattern="^signin$"))
    application.add_handler(CallbackQueryHandler(do_signin_callback, pattern="^do_signin$"))
    application.add_handler(CallbackQueryHandler(points_callback, pattern="^points$"))
    application.add_handler(CallbackQueryHandler(back_callback, pattern="^back$"))
    application.add_handler(CallbackQueryHandler(start_checkin_callback, pattern="^start_checkin$"))
    application.add_handler(CallbackQueryHandler(invite_friends_callback, pattern="^invite_friends$"))
    application.add_handler(CallbackQueryHandler(back_to_main_callback, pattern="^back_to_main$"))
    # 新增 OSC 功能回调
    application.add_handler(CallbackQueryHandler(call_menu_callback, pattern="^call_menu$"))
    application.add_handler(CallbackQueryHandler(my_account_callback, pattern="^my_account$"))
    application.add_handler(CallbackQueryHandler(bind_account_callback, pattern="^bind_account$"))
    application.add_handler(CallbackQueryHandler(unrestrict_callback, pattern="^unrestrict$"))
    application.add_handler(CallbackQueryHandler(spin_wheel_callback, pattern="^spin_wheel$"))
    
    # 處理底部菜單文本消息（僅私聊）
    application.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, handle_menu_button))

    scheduler = AsyncIOScheduler(timezone="Asia/Taipei")
    # 修改为整点发送（每小时的0分发送一次）
    scheduler.add_job(send_ad, 'cron', hour='*', minute='0')
    scheduler.start()
    logging.info("廣告輪播排程已啟動（整點發送）")

    print("✅ 台水群管理機器人啟動完成")
    print("✅ 所有功能載入成功")
    print("=" * 50)
    print("機器人運行中，日誌如下:")
    print("=" * 50)

    await application.run_polling(close_loop=False, poll_interval=30, timeout=30)

    # 关闭数据库连接
    if db_pool:
        await db_pool.close()

if __name__ == '__main__':
    asyncio.run(main())