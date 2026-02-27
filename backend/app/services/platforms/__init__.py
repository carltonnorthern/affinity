from app.services.platforms.base import BasePlatform
from app.services.platforms.spotify import SpotifyPlatform
from app.services.platforms.imdb import IMDBPlatform
from app.services.platforms.letterboxd import LetterboxdPlatform

PLATFORMS = {
    "spotify": SpotifyPlatform,
    "imdb": IMDBPlatform,
    "letterboxd": LetterboxdPlatform,
}


def get_platform(platform_name: str) -> BasePlatform:
    platform_class = PLATFORMS.get(platform_name)
    if not platform_class:
        raise ValueError(f"Unknown platform: {platform_name}")
    return platform_class()


PLATFORM_INFO = [
    {
        "id": "spotify",
        "name": "Spotify",
        "description": "Import your liked songs, saved albums, and followed artists",
        "auth_type": "oauth",
        "media_types": ["song", "album"],
        "icon": "spotify",
    },
    {
        "id": "imdb",
        "name": "IMDB",
        "description": "Import your watchlist and rated movies/TV shows",
        "auth_type": "scrape",
        "media_types": ["movie", "tv_show"],
        "icon": "imdb",
    },
    {
        "id": "letterboxd",
        "name": "Letterboxd",
        "description": "Import your liked and watched films",
        "auth_type": "scrape",
        "media_types": ["movie"],
        "icon": "letterboxd",
    },
]

__all__ = [
    "BasePlatform",
    "SpotifyPlatform",
    "IMDBPlatform",
    "LetterboxdPlatform",
    "PLATFORMS",
    "PLATFORM_INFO",
    "get_platform",
]
