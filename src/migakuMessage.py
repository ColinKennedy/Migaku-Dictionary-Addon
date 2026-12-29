# -*- coding: utf-8 -*-

"""Announce new Migaku videos after an update."""

import os
import re
import typing

import requests as req
from anki.hooks import addHook
from aqt import qt, utils, webview

from . import miutils

_MIGAKU_SHOULD_NOT_SHOW_MESSAGE = False
_T = typing.TypeVar("_T")


_addon_path = os.path.dirname(__file__)
_migakuMessage = """
<style>
    body{
    margin:0px;
    padding:0px;
    background-color: white !important;
    }
    h3 {
        margin-top:5px;
        margin-left:15px;
        font-weight: 600;
        font-family: NeueHaas, input mono, sans-serif;
        color: #404040;
    }
    div {
        margin-left:15px;
        line-height: 1.5;
        font-family: Helmet,Freesans,Helvetica,Arial,sans-serif;
        color: #404040;
    }

    span{
        margin-left:15px;
        color:gray;
        font-size:13;
        font-family: Helmet,Freesans,Helvetica,Arial,sans-serif;
    }

    .iframe-wrapper{
        position:relative;
        margin-left:0px;
        line-height: 1;
    }

    .clickable-video-link{
        position:absolute;
        v-index:10;
        width:100%%;
        top:0px;
        left;0px;
        height:20%%;
        margin-left:0px;
        line-height: 1;
        cursor:pointer;

    }
</style>
<body>
<h3><b>Thanks so much for using the Migaku Add-on series!</b></h3>
<div class="center-div">
    If you would like to ensure you don't miss any Migaku updates, or new releases.<br>
    Please consider visiting our <a href="https://migaku.io">website</a>, and following us on <a href="https://www.youtube.com/channel/UCQFe3x4WAgm7joN5daMm5Ew">YouTube</a> and <a href="https://twitter.com/Migaku_Yoga">Twitter</a>!
    <br>Also, please consider supporting Migaku on <a href="https://www.patreon.com/Migaku">Patreon</a> if you have found value in our work!
</div>
<div>
%s
</div>
<script>

        const vids = document.getElementsByClassName("clickable-video-link");
        for (var i = 0; i < vids.length; i++) {
            vids[i].addEventListener("click", function (e) {
                const vidId = e.target.dataset.vid;
                pycmd("openLink:https://www.youtube.com/watch?v=" + vidId);
            });
        }

</script>
</body>
"""


class _Config(typing.TypedDict):
    displayAgain: bool


def _attemptOpenLink(cmd: str) -> None:
    if cmd.startswith("openLink:"):
        utils.openLink(cmd[9:])


def _verify(value: typing.Optional[_T]) -> _T:
    if value is None:  # colint: ignore[API-006]
        raise TypeError("Got empty value. Cannot continue.")

    return value


def _getConfig() -> _Config:
    return typing.cast(
        _Config, miutils.get_main_window().addonManager.getConfig(__name__)
    )


def _saveConfiguration(newConf: dict[str, object]) -> None:
    miutils.get_main_window().addonManager.writeConfig(__name__, newConf)


def _make_video_embeds(videoIds: list[str]) -> list[str]:
    videoEmbeds = []
    count = 0

    for vid in videoIds:
        if count > 6:
            break

        count += 1

        if count == 1:
            videoEmbeds.append("<h2>Check Out Our Latest Release:</h2>")
            videoEmbeds.append(
                '<div class="iframe-wrapper"><div class="clickable-video-link" data-vid="'
                + vid
                + '"></div><iframe width="640" height="360" src="https://www.youtube.com/embed/'
                + vid
                + '" frameborder="0" allow="accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
            )
        else:
            if count == 2:
                videoEmbeds.append("<h2>Previous Videos:</h2>")

            videoEmbeds.append(
                '<div class="iframe-wrapper" style="display:inline-block"><div class="clickable-video-link" data-vid="'
                + vid
                + '"></div><iframe width="320" height="180" src="https://www.youtube.com/embed/'
                + vid
                + '" frameborder="0" allow="accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>'
            )

    return videoEmbeds


def _get_latest_video_ids() -> list[str]:
    # wanna-split: ignore[WS201]
    resp = req.get("https://www.youtube.com/channel/UCQFe3x4WAgm7joN5daMm5Ew/videos")
    pattern = r'\{"videoId"\:"(.*?)"'
    matches = re.findall(pattern, resp.text)
    videoIds = list(dict.fromkeys(matches))

    return videoIds


# TODO: @ColinKennedy remove try/except
def _getLatestVideos() -> tuple[typing.Optional[str], typing.Optional[str]]:
    try:
        videoIds = _get_latest_video_ids()

        videoEmbeds = _make_video_embeds(videoIds)

        return "".join(videoEmbeds), videoIds[0]
    except BaseException:
        return None, None


def _make_message_box(parent: typing.Optional[qt.QWidget]) -> qt.QMessageBox:
    title = "Migaku"

    # wanna-split: ignore[WS201]
    parent = (
        parent
        or miutils.get_main_window().app.activeWindow()
        or miutils.get_main_window()
    )

    icon = qt.QIcon(os.path.join(_addon_path, "icons", "migaku.png"))
    mb = qt.QMessageBox(parent)
    mb.setWindowIcon(icon)
    mb.setWindowTitle(title)

    return mb


def _miMessage(text: str, parent: typing.Optional[qt.QWidget] = None) -> bool:
    mb = _make_message_box(parent)
    cb = qt.QCheckBox("Don't show me the welcome screen again.")
    wv = webview.AnkiWebView()
    page = _verify(wv.page())
    page._bridge.onCmd = _attemptOpenLink  # type: ignore[attr-defined,unused-ignore]
    wv.setFixedSize(680, 450)
    page.setHtml(text)
    # NOTE: A layout container with nothing of its own to explain.
    wide = qt.QWidget()
    wide.setFixedSize(18, 18)
    layout = typing.cast(qt.QGridLayout, _verify(mb.layout()))
    layout.addWidget(wv, 0, 1)
    layout.addWidget(wide, 0, 2)
    layout.setColumnStretch(0, 3)
    layout.addWidget(cb, 1, 1)

    b = _verify(mb.addButton(qt.QMessageBox.StandardButton.Ok))
    b.setFixedSize(100, 30)
    b.setDefault(True)
    mb.exec()
    wv.deleteLater()

    if cb.isChecked():
        return True
    else:
        return False


def _disableMessage(config: _Config) -> None:
    config["displayAgain"] = False
    _saveConfiguration(typing.cast(dict[str, object], config))
    _MIGAKU_SHOULD_NOT_SHOW_MESSAGE = True


def _displayMessageMaybeDisableMessage(content: str, config: _Config) -> None:
    if _miMessage(_migakuMessage % content):
        _disableMessage(config)


def _attemptShowMigakuBrandUpdateMessage() -> None:
    global _MIGAKU_SHOULD_NOT_SHOW_MESSAGE

    config = _getConfig()
    shouldShow = config["displayAgain"]

    if shouldShow and not _MIGAKU_SHOULD_NOT_SHOW_MESSAGE:
        videoIds, _videoId = _getLatestVideos()

        if videoIds:
            _displayMessageMaybeDisableMessage(videoIds, config)
        else:
            _displayMessageMaybeDisableMessage("", config)
    elif shouldShow and _MIGAKU_SHOULD_NOT_SHOW_MESSAGE:
        _disableMessage(config)
    else:
        _MIGAKU_SHOULD_NOT_SHOW_MESSAGE = True


def initialize() -> None:
    """Register the announcement to run when a profile loads."""
    addHook("profileLoaded", _attemptShowMigakuBrandUpdateMessage)
