# ============================================================
#   🤖 kEn_erls Multi-Checker Telegram Bot
#   Core Logic & Menu System by @kEn_erls
# ============================================================

import os
import glob
import time
import json
import random
import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    filters, ContextTypes
)
from telegram.constants import ParseMode

import config
from tracker import Tracker
from checkers import (
    capcut, hotmail, expressvpn, purevpn,
    hbo, jiohotstar, surfshark, netflix, prime, spotify, openai
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

os.makedirs(config.RESULTS_DIR, exist_ok=True)
os.makedirs("images", exist_ok=True)
executor = ThreadPoolExecutor(max_workers=config.MAX_THREADS)

MEDIA_CACHE_FILE = os.path.join(config.RESULTS_DIR, "media_cache.json")

CHECKER_CONFIGS = {
    "capcut": {"name": "🎬 CapCut VIP", "type": "login"},
    "hotmail": {"name": "📧 Hotmail Pro", "type": "login"},
    "expressvpn": {"name": "🌐 ExpressVPN Pro", "type": "login"},
    "purevpn": {"name": "🔒 PureVPN Shield", "type": "login"},
    "openai": {"name": "🤖 ChatGPT Plus", "type": "cookie"},
    "hbo": {"name": "📺 HBO Max VIP", "type": "cookie"},
    "jiohotstar": {"name": "🎥 JioHotstar Pro", "type": "cookie"},
    "surfshark": {"name": "🦈 Surfshark VPN", "type": "cookie"},
    "netflix": {"name": "🍿 Netflix Ultra", "type": "cookie"},
    "prime": {"name": "🎞️ Prime Video VIP", "type": "cookie"},
    "spotify": {"name": "🎵 Spotify Premium", "type": "cookie"},
}


def is_admin(user_id: int) -> bool:
    if not config.ADMIN_IDS:
        return True
    return user_id in config.ADMIN_IDS


def get_main_menu() -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton("━━━ 🔑 LOGIN COMBO CHECKERS ━━━", callback_data="noop")],
        [
            InlineKeyboardButton("🎬 CapCut VIP", callback_data="chk_capcut"),
            InlineKeyboardButton("📧 Hotmail Pro", callback_data="chk_hotmail"),
        ],
        [
            InlineKeyboardButton("🌐 ExpressVPN Pro", callback_data="chk_expressvpn"),
            InlineKeyboardButton("🔒 PureVPN Shield", callback_data="chk_purevpn"),
        ],
        [InlineKeyboardButton("━━━ 🤖 AI & COOKIE SUITE ━━━", callback_data="noop")],
        [
            InlineKeyboardButton("🤖 ChatGPT Plus", callback_data="chk_openai"),
            InlineKeyboardButton("🍿 Netflix Ultra", callback_data="chk_netflix"),
        ],
        [
            InlineKeyboardButton("🎵 Spotify Premium", callback_data="chk_spotify"),
            InlineKeyboardButton("📺 HBO Max VIP", callback_data="chk_hbo"),
        ],
        [
            InlineKeyboardButton("🎞️ Prime Video VIP", callback_data="chk_prime"),
            InlineKeyboardButton("🎥 JioHotstar Pro", callback_data="chk_jiohotstar"),
        ],
        [
            InlineKeyboardButton("🦈 Surfshark VPN", callback_data="chk_surfshark"),
        ],
        [InlineKeyboardButton("━━━━━━━━━━━━━━━━━━━━━━━━━━━━", callback_data="noop")],
        [
            InlineKeyboardButton("📊 Live Suite Analytics", callback_data="menu_tracker"),
            InlineKeyboardButton("❓ Help Guide", callback_data="menu_help"),
        ],
        [
            InlineKeyboardButton("🛑 Abort / Reset Menu", callback_data="menu_cancel"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


def get_back_menu(checker_title: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"⚡ ACTIVE: {checker_title} ⚡", callback_data="noop")],
        [InlineKeyboardButton("📊 Live Stats", callback_data="menu_tracker"), InlineKeyboardButton("❓ Help Guide", callback_data="menu_help")],
        [InlineKeyboardButton("🔙 Return to Main Menu", callback_data="menu_cancel")]
    ])


async def _background_cache_worker(bot, chat_id):
    valid_vids = (".mp4", ".mov", ".mkv")
    vid_files = [f for f in glob.glob("images/*.*") if f.lower().endswith(valid_vids)]
    if not vid_files: return

    cache_dict = {}
    if os.path.exists(MEDIA_CACHE_FILE):
        try:
            with open(MEDIA_CACHE_FILE, "r", encoding="utf-8") as cf:
                cache_dict = json.load(cf)
        except Exception: pass

    for vid in vid_files:
        vname = os.path.basename(vid)
        if vname in cache_dict: continue
        try:
            with open(vid, "rb") as vf:
                sent = await bot.send_video(
                    chat_id=chat_id,
                    video=vf,
                    caption="⚡ Silently caching large video in background...",
                    disable_notification=True,
                    read_timeout=120,
                    write_timeout=120,
                    connect_timeout=120
                )
                if sent.video:
                    cache_dict[vname] = sent.video.file_id
                    with open(MEDIA_CACHE_FILE, "w", encoding="utf-8") as cf:
                        json.dump(cache_dict, cf, indent=2)
                await sent.delete()
        except Exception as e:
            logger.warning(f"Background pre-cache failed for {vname}: {e}")


async def send_random_media(bot, chat_id: int, caption_text: str, reply_markup=None, msg_to_delete=None):
    valid_exts = (".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".mkv", ".gif")
    local_files = [f for f in glob.glob("images/*.*") if f.lower().endswith(valid_exts)]

    cache_dict = {}
    if os.path.exists(MEDIA_CACHE_FILE):
        try:
            with open(MEDIA_CACHE_FILE, "r", encoding="utf-8") as cf:
                raw_cache = json.load(cf)
                cache_dict = {k: v for k, v in raw_cache.items() if k.lower().endswith(valid_exts)}
        except Exception:
            pass

    if msg_to_delete:
        try: await msg_to_delete.delete()
        except Exception: pass

    if not local_files and not cache_dict:
        await bot.send_message(chat_id=chat_id, text=caption_text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)
        return

    all_names = list(set([os.path.basename(f) for f in local_files] + list(cache_dict.keys())))
    chosen_name = random.choice(all_names)
    cached_id = cache_dict.get(chosen_name)
    is_vid = chosen_name.lower().endswith((".mp4", ".mov", ".mkv"))

    if cached_id:
        try:
            if is_vid:
                await bot.send_video(chat_id=chat_id, video=cached_id, caption=caption_text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)
            else:
                await bot.send_photo(chat_id=chat_id, photo=cached_id, caption=caption_text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)
            return
        except Exception as e:
            logger.warning(f"Cached cloud ID invalid for {chosen_name}: {e}")

    local_path = os.path.join("images", chosen_name)
    if not os.path.exists(local_path):
        await bot.send_message(chat_id=chat_id, text=caption_text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)
        return

    try:
        with open(local_path, "rb") as mf:
            if is_vid:
                sent = await bot.send_video(chat_id=chat_id, video=mf, caption=caption_text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN, read_timeout=120, write_timeout=120, connect_timeout=120)
                file_id = sent.video.file_id if sent.video else None
            else:
                sent = await bot.send_photo(chat_id=chat_id, photo=mf, caption=caption_text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN, read_timeout=60, write_timeout=60)
                file_id = sent.photo[-1].file_id if sent.photo else None

            if file_id:
                cache_dict[chosen_name] = file_id
                try:
                    with open(MEDIA_CACHE_FILE, "w", encoding="utf-8") as cf:
                        json.dump(cache_dict, cf, indent=2)
                except Exception: pass
        return
    except Exception as e:
        logger.warning(f"Failed uploading media {chosen_name}: {e}")
        await bot.send_message(chat_id=chat_id, text=caption_text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not is_admin(user.id):
        await update.message.reply_text("🚫 You are not authorized to use this bot.")
        return

    Tracker.record_user(user.id)

    if not context.user_data.get("bg_worker_started"):
        context.user_data["bg_worker_started"] = True
        context.application.create_task(_background_cache_worker(context.bot, user.id))

    welcome_text = (
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┇  ⚡ *kEn_erls CYBER SUITE v1.0* ⚡  ┇\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"👋 Welcome back, `{user.first_name}`!\n"
        f"🚀 *System:* `ONLINE 🟢` | *Speed:* `Turbo 0.01s`\n\n"
        f"🛸 *Universal Engine Capabilities:*\n"
        f"  ├── 📄 Combo `.txt` & `.zip` Archives\n"
        f"  └── 💬 Single Credentials / Cookie Text\n\n"
        f"👇 *Select an organized module below:*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👑 *Core Powered by @kEn_erls*"
    )
    await send_random_media(context.bot, update.effective_chat.id, welcome_text, reply_markup=get_main_menu())


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        f"┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
        f"┇      ❓ *CYBER USER GUIDE*       ┇\n"
        f"┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        f"1️⃣ Tapping any checker button puts the bot in listening mode.\n"
        f"2️⃣ *For Login Checkers* (CapCut, Hotmail, VPNs):\n"
        f"   • Send a `.txt` or `.zip` file with `email:password` per line.\n"
        f"3️⃣ *For Cookie Checkers* (Netflix, Spotify, HBO, etc.):\n"
        f"   • Upload your exported cookie `.txt` or a `.zip` of cookies.\n"
        f"4️⃣ Type /cancel at any time to stop a job.\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👑 *Created & Maintained by @kEn_erls*"
    )
    chat_id = update.effective_chat.id
    del_msg = update.callback_query.message if update.callback_query else None
    await send_random_media(context.bot, chat_id, help_text, reply_markup=get_main_menu(), msg_to_delete=del_msg)


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if "active_checker" in context.user_data:
        del context.user_data["active_checker"]
    context.user_data["abort_job"] = True
    chat_id = update.effective_chat.id
    del_msg = update.callback_query.message if update.callback_query else None
    await send_random_media(context.bot, chat_id, "🚫 *Active operation aborted. Menu reset.*", reply_markup=get_main_menu(), msg_to_delete=del_msg)


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = update.effective_user.id
    chat_id = query.message.chat_id

    if not is_admin(user_id):
        await query.answer("🚫 Not authorized.", show_alert=True)
        return

    data = query.data
    if data == "noop":
        await query.answer("✨ Choose an active module or command below!", show_alert=False)
        return

    await query.answer()

    if data == "menu_cancel":
        await cancel_command(update, context)
        return
    elif data == "menu_help":
        await help_command(update, context)
        return
    elif data == "menu_tracker":
        await send_random_media(context.bot, chat_id, Tracker.get_summary(), reply_markup=get_main_menu(), msg_to_delete=query.message)
        return

    if data.startswith("chk_"):
        checker_key = data.split("_", 1)[1]
        cfg = CHECKER_CONFIGS.get(checker_key)
        if not cfg:
            return

        context.user_data["active_checker"] = checker_key
        context.user_data["abort_job"] = False

        prompt_text = (
            f"┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓\n"
            f"┇      {cfg['name']} *READY*       ┇\n"
            f"┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
            f"⚡ *Engine:* `Multi-Threaded Turbo`\n"
            f"🎯 *Mode:* `{'🔑 Login Combo (user:pass)' if cfg['type']=='login' else '🍪 Raw Cookie / JSON'}`\n\n"
        )
        if cfg["type"] == "login":
            prompt_text += (
                f"📥 Send your combo `.txt` or `.zip` archive\n"
                f"💬 OR reply with single `email:password`\n\n"
            )
        else:
            prompt_text += (
                f"🍪 Upload your exported cookie `.txt` or `.zip` archive\n"
                f"💬 OR paste raw cookie text below\n\n"
            )

        prompt_text += f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n👑 *Powered by @kEn_erls*"

        await send_random_media(context.bot, chat_id, prompt_text, reply_markup=get_back_menu(cfg['name']), msg_to_delete=query.message)


async def safe_edit(msg_obj, text_str: str, use_md: bool = True):
    if not msg_obj: return
    try:
        if use_md:
            await msg_obj.edit_text(text_str, parse_mode=ParseMode.MARKDOWN)
        else:
            await msg_obj.edit_text(text_str)
    except Exception:
        try: await msg_obj.edit_text(text_str)
        except Exception: pass


def _run_single_check(checker_key: str, cred_or_cookie: str, password: str = None) -> dict:
    try:
        if checker_key == "capcut":
            return capcut.check(cred_or_cookie, password)
        elif checker_key == "hotmail":
            return hotmail.check(cred_or_cookie, password)
        elif checker_key == "expressvpn":
            return expressvpn.check(cred_or_cookie, password)
        elif checker_key == "purevpn":
            return purevpn.check(cred_or_cookie, password)
        elif checker_key == "openai":
            return openai.check_cookie_content(cred_or_cookie)
        elif checker_key == "hbo":
            return hbo.check_cookie_content(cred_or_cookie)
        elif checker_key == "jiohotstar":
            return jiohotstar.check_cookie_content(cred_or_cookie)
        elif checker_key == "surfshark":
            return surfshark.check_cookie_content(cred_or_cookie)
        elif checker_key == "netflix":
            return netflix.check_cookie_content(cred_or_cookie)
        elif checker_key == "prime":
            return prime.check_cookie_content(cred_or_cookie)
        elif checker_key == "spotify":
            return spotify.check_cookie_content(cred_or_cookie)
        return {"status": "error", "info": {"reason": "Unknown checker"}}
    except Exception as e:
        logger.error(f"Checker exception in {checker_key}: {e}")
        return {"status": "error", "info": {"reason": str(e)[:80]}}


async def input_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        return

    checker_key = context.user_data.get("active_checker")
    msg = update.message

    if not checker_key:
        if msg.video:
            try:
                with open(MEDIA_CACHE_FILE, "w", encoding="utf-8") as cf:
                    json.dump({"video_file_id": msg.video.file_id}, cf)
                await msg.reply_text("⚡ *Nanosecond Video Cached Successfully!*\nYour `/start` menu will now load instantly in 0.01s with this video!", parse_mode=ParseMode.MARKDOWN)
            except Exception as e:
                await msg.reply_text(f"❌ Cache error: {e}")
            return
        elif msg.document and msg.document.mime_type and "video" in msg.document.mime_type:
            try:
                with open(MEDIA_CACHE_FILE, "w", encoding="utf-8") as cf:
                    json.dump({"video_file_id": msg.document.file_id}, cf)
                await msg.reply_text("⚡ *Nanosecond Video Document Cached!*\nYour `/start` menu will now load instantly in 0.01s with this video!", parse_mode=ParseMode.MARKDOWN)
            except Exception as e:
                await msg.reply_text(f"❌ Cache error: {e}")
            return
        return

    cfg = CHECKER_CONFIGS.get(checker_key)

    raw_items = []

    if msg.document:
        doc = msg.document
        fn = doc.file_name.lower()
        if fn.endswith(".zip"):
            status_msg = await msg.reply_text("📦 Downloading & unpacking ZIP archive...")
            try:
                tg_file = await context.bot.get_file(doc.file_id)
                byte_arr = await tg_file.download_as_bytearray()
                import zipfile, io
                with zipfile.ZipFile(io.BytesIO(byte_arr), "r") as zf:
                    for zinfo in zf.infolist():
                        if zinfo.is_dir() or zinfo.filename.startswith("__MACOSX") or zinfo.filename.startswith("."):
                            continue
                        if zinfo.filename.lower().endswith((".txt", ".json", ".cookies")):
                            content_bytes = zf.read(zinfo.filename)
                            decoded_str = content_bytes.decode("utf-8", errors="ignore").strip()
                            if decoded_str:
                                if cfg["type"] == "cookie":
                                    raw_items.append((zinfo.filename, decoded_str))
                                else:
                                    for line in decoded_str.splitlines():
                                        raw_items.append(line)
                await status_msg.delete()
            except Exception as e:
                await safe_edit(status_msg, f"❌ Failed processing archive: {e}", use_md=False)
                return
        elif fn.endswith((".txt", ".json", ".cookies")):
            status_msg = await msg.reply_text("📥 Downloading file...")
            try:
                tg_file = await context.bot.get_file(doc.file_id)
                byte_arr = await tg_file.download_as_bytearray()
                decoded_str = byte_arr.decode("utf-8", errors="ignore").strip()
                await status_msg.delete()
                if cfg["type"] == "cookie":
                    raw_items.append((doc.file_name, decoded_str))
                else:
                    for line in decoded_str.splitlines():
                        raw_items.append(line)
            except Exception as e:
                await safe_edit(status_msg, f"❌ Failed downloading file: {e}", use_md=False)
                return
        else:
            await msg.reply_text("❌ Please send a `.txt`, `.json`, `.cookies`, or `.zip` file.")
            return
    elif msg.text:
        text_str = msg.text.strip()
        if cfg["type"] == "cookie":
            raw_items.append(("pasted_cookie.txt", text_str))
        else:
            for line in text_str.splitlines():
                raw_items.append(line)
    else:
        return

    if not raw_items:
        await msg.reply_text("❌ No valid input found.")
        return

    if cfg["type"] == "cookie":
        if len(raw_items) == 1:
            fn, content = raw_items[0]
            status_msg = await msg.reply_text(f"🔍 Checking {cfg['name']} Cookie...")
            loop = asyncio.get_event_loop()
            res = await loop.run_in_executor(executor, _run_single_check, checker_key, content)

            st = res.get("status", "error").upper()
            info = res.get("info", {})
            info_str = "\n".join(f"• *{k.title()}*: `{str(v).replace('`', '')}`" for k, v in info.items())

            emoji_icon = "✅" if st == "HIT" else "🆓" if st == "FREE" else "❌"
            resp_text = (
                f"{emoji_icon} *{cfg['name']} Result: {st}*\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"{info_str}\n\n"
                f"⚡ *Checked by @kEn_erls*"
            )
            await safe_edit(status_msg, resp_text)
            Tracker.record_job(checker_key, 1, 1 if st == "HIT" else 0)
        else:
            total = len(raw_items)
            hits = []
            frees = []
            bads = 0
            errors = 0
            checked = 0

            progress_msg = await msg.reply_text(
                f"⏳ *Starting Bulk Cookie Check: {cfg['name']}*\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📁 Loaded: `{total}` cookie files\n"
                f"⚡ Threads: `{config.MAX_THREADS}`\n\n"
                f"Checking in progress..."
            )

            loop = asyncio.get_event_loop()
            start_time = time.time()
            last_edit = time.time()

            for i in range(0, total, config.MAX_THREADS):
                if context.user_data.get("abort_job"):
                    await msg.reply_text("🚫 Job aborted by user.")
                    break

                batch = raw_items[i:i + config.MAX_THREADS]
                tasks = [
                    loop.run_in_executor(executor, _run_single_check, checker_key, ck_content)
                    for fn, ck_content in batch
                ]
                results = await asyncio.gather(*tasks)

                for (fn, ck_content), r in zip(batch, results):
                    checked += 1
                    st = r.get("status", "error")
                    if st == "hit":
                        hits.append((fn, ck_content, r.get("info", {})))
                    elif st == "free":
                        frees.append((fn, ck_content))
                    elif st in ["dead", "device_limit"]:
                        bads += 1
                    else:
                        errors += 1

                now = time.time()
                if now - last_edit > 4.0 or checked == total:
                    last_edit = now
                    elapsed = max(1.0, now - start_time)
                    cpm = int((checked / elapsed) * 60)
                    prog_text = (
                        f"⏳ *Bulk Cookie Check: {cfg['name']}*\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"📊 Progress: `{checked}/{total}` ({int(checked/total*100)}%)\n"
                        f"✅ Hits: `{len(hits)}` | 🆓 Free: `{len(frees)}`\n"
                        f"❌ Dead: `{bads}` | ⚠️ Errors: `{errors}`\n"
                        f"⚡ Speed: `{cpm} CPM`\n\n"
                        f"💎 *Powered by @kEn_erls*"
                    )
                    await safe_edit(progress_msg, prog_text)

            dt_str = time.strftime("%Y%m%d_%H%M%S")
            out_file_path = os.path.join(config.RESULTS_DIR, f"{checker_key}_cookie_hits_{dt_str}.txt")
            if hits:
                with open(out_file_path, "w", encoding="utf-8") as out_f:
                    out_f.write(f"# {cfg['name']} Working Premium Cookies (@kEn_erls)\n\n")
                    for fn, ck_content, inf in hits:
                        inf_s = " | ".join(f"{k}: {v}" for k, v in inf.items())
                        out_f.write(f"# File: {fn} | {inf_s}\n{ck_content}\n\n============================================================\n\n")

            final_summary = (
                f"🎉 *Bulk Cookie Check Completed!*\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🍪 Checker: {cfg['name']}\n"
                f"📁 Total Checked: `{checked}` files\n"
                f"✅ Premium Cookies: `{len(hits)}`\n"
                f"🆓 Free Cookies: `{len(frees)}`\n"
                f"❌ Dead Cookies: `{bads}`\n"
                f"⏱️ Time Taken: `{round(time.time() - start_time, 1)}s`\n\n"
                f"👑 *Suite by @kEn_erls*"
            )
            await safe_edit(progress_msg, final_summary)
            Tracker.record_job(checker_key, checked, len(hits))
            if hits and os.path.exists(out_file_path):
                with open(out_file_path, "rb") as doc_f:
                    await msg.reply_document(
                        document=doc_f,
                        filename=os.path.basename(out_file_path),
                        caption=f"📁 {len(hits)} Working Cookies (@kEn_erls)"
                    )

    elif cfg["type"] == "login":
        accounts = []
        for line in raw_items:
            line = line.strip()
            if ":" in line and not line.startswith("#"):
                p = line.split(":", 1)
                if len(p) == 2 and p[0].strip() and p[1].strip():
                    accounts.append((p[0].strip(), p[1].split("|")[0].strip()))

        if not accounts:
            await msg.reply_text("❌ No valid `email:password` format found.")
            return

        if len(accounts) == 1:
            email, pw = accounts[0]
            status_msg = await msg.reply_text(f"🔍 Checking `{email}`...")
            loop = asyncio.get_event_loop()
            res = await loop.run_in_executor(executor, _run_single_check, checker_key, email, pw)

            st = res.get("status", "error").upper()
            info = res.get("info", {})
            info_str = "\n".join(f"• *{k.title()}*: `{str(v).replace('`', '')}`" for k, v in info.items())

            emoji_icon = "✅" if st == "HIT" else "🆓" if st == "FREE" else "❌"
            resp_text = (
                f"{emoji_icon} *{cfg['name']} Result: {st}*\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📧 `{email}:{pw}`\n"
                f"{info_str}\n\n"
                f"⚡ *Checked by @kEn_erls*"
            )
            await safe_edit(status_msg, resp_text)
            Tracker.record_job(checker_key, 1, 1 if st == "HIT" else 0)
        else:
            total = min(len(accounts), config.MAX_ACCOUNTS)
            accounts = accounts[:total]
            hits = []
            frees = []
            bads = 0
            errors = 0
            checked = 0

            progress_msg = await msg.reply_text(
                f"⏳ *Starting Bulk Check: {cfg['name']}*\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"📊 Total Loaded: `{total}` accounts\n"
                f"⚡ Threads: `{config.MAX_THREADS}`\n\n"
                f"Checking in progress..."
            )

            loop = asyncio.get_event_loop()
            start_time = time.time()
            last_edit = time.time()

            for i in range(0, total, config.MAX_THREADS):
                if context.user_data.get("abort_job"):
                    await msg.reply_text("🚫 Bulk job aborted by user.")
                    break

                batch = accounts[i:i + config.MAX_THREADS]
                tasks = [
                    loop.run_in_executor(executor, _run_single_check, checker_key, em, pw)
                    for em, pw in batch
                ]
                results = await asyncio.gather(*tasks)

                for (em, pw), r in zip(batch, results):
                    checked += 1
                    st = r.get("status", "error")
                    if st == "hit":
                        hits.append((em, pw, r.get("info", {})))
                    elif st == "free":
                        frees.append((em, pw))
                    elif st in ["bad", "expired", "2fa"]:
                        bads += 1
                    else:
                        errors += 1

                now = time.time()
                if now - last_edit > 4.0 or checked == total:
                    last_edit = now
                    elapsed = max(1.0, now - start_time)
                    cpm = int((checked / elapsed) * 60)
                    prog_text = (
                        f"⏳ *Bulk Check: {cfg['name']}*\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"📊 Progress: `{checked}/{total}` ({int(checked/total*100)}%)\n"
                        f"✅ Hits: `{len(hits)}` | 🆓 Free: `{len(frees)}`\n"
                        f"❌ Bad: `{bads}` | ⚠️ Errors: `{errors}`\n"
                        f"⚡ Speed: `{cpm} CPM`\n\n"
                        f"💎 *Powered by @kEn_erls*"
                    )
                    await safe_edit(progress_msg, prog_text)

            dt_str = time.strftime("%Y%m%d_%H%M%S")
            out_file_path = os.path.join(config.RESULTS_DIR, f"{checker_key}_hits_{dt_str}.txt")
            if hits:
                with open(out_file_path, "w", encoding="utf-8") as out_f:
                    out_f.write(f"# {cfg['name']} Hits — Checked by @kEn_erls\n\n")
                    for em, pw, inf in hits:
                        inf_s = " | ".join(f"{k}: {v}" for k, v in inf.items())
                        out_f.write(f"{em}:{pw} | {inf_s}\n")

            final_summary = (
                f"🎉 *Bulk Check Completed!*\n"
                f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🎬 Checker: {cfg['name']}\n"
                f"📊 Total Checked: `{checked}`\n"
                f"✅ Premium Hits: `{len(hits)}`\n"
                f"🆓 Free Accounts: `{len(frees)}`\n"
                f"❌ Failed/Bad: `{bads}`\n"
                f"⏱️ Time Taken: `{round(time.time() - start_time, 1)}s`\n\n"
                f"👑 *Suite by @kEn_erls*"
            )
            await safe_edit(progress_msg, final_summary)
            Tracker.record_job(checker_key, checked, len(hits))
            if hits and os.path.exists(out_file_path):
                with open(out_file_path, "rb") as doc_f:
                    await msg.reply_document(
                        document=doc_f,
                        filename=os.path.basename(out_file_path),
                        caption=f"📁 {len(hits)} Premium Hits (@kEn_erls)"
                    )



def main():
    if config.BOT_TOKEN == "YOUR_BOT_TOKEN_HERE" or not config.BOT_TOKEN:
        logger.error("❌ Please set your BOT_TOKEN in config.py before running!")
        print("\n[!] ERROR: Please set BOT_TOKEN in config.py\n")
        return

    logger.info("🚀 Starting @kEn_erls Multi-Checker Bot...")
    app = Application.builder().token(config.BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT | filters.Document.ALL, input_message_handler))

    print("\n" + "═" * 50)
    print("  🤖 @kEn_erls Multi-Checker Bot is ONLINE!")
    print("  Press Ctrl+C to stop.")
    print("═" * 50 + "\n")

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
