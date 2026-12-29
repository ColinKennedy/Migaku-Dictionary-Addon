"""Download Google Images results into Anki's media folder."""

import time
import typing
from urllib import request

import aqt
from PyQt6.QtCore import Qt

from . import googleimages, miutils

_INSTANCE: typing.Optional[googleimages.Google] = None


def _initialize() -> None:
    global _INSTANCE

    _INSTANCE = googleimages.Google()
    config = miutils.get_main_window().addonManager.getConfig(__name__)

    if not config:
        raise RuntimeError(f'Namespace "{__name__}" has no configuration.')

    _INSTANCE.setSearchRegion(config["googleSearchRegion"])
    _INSTANCE.setSafeSearch(config["safeSearch"])


def _fetch_scaled_image(maxH: int, maxW: int, url: str) -> aqt.QImage:
    # wanna-split: ignore[WS201]
    req = request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_9_3) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/35.0.1916.47 Safari/537.36"
        },
    )
    file = request.urlopen(req).read()
    image = aqt.QImage()
    image.loadFromData(file)
    image = image.scaled(
        aqt.QSize(maxW, maxH),
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )

    return image


# TODO: @ColinKennedy - replace str with False
def _download_image(
    url: str,
    maxW: int,
    maxH: int,
) -> typing.Union[str, typing.Literal[False]]:
    try:
        filename = str(time.time()).replace(".", "") + ".png"
        image = _fetch_scaled_image(maxH, maxW, url)
        image.save(filename)

        return '<img src="' + filename + '">'
    except BaseException:
        return False


def export_images(term: str, howMany: int) -> str:
    """Search for a term's images and export them to the current card."""
    global _INSTANCE

    config = miutils.get_main_window().addonManager.getConfig(__name__)

    if not config:
        raise RuntimeError(f'Namespace "{__name__}" has no configuration.')

    maxW = config["maxWidth"]
    maxH = config["maxHeight"]

    if not _INSTANCE:
        _initialize()

    _INSTANCE = typing.cast(googleimages.Google, _INSTANCE)

    imgSeparator = ""
    imgs = []
    urls = _INSTANCE.search(term, 80) or []

    if len(urls) < 1:
        time.sleep(0.1)
        urls = _INSTANCE.search(term, 80, "countryUS") or []

    for url in urls:
        time.sleep(0.1)

        if img := _download_image(url, maxW, maxH):
            imgs.append(img)

        if len(imgs) == howMany:
            break

    return imgSeparator.join(imgs)
