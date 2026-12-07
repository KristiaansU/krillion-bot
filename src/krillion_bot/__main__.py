"""Start the bot with: python -m krillion_bot"""

from krillion_bot.bot import run
from krillion_bot.config import load_config

if __name__ == "__main__":
    run(load_config())
