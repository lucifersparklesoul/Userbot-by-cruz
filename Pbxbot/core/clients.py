import asyncio
import glob
import importlib
import os
import sys
from pathlib import Path

import pyroaddon  # pylint: disable=unused-import
from pyrogram import Client
from pyrogram.errors import FloodWait
from pyrogram.enums import ParseMode
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from .config import ENV, Config, Symbols
from .database import db
from .logger import LOGS


class PbxClient(Client):
    def __init__(self) -> None:
        self.users: list[Client] = []
        self.bot: Client = Client(
            name="PBXBOT 2.0",
            api_id=Config.API_ID,
            api_hash=Config.API_HASH,
            bot_token=Config.BOT_TOKEN,
            plugins=dict(root="Pbxbot.plugins.bot"),
        )

    async def start_user(self) -> None:
        sessions = await db.get_all_sessions()
        for i, session in enumerate(sessions):
            try:
                client = Client(
                    name=f"PbxUser#{i + 1}",
                    api_id=Config.API_ID,
                    api_hash=Config.API_HASH,
                    session_string=session["session"],
                )
                await client.start()
                me = await client.get_me()
                self.users.append(client)
                LOGS.info(
                    f"{Symbols.arrow_right * 2} Started User {i + 1}: '{me.first_name}' {Symbols.arrow_left * 2}"
                )
                is_in_logger = await self.validate_logger(client)
                if not is_in_logger:
                    LOGS.warning(
                        f"Client #{i+1}: '{me.first_name}' is not in Logger Group! Check and add manually for proper functioning."
                    )
                for chat in ("https://t.me/PBX_CHAT", "https://t.me/PBX_UPDATE"):
                    try:
                        await client.join_chat(chat)
                    except Exception:
                        pass
            except Exception as e:
                LOGS.error(f"{i + 1}: {e}")

    async def start_bot(self) -> None:
        # Do not let Render restart the process and repeatedly re-authorize the
        # bot. Telegram's FloodWait is mandatory; wait once in-process instead.
        while True:
            try:
                await self.bot.start()
                break
            except FloodWait as error:
                wait_seconds = max(int(error.value), 0) + 2
                LOGS.error(
                    "Telegram is rate-limiting bot authorization. Keeping the "
                    f"process alive and retrying in {wait_seconds} seconds. "
                    "Do not restart this service during the wait."
                )
                await asyncio.sleep(wait_seconds)
        me = await self.bot.get_me()
        LOGS.info(
            f"{Symbols.arrow_right * 2} Started PbxBot Client: '{me.username}' {Symbols.arrow_left * 2}"
        )

    async def load_plugin(self) -> None:
        count = 0
        files = glob.glob("Pbxbot/plugins/user/*.py")
        unload = (await db.get_env(ENV.unload_plugins) or "").split()
        for file in files:
            path = Path(file)
            shortname = path.stem
            if shortname in unload or shortname.startswith("__"):
                continue
            name = "Pbxbot.plugins.user." + shortname
            spec = importlib.util.spec_from_file_location(name, path)
            if spec is None or spec.loader is None:
                LOGS.error(f"Unable to load plugin: {path}")
                continue
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            try:
                spec.loader.exec_module(module)
            except Exception as error:
                # A broken optional plugin should not prevent the remaining
                # plugins and the bot from starting.
                sys.modules.pop(name, None)
                LOGS.exception(f"Unable to load plugin {path}: {error}")
                continue
            count += 1
        LOGS.info(f"{Symbols.bullet * 3} Loaded User Plugin: '{count}' {Symbols.bullet * 3}")

    async def validate_logger(self, client: Client) -> bool:
        try:
            await client.get_chat_member(Config.LOGGER_ID, "me")
            return True
        except Exception:
            return await self.join_logger(client)

    async def join_logger(self, client: Client) -> bool:
        try:
            invite_link = await self.bot.export_chat_invite_link(Config.LOGGER_ID)
            await client.join_chat(invite_link)
            return True
        except Exception:
            return False

    async def start_message(self, version: dict) -> None:
        await self.bot.send_animation(
            Config.LOGGER_ID,
            "https://telegra.ph/file/48a4bb97b1b6e64184223.mp4",
            f"**{Symbols.check_mark} ᴘʙx 2.0 ɪs.ɴᴏᴡ ᴏɴʟɪɴᴇ!**\n\n"
            f"**{Symbols.triangle_right}  ᴄʟɪᴇɴᴛs ➠ ** `{len(self.users)}`\n"
            f"**{Symbols.triangle_right} ᴘʟᴜɢɪɴs ➠ ** `{len(Config.CMD_MENU)}`\n"
            f"**{Symbols.triangle_right} ᴄᴏᴍᴍᴀɴᴅs ➠ ** `{len(Config.CMD_INFO)}`\n"
            f"**{Symbols.triangle_right} sᴛᴀɴ ᴜsᴇʀs ➠ ** `{len(Config.STAN_USERS)}`\n"
            f"**{Symbols.triangle_right} ᴀᴜᴛʜ ᴜsᴇʀs ➠ ** `{len(Config.AUTH_USERS)}`\n\n"
            f"**{Symbols.triangle_right} ᴘʙx 2.0 ᴠᴇʀsɪᴏɴ ➠ ** `{version['Pbxbot']}`\n"
            f"**{Symbols.triangle_right}  ᴘʏʀᴏɢʀᴀᴍ ᴠᴇʀsɪᴏɴ ➠ ** `{version['pyrogram']}`\n"
            f"**{Symbols.triangle_right}  ᴘʏᴛʜᴏɴ ᴠᴇʀsɪᴏɴ ➠ ** `{version['python']}`\n\n"
            f"**</> @PBX_CHAT**",
            parse_mode=ParseMode.MARKDOWN,
            disable_notification=True,
            reply_markup=InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("💫 sᴛᴀʀᴛ ᴍᴇ", url=f"https://t.me/{self.bot.me.username}?start=start"),
                        InlineKeyboardButton("💖 ʀᴇᴘᴏ", url="https://gitlab.com/Badhacker98/PBX_2.0/-/forks/new"),
                    ],
                    [InlineKeyboardButton("⎯꯭̽🇨🇦꯭꯭ ⃪В꯭α꯭∂ ꯭м꯭υ꯭η∂꯭α_꯭آآ⎯꯭ ꯭̽🌸", url="https://t.me/ll_BAD_MUNDA_ll")],
                    [InlineKeyboardButton("🦋 𝐏ʙx 𝐁ᴏᴛ 𝐒ᴜᴘᴘᴏʀᴛ ❤️", url="https://t.me/PBX_UPDATE")],
                ]
            ),
        )

    async def startup(self) -> None:
        LOGS.info(f"{Symbols.bullet * 3} Starting PBX 2.0 Client & User {Symbols.bullet * 3}")
        await self.start_bot()
        await self.start_user()
        await self.load_plugin()


class CustomMethods(PbxClient):
    async def input(self, message: Message) -> str:
        """Get the input from the user."""
        if len(message.command) < 2:
            return ""
        return message.text.split(" ", 1)[1].strip()

    async def edit(
        self,
        message: Message,
        text: str,
        parse_mode: ParseMode = ParseMode.DEFAULT,
        no_link_preview: bool = True,
    ) -> Message:
        """Edit or reply to a message, if possible."""
        if message.from_user and message.from_user.id in Config.STAN_USERS:
            target = message.reply_to_message or message
            return await target.reply_text(text, parse_mode=parse_mode, disable_web_page_preview=no_link_preview)
        return await message.edit_text(text, parse_mode=parse_mode, disable_web_page_preview=no_link_preview)

    async def _delete(self, message: Message, delay: int = 0) -> None:
        await asyncio.sleep(delay)
        await message.delete()

    async def delete(self, message: Message, text: str, delete: int = 10, in_background: bool = True) -> None:
        to_del = await self.edit(message, text)
        if in_background:
            asyncio.create_task(self._delete(to_del, delete))
        else:
            await self._delete(to_del, delete)

    async def error(self, message: Message, text: str, delete: int = 10) -> None:
        to_del = await self.edit(message, f"{Symbols.cross_mark} **Error:** \n\n{text}")
        if delete:
            asyncio.create_task(self._delete(to_del, delete))

    async def _log(self, tag: str, text: str, file: str = None) -> None:
        msg = f"**#{tag.upper()}**\n\n{text}"
        try:
            if file:
                try:
                    await self.bot.send_document(Config.LOGGER_ID, file, caption=msg)
                except Exception:
                    await self.bot.send_message(Config.LOGGER_ID, msg, disable_web_page_preview=True)
            else:
                await self.bot.send_message(Config.LOGGER_ID, msg, disable_web_page_preview=True)
        except Exception as e:
            raise Exception(f"{Symbols.cross_mark} LogErr: {e}") from e

    async def check_and_log(self, tag: str, text: str, file: str = None) -> None:
        status = await db.get_env(ENV.is_logger)
        if status and status.lower() == "true":
            await self._log(tag, text, file)


Pbxbot = CustomMethods()
