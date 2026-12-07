"""Compatibility module for the historically misspelled ``scarping`` module.

Keep this correctly spelled import path because plugins use
``Pbxbot.functions.scraping``.
"""

from .scarping import *  # noqa: F403
