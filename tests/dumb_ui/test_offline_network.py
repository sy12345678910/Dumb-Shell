"""QML must not reach the network: model-written Markdown can reference remote images."""

import socket

import pytest
from PySide6.QtCore import QUrl
from PySide6.QtNetwork import QNetworkReply, QNetworkRequest

from dumb_ui.offline_network import OfflineNetworkFactory


@pytest.mark.parametrize("scheme", ["http", "https"])
def test_remote_requests_never_connect(qtbot, scheme: str) -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:
        server.setblocking(False)
        manager = OfflineNetworkFactory().create(None)
        url = f"{scheme}://127.0.0.1:{server.getsockname()[1]}/leak?data=secret"

        reply = manager.get(QNetworkRequest(QUrl(url)))
        qtbot.waitUntil(reply.isFinished)

        assert reply.error() != QNetworkReply.NetworkError.NoError
        with pytest.raises(BlockingIOError):
            server.accept()


def test_local_files_still_load(qtbot, tmp_path) -> None:
    path = tmp_path / "icon.svg"
    path.write_text("<svg/>", encoding="utf-8")
    manager = OfflineNetworkFactory().create(None)

    reply = manager.get(QNetworkRequest(QUrl.fromLocalFile(str(path))))
    qtbot.waitUntil(reply.isFinished)

    assert bytes(reply.readAll().data()) == b"<svg/>"
