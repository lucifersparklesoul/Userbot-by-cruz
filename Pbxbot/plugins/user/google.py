from imdb import Cinemagoer
from pyrogram import Client
from pyrogram.types import Message

from . import HelpMenu, Pbxbot, on_message


@on_message("movie", allow_stan=True)
async def movieSearch(_, message: Message):
    if len(message.command) < 2:
        return await Pbxbot.edit(message, "Give a movie name to search on IMDb.")

    query = await Pbxbot.input(message)
    status = await Pbxbot.edit(message, "Searching IMDb...")

    try:
        # Use the HTTP access system; the default S3 access system expects a
        # local cinemagoer.db file that is not present in Render deployments.
        imdb = Cinemagoer("http")
        results = imdb.search_movie(query)
        if not results:
            return await Pbxbot.delete(status, "No results found.")

        movie = results[0]
        movie_id = movie.movieID
        title = movie.get("long imdb title") or movie.get("title") or query
        url = f"https://www.imdb.com/title/tt{movie_id}/"
        await Pbxbot.edit(status, f"**IMDb result:** [{title}]({url})")
    except Exception as error:
        await Pbxbot.error(status, str(error))


HelpMenu("google").add(
    "movie",
    "<movie name>",
    "Searches IMDb for the given movie name.",
    "movie the shawshank redemption",
).info("IMDb movie search.").done()
