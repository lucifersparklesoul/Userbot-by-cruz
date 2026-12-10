import asyncio
import re

from pyrogram import Client, filters
from pyrogram.errors import SessionPasswordNeeded
from pyrogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReplyKeyboardRemove,
)

from ..btnsG import gen_inline_keyboard, start_button
from ..btnsK import session_keyboard
from . import START_MSG, BotHelp, Config, Symbols, db, Pbxbot


# Keep pending prompts on the same asyncio loop as Pyrogram's dispatcher. The
# pyroaddon ask/listen helper can create futures on a different loop under
# Python 3.11, causing "future belongs to a different loop" during login.
_pending_replies: dict[tuple[int, int], asyncio.Future] = {}


@Pbxbot.bot.on_message(filters.private & filters.incoming & filters.text, group=-1)
async def _resolve_prompt(_, message: Message):
    if not message.from_user or not message.text:
        return
    key = (message.chat.id, message.from_user.id)
    future = _pending_replies.get(key)
    if future is not None and not future.done():
        future.set_result(message)
        message.stop_propagation()


async def _ask_for_text(client: Client, chat_id: int, user_id: int, prompt: str, timeout: int) -> Message:
    key = (chat_id, user_id)
    if key in _pending_replies:
        raise RuntimeError("Another session prompt is already waiting for your response.")

    loop = asyncio.get_running_loop()
    future = loop.create_future()
    _pending_replies[key] = future
    try:
        await client.send_message(chat_id, prompt)
        return await asyncio.wait_for(future, timeout=timeout)
    finally:
        if _pending_replies.get(key) is future:
            _pending_replies.pop(key, None)
        if not future.done():
            future.cancel()


@Pbxbot.bot.on_message(
    filters.command("session") & Config.AUTH_USERS & filters.private
)
async def session_menu(_, message: Message):
    await message.reply_text(
        "**👻 𝖯𝗅𝖾𝖺𝗌𝖾 𝖼𝗁𝗈𝗈𝗌𝖾 𝖺𝗇 𝗈𝗉𝗍𝗂𝗈𝗇 𝖿𝗋𝗈𝗆 𝖻𝖾𝗅𝗈𝗐:**",
        reply_markup=session_keyboard(),
    )


@Pbxbot.bot.on_message(filters.command("add") & Config.AUTH_USERS & filters.private)
async def add_session(_, message: Message):
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        return await message.reply_text("**Error!** Please provide a valid session string.")

    session_string = parts[1].strip()
    client = Client(
        name="Pbxbot 2.0 manual session",
        session_string=session_string,
        api_id=Config.API_ID,
        api_hash=Config.API_HASH,
        in_memory=True,
    )
    connected = False
    try:
        await client.connect()
        connected = True
        user_id = (await client.get_me()).id
        await db.update_session(user_id, session_string)
        await message.reply_text("**Success!** Session string added to the database.")
    except Exception as error:
        await message.reply_text(f"**Error!** {error}")
    finally:
        if connected:
            await client.disconnect()


@Pbxbot.bot.on_message(filters.regex(r"ᴀᴅᴅ ɴᴇᴡ sᴇssɪᴏɴ 👑") & Config.AUTH_USERS & filters.private)
async def new_session(client: Client, message: Message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    await message.reply_text(
        "**Okay!** Let's set up a new session. Send /cancel at any prompt to stop.",
        reply_markup=ReplyKeyboardRemove(),
    )

    user_client = Client(
        name=f"Pbxbot session setup {user_id}",
        api_id=Config.API_ID,
        api_hash=Config.API_HASH,
        in_memory=True,
    )
    connected = False
    try:
        phone_message = await _ask_for_text(
            client,
            chat_id,
            user_id,
            "**1.** Enter your phone number in international format (for example, `+1234567890`).",
            timeout=120,
        )
        phone_number = (phone_message.text or "").strip()
        if phone_number == "/cancel":
            return await message.reply_text("**Cancelled.**")
        if not re.fullmatch(r"\+[1-9]\d{6,14}", phone_number):
            return await message.reply_text(
                "**Invalid phone number.** Include `+` and the country code, then try `/session` again."
            )

        await user_client.connect()
        connected = True
        sent_code = await user_client.send_code(phone_number)
        otp_message = await _ask_for_text(
            client,
            chat_id,
            user_id,
            "**2.** Enter the Telegram login code you received. You may send /cancel to stop.",
            timeout=300,
        )
        otp = (otp_message.text or "").strip()
        if otp == "/cancel":
            return await message.reply_text("**Cancelled.**")

        try:
            await user_client.sign_in(phone_number, sent_code.phone_code_hash, otp.replace(" ", ""))
        except SessionPasswordNeeded:
            password_message = await _ask_for_text(
                client,
                chat_id,
                user_id,
                "**3.** Enter your Telegram two-step verification password, or send /cancel.",
                timeout=120,
            )
            password = (password_message.text or "").strip()
            if password == "/cancel":
                return await message.reply_text("**Cancelled.**")
            await user_client.check_password(password)

        session_string = await user_client.export_session_string()
        account_id = (await user_client.get_me()).id
        await db.update_session(account_id, session_string)
        await message.reply_text(
            "**Success!** Your session was generated and added to the database. Restart the bot to activate it."
        )
    except asyncio.TimeoutError:
        await message.reply_text("**Timed out.** Start `/session` again when you're ready.")
    except Exception as error:
        await message.reply_text(f"**Login failed:** {error}")
    finally:
        if connected:
            await user_client.disconnect()


@Pbxbot.bot.on_message(filters.regex(r"ᴍᴀɴᴜᴀʟ sᴇssɪᴏɴ 🥳") & Config.AUTH_USERS & filters.private)
async def session_add(_, message: Message):
    await message.reply_text("Send `/add` followed by your Pyrogram session string.")


@Pbxbot.bot.on_message(
    filters.regex(r"ᴅᴇʟᴇᴛᴇ 🚫") & Config.AUTH_USERS & filters.private
)
async def delete_session(_, message: Message):
    all_sessions = await db.get_all_sessions()
    if not all_sessions:
        return await message.reply_text("No sessions found in the database.")

    collection = [(item["user_id"], f"rm_session:{item['user_id']}") for item in all_sessions]
    buttons = gen_inline_keyboard(collection, 2)
    buttons.append([InlineKeyboardButton("Cancel ❌", "auth_close")])
    await message.reply_text(
        "**Choose a session to delete:**",
        reply_markup=InlineKeyboardMarkup(buttons),
    )


@Pbxbot.bot.on_callback_query(filters.regex(r"rm_session"))
async def rm_session_cb(client: Client, cb: CallbackQuery):
    user_id = int(cb.data.split(":")[1])
    all_sessions = await db.get_all_sessions()
    if not all_sessions:
        return await cb.message.delete()

    try:
        owner = await client.get_users(Config.OWNER_ID)
        owner_id = owner.id
        owner_name = owner.first_name
    except Exception:
        owner_id = Config.OWNER_ID
        owner_name = "Owner"
    if cb.from_user.id not in [user_id, owner_id]:
        return await cb.answer(
            f"Access restricted. Only {owner_name} and the session owner can delete this session!",
            show_alert=True,
        )

    await db.rm_session(user_id)
    await cb.answer("Session deleted from the database. Restart the bot to apply changes.", show_alert=True)

    remaining_sessions = await db.get_all_sessions()
    if not remaining_sessions:
        return await cb.message.delete()
    collection = [(item["user_id"], f"rm_session:{item['user_id']}") for item in remaining_sessions]
    buttons = gen_inline_keyboard(collection, 2)
    buttons.append([InlineKeyboardButton("Cancel ❌", "auth_close")])
    await cb.message.edit_reply_markup(InlineKeyboardMarkup(buttons))


@Pbxbot.bot.on_message(filters.regex(r"ʟɪsᴛ 🪧") & filters.private & Config.AUTH_USERS)
async def list_sessions(_, message: Message):
    all_sessions = await db.get_all_sessions()
    if not all_sessions:
        return await message.reply_text("No sessions found in the database.")

    text = f"**{Symbols.cross_mark} Session list:**\n\n"
    for index, session in enumerate(all_sessions, start=1):
        text += f"[{index:02}] {Symbols.bullet} **User ID:** `{session['user_id']}`\n"
    await message.reply_text(text)


@Pbxbot.bot.on_message(filters.regex(r"ʜᴏᴍᴇ 📲") & filters.private & Config.AUTH_USERS)
async def go_home(_, message: Message):
    await message.reply_text("**Home 🏠**", reply_markup=ReplyKeyboardRemove())
    await message.reply_text(
        START_MSG.format(message.from_user.mention),
        reply_markup=InlineKeyboardMarkup(start_button()),
    )


BotHelp("Sessions").add(
    "session", "This command is packed with tools to manage userbot sessions."
).info(
    "Session 🚀"
).done()
