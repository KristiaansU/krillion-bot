"""The Discord bot: capture pastes, /sync and /krillion."""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

import discord
from discord import app_commands

from krillion_bot.config import Config
from krillion_bot.cooldown import Cooldown, time_until_allowed
from krillion_bot.day_query import DayQueryError, resolve_puzzle
from krillion_bot.help_text import HELP_SECTIONS
from krillion_bot.leaderboard import best_lines, day_lines, day_title, summary_lines
from krillion_bot.names import NameCache, with_names
from krillion_bot.parser import InvalidResultError, parse_result
from krillion_bot.puzzle_day import current_puzzle_number, today_in_new_york
from krillion_bot.storage import MemberScore, Storage

log = logging.getLogger("krillion_bot")

SYNC_DAYS = 7
# If this file exists in the working folder at startup, do one full history
# scan and delete it (deploy/reset-db.sh --rescan creates it).
RESCAN_FLAG = Path("RESCAN_ON_NEXT_START")
EMBED_COLOUR = discord.Colour(0xF4A6A0)  # shrimp pink

# What capture() did with a paste, and the reaction a live post gets for it.
# "broken" is a paste whose score or emojis don't add up.
Outcome = Literal["saved", "duplicate", "broken", "wrong_day"]
REACTIONS: dict[Outcome, str] = {
    "saved": "✅",
    "duplicate": "❌",
    "broken": "❌",
    "wrong_day": "⏰",
}


class KrillionBot(discord.Client):
    def __init__(self, config: Config) -> None:
        # Only the gateway events we use: no members, presences, DMs, reactions...
        intents = discord.Intents.none()
        intents.guilds = True  # know the server and its channels
        intents.guild_messages = True  # receive new messages in server channels
        intents.message_content = True  # read the pasted text (privileged)
        super().__init__(intents=intents)

        self.config = config
        self.storage = Storage(config.database_path)
        self.cooldown = Cooldown(config.cooldown_seconds)
        self.names = NameCache()
        self.tree = app_commands.CommandTree(self)
        self.did_first_ready = False
        self._add_commands()

    # --- Capturing results -------------------------------------------------

    def capture(self, message: discord.Message) -> Outcome | None:
        """Store a message if it holds a valid paste of today's puzzle.

        Returns None for anything that isn't a paste (chat, bots, DMs),
        otherwise what happened to it.
        """
        # Discord only sends us messages from channels the bot can view, so
        # channel permissions decide where results are collected.
        if message.author.bot or message.guild is None:
            return None

        try:
            result = parse_result(message.content)
        except InvalidResultError as error:
            log.debug(
                "Skipped broken paste from %s: %s", message.author.display_name, error
            )
            return "broken"
        if result is None:
            return None

        name = message.author.display_name

        # Only the puzzle of the day it was posted counts (New York midnight
        # switch). Uses the message's own time, so /sync of old days still works.
        try:
            posted_day_puzzle = current_puzzle_number(message.created_at)
        except ValueError:
            posted_day_puzzle = 0  # posted before Krillion #1 existed
        if result.puzzle_number != posted_day_puzzle:
            log.debug(
                "Ignored #%d from %s: today is #%d",
                result.puzzle_number,
                name,
                posted_day_puzzle,
            )
            return "wrong_day"

        stored = self.storage.add_post(
            message_id=message.id,
            member_id=message.author.id,
            member_name=message.author.display_name,
            puzzle_number=result.puzzle_number,
            score=result.score,
            emojis=result.emojis,
            posted_at=message.created_at,
        )
        if stored:
            log.debug(
                "Captured #%d: %s scored %d", result.puzzle_number, name, result.score
            )
        else:
            log.debug(
                "Ignored #%d from %s: already have their first post for that day",
                result.puzzle_number,
                name,
            )
        return "saved" if stored else "duplicate"

    def readable_channels(self) -> list[discord.TextChannel]:
        """Text channels where the bot may read the message history."""
        channels = []
        for guild in self.guilds:
            for channel in guild.text_channels:
                allowed = channel.permissions_for(guild.me)
                if allowed.view_channel and allowed.read_message_history:
                    channels.append(channel)
        return channels

    async def scan_history(self, after: datetime | None) -> int:
        """Read old messages in every readable channel. Returns how many were new.

        after=None is a full scan of everything. Otherwise (/sync) messages
        that an earlier scan already read are skipped: each channel remembers
        the time of the last message it scanned.

        Each paste is logged by capture() at debug level, the same as live
        messages; the totals are logged at the end.
        """
        counts = {"saved": 0, "duplicate": 0, "broken": 0, "wrong_day": 0}
        for channel in self.readable_channels():
            mark_key = f"scanned_until:{channel.id}"
            start = after
            mark = self.storage.get_meta(mark_key)
            if after is not None and mark is not None:
                start = max(after, datetime.fromisoformat(mark))

            log.info(
                "Scanning #%s from %s",
                channel.name,
                "the beginning" if start is None else f"{start:%Y-%m-%d %H:%M} UTC",
            )
            last_seen = None
            async for message in channel.history(
                limit=None, after=start, oldest_first=True
            ):
                # No reactions here: old messages shouldn't get new reactions.
                outcome = self.capture(message)
                if outcome is not None:
                    counts[outcome] += 1
                last_seen = message.created_at
            if last_seen is not None:
                self.storage.set_meta(mark_key, last_seen.isoformat())

        log.info(
            "Scan done: %d added, %d ignored (already had that day), "
            "%d ignored (broken), %d ignored (not that day's puzzle)",
            counts["saved"],
            counts["duplicate"],
            counts["broken"],
            counts["wrong_day"],
        )
        return counts["saved"]

    # --- Discord events ----------------------------------------------------

    async def register_commands(self, guild: discord.Guild) -> None:
        # Per-server commands show up instantly (global ones can take an hour).
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)
        log.info("Slash commands registered in %s", guild.name)

    async def on_ready(self) -> None:
        log.info("Logged in as %s", self.user)
        # on_ready can fire again after a reconnect; do this only once.
        if self.did_first_ready:
            return
        self.did_first_ready = True

        for guild in self.guilds:
            await self.register_commands(guild)
        if self.config.full_scan_on_startup or take_rescan_flag():
            await self.scan_history(after=None)

    async def on_guild_join(self, guild: discord.Guild) -> None:
        await self.register_commands(guild)

    async def on_message(self, message: discord.Message) -> None:
        outcome = self.capture(message)
        if outcome is None:
            return
        # Live messages carry the poster's current nickname: keep it.
        if isinstance(message.author, discord.Member):
            self.names.remember(message.author.id, message.author.display_name)
            self.storage.save_names({message.author.id: message.author.display_name})
        try:
            await message.add_reaction(REACTIONS[outcome])
        except discord.HTTPException as error:  # e.g. missing Add Reactions
            log.warning("Could not react in #%s: %s", message.channel, error)

    # --- Current nicknames -----------------------------------------------

    async def current_names(
        self, interaction: discord.Interaction, member_ids: set[int]
    ) -> dict[int, str]:
        """Current server nicknames of these members (those still in the server).

        Looking people up can take a moment, and Discord wants an answer to
        a slash command within 3 seconds, so this defers the reply first if
        it has to ask Discord. Reply with send_reply() afterwards.
        """
        guild = interaction.guild
        if guild is None:  # used in a DM: no nicknames there
            return {}

        async def fetch(member_id: int) -> str | None:
            member = guild.get_member(member_id)  # cached; often not, see below
            if member is None:
                try:
                    # One member by id: works without the privileged Server
                    # Members intent (only listing *all* members needs it).
                    member = await guild.fetch_member(member_id)
                except discord.NotFound:
                    return None  # left the server: keep the stored name
            return member.display_name  # nickname, else global name, else username

        if self.names.missing(member_ids):
            await interaction.response.defer()
        names = await self.names.resolve(member_ids, fetch)
        self.storage.save_names(names)
        return names

    async def all_scores_with_names(
        self, interaction: discord.Interaction
    ) -> dict[int, list[MemberScore]]:
        """Scores for every puzzle, with current nicknames filled in."""
        all_scores = self.storage.all_scores()
        ids = {s.member_id for day in all_scores.values() for s in day}
        names = await self.current_names(interaction, ids)
        return {puzzle: with_names(day, names) for puzzle, day in all_scores.items()}

    @staticmethod
    async def send_reply(
        interaction: discord.Interaction, embed: discord.Embed
    ) -> None:
        if interaction.response.is_done():  # deferred while looking up names
            await interaction.followup.send(embed=embed)
        else:
            await interaction.response.send_message(embed=embed)

    # --- Slash commands ----------------------------------------------------

    async def _on_cooldown(self, interaction: discord.Interaction, key: str) -> bool:
        """Reply privately and return True if this command must wait."""
        wait = self.cooldown.try_use(key, time.monotonic())
        if wait > 0:
            await interaction.response.send_message(
                f"Slow down, try again in {wait:.0f}s.", ephemeral=True
            )
            return True
        return False

    def _add_commands(self) -> None:
        @self.tree.command(name="krillion", description="Krillion leaderboard")
        @app_commands.describe(
            day="143, 05.12.2026, 05.12, yesterday, 3 days ago, last week"
        )
        async def krillion(
            interaction: discord.Interaction, day: str = "today"
        ) -> None:
            query = day.strip().lower()
            if await self._on_cooldown(interaction, f"krillion {query}"):
                return

            try:
                puzzle = resolve_puzzle(query, today_in_new_york(datetime.now(UTC)))
            except DayQueryError as error:
                await interaction.response.send_message(str(error), ephemeral=True)
                return

            scores = self.storage.scores_for_puzzle(puzzle)
            names = await self.current_names(interaction, {s.member_id for s in scores})
            scores = with_names(scores, names)
            embed = discord.Embed(
                title=day_title(puzzle) + " 🦐",
                description=day_lines(scores),
                colour=EMBED_COLOUR,
            )
            if scores:
                plural = "player" if len(scores) == 1 else "players"
                embed.set_footer(text=f"{len(scores)} {plural}")
            await self.send_reply(interaction, embed)

        @self.tree.command(name="wins", description="Krillion wins per player")
        async def wins(interaction: discord.Interaction) -> None:
            if await self._on_cooldown(interaction, "wins"):
                return
            all_scores = await self.all_scores_with_names(interaction)
            embed = discord.Embed(
                title="Krillion wins 🦐",
                description=summary_lines(all_scores),
                colour=EMBED_COLOUR,
            )
            await self.send_reply(interaction, embed)

        @self.tree.command(name="best", description="Everyone's best Krillion score")
        async def best(interaction: discord.Interaction) -> None:
            if await self._on_cooldown(interaction, "best"):
                return
            all_scores = await self.all_scores_with_names(interaction)
            embed = discord.Embed(
                title="Krillion best scores 🦐",
                description=best_lines(all_scores),
                colour=EMBED_COLOUR,
            )
            await self.send_reply(interaction, embed)

        @self.tree.command(
            name="krillion-remove",
            description="Admin: delete a player's result for a day for good",
        )
        @app_commands.describe(
            player="Whose result to remove",
            day="143, 05.12.2026, 05.12, yesterday, ... (default: today)",
        )
        @app_commands.default_permissions(manage_guild=True)  # hidden from others
        @app_commands.guild_only()
        async def krillion_remove(
            interaction: discord.Interaction, player: discord.User, day: str = "today"
        ) -> None:
            # Double check at runtime: server admins can change who sees commands.
            if not interaction.permissions.manage_guild:
                await interaction.response.send_message(
                    "Only server managers can remove results.", ephemeral=True
                )
                return
            try:
                puzzle = resolve_puzzle(day, today_in_new_york(datetime.now(UTC)))
            except DayQueryError as error:
                await interaction.response.send_message(str(error), ephemeral=True)
                return

            had_result = self.storage.remove_entry(player.id, puzzle)
            log.info(
                "%s removed #%d of %s (had a result: %s)",
                interaction.user,
                puzzle,
                player.display_name,
                had_result,
            )
            if had_result:
                text = f"Removed {player.display_name}'s result for #{puzzle}."
            else:
                text = f"{player.display_name} had no result for #{puzzle}."
            await interaction.response.send_message(
                text + " Further posts for that day are ignored.", ephemeral=True
            )

        @self.tree.command(
            name="krillion-help", description="How to use the Krillion bot"
        )
        async def krillion_help(interaction: discord.Interaction) -> None:
            # Only the caller sees it (ephemeral), so no cooldown is needed.
            await interaction.response.send_message(embed=help_embed(), ephemeral=True)

        @self.tree.command(
            name="sync", description=f"Re-read the last {SYNC_DAYS} days of results"
        )
        async def sync(interaction: discord.Interaction) -> None:
            # Server-wide limit, stored in the database so restarts don't reset it.
            now = datetime.now(UTC)
            last = self.storage.get_meta("last_sync")
            wait = time_until_allowed(
                datetime.fromisoformat(last) if last else None,
                now,
                timedelta(hours=self.config.sync_cooldown_hours),
            )
            if wait is not None:
                available = int((now + wait).timestamp())
                await interaction.response.send_message(
                    "/sync was already run recently. "
                    f"Available again <t:{available}:R>.",
                    ephemeral=True,
                )
                return
            self.storage.set_meta("last_sync", now.isoformat())

            # Reading history can take a few seconds; Discord wants an answer
            # within 3, so acknowledge first and reply when done.
            await interaction.response.defer()
            since = datetime.now(UTC) - timedelta(days=SYNC_DAYS)
            new = await self.scan_history(after=since)
            await interaction.followup.send(
                f"Synced the last {SYNC_DAYS} days: {new} new results."
            )


def help_embed() -> discord.Embed:
    embed = discord.Embed(title="Krillion bot 🦐", colour=EMBED_COLOUR)
    for heading, body in HELP_SECTIONS:
        embed.add_field(name=heading, value=body, inline=False)
    return embed


def take_rescan_flag(flag: Path = RESCAN_FLAG) -> bool:
    """True (and remove the flag file) if a one-off full scan was requested."""
    if not flag.exists():
        return False
    flag.unlink()
    log.info("Found %s: running a one-off full history scan", flag)
    return True


def run(config: Config) -> None:
    logging.basicConfig(
        level=logging.DEBUG if config.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("discord").setLevel(logging.INFO)  # its DEBUG is very noisy
    log.info("Debug logging is %s", "ON" if config.debug else "off (set DEBUG=true)")

    bot = KrillionBot(config)
    bot.run(config.token, log_handler=None)  # keep our logging setup
