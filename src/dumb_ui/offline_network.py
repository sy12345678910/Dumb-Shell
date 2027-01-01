"""Keeps QML off the network.

Chat text is Markdown written by a model, and Qt fetches the images it references on
its own, so a prompt injection could send data out through an image URL.
"""

from PySide6.QtCore import QIODevice, QObject
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtQml import QQmlNetworkAccessManagerFactory

_LOCAL_SCHEMES = frozenset({"file", "qrc", "data"})


class _LocalOnlyManager(QNetworkAccessManager):
    def createRequest(
        self,
        op: QNetworkAccessManager.Operation,
        request: QNetworkRequest,
        outgoingData: QIODevice | None = None,
    ) -> QNetworkReply:
        if request.url().scheme() not in _LOCAL_SCHEMES:
            # A request without a URL fails without opening a connection.
            request = QNetworkRequest()
        return super().createRequest(op, request, outgoingData)


class OfflineNetworkFactory(QQmlNetworkAccessManagerFactory):
    def create(self, parent: QObject) -> QNetworkAccessManager:
        return _LocalOnlyManager(parent)
