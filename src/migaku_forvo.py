"""Download a word's Forvo audio into Anki's media folder."""

import logging
import time
import typing
from os.path import join
from urllib.request import Request, urlopen

from . import forvodl, miutils

_LOGGER = logging.getLogger(__name__)
_INSTANCE: typing.Optional[forvodl.Forvo] = None


def _initialize() -> None:
    global _INSTANCE

    configuration = miutils.get_main_window().addonManager.getConfig(__name__)

    if not configuration:
        raise RuntimeError(f'Configuration "{__name__}" is not defined.')

    _INSTANCE = forvodl.Forvo(configuration["ForvoLanguage"])


def _download_to_media(url: tuple[str, str, str, str]) -> str:
    req = Request(
        url[2],
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_9_3) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/35.0.1916.47 Safari/537.36"
        },
    )
    file = urlopen(req).read()
    filename = str(time.time()) + ".mp3"
    open(join(miutils.get_main_window().col.media.dir(), filename), "wb").write(file)

    return filename


def _download_audio(urls: list[tuple[str, str, str, str]], count: int) -> list[str]:
    tags: list[str] = []

    for url in urls:
        if len(tags) == count:
            break

        # wanna-split: ignore[WS209]
        try:
            req = Request(
                url[3],
                headers={
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_9_3) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/35.0.1916.47 Safari/537.36",
                },
            )
            file = urlopen(req).read()
            filename = str(time.time()) + ".mp3"
            open(join(miutils.get_main_window().col.media.dir(), filename), "wb").write(
                file
            )
            tags.append("[sound:" + filename + "]")
            success = True
        except BaseException:
            _LOGGER.exception('Unable to read "%s" url.', url)

            success = True

        if success:
            continue

        try:
            filename = _download_to_media(url)
            tags.append("[sound:" + filename + "]")
        except BaseException:
            continue

    return tags


def export_audio(term: str, count: int, lang: str) -> str:
    """Download up to ``count`` pronunciations of a term."""
    global _INSTANCE

    if not _INSTANCE:
        _initialize()

    _INSTANCE = typing.cast(forvodl.Forvo, _INSTANCE)

    audioSeparator = ""
    urls = _INSTANCE.search(term, lang)

    if len(urls) < 1:
        time.sleep(0.1)
        urls = _INSTANCE.search(term)

    tags = _download_audio(urls, count)

    return audioSeparator.join(tags)
