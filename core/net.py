"""Downloads through QGIS (its proxy and certificates), with a cache."""

import hashlib
import json
import os
import time

from qgis.core import QgsApplication, QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QByteArray, QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

# QGIS puts its own User-Agent: the Referer tells the servers who asks
REFERER = b"https://github.com/adanielibarra/figureone"


class NetError(Exception):
    pass


def cache_dir():
    path = os.path.join(QgsApplication.qgisSettingsDirPath(), "figureone",
                        "cache")
    os.makedirs(path, exist_ok=True)
    return path


def fetch(url, post=None, feedback=None):
    req = QNetworkRequest(QUrl(url))
    req.setRawHeader(b"Referer", REFERER)
    attr = getattr(QNetworkRequest, "Attribute", QNetworkRequest)
    policy = getattr(QNetworkRequest, "RedirectPolicy", QNetworkRequest)
    req.setAttribute(attr.RedirectPolicyAttribute,
                     policy.NoLessSafeRedirectPolicy)
    net = QgsBlockingNetworkRequest()
    if post is None:
        code = net.get(req, False, feedback)
    else:
        req.setRawHeader(b"Content-Type",
                         b"application/x-www-form-urlencoded")
        code = net.post(req, QByteArray(post), False, feedback)
    codes = getattr(QgsBlockingNetworkRequest, "ErrorCode",
                    QgsBlockingNetworkRequest)
    if code != codes.NoError:
        raise NetError(net.errorMessage() or "network error")
    return bytes(net.reply().content())


def cached(key, days, produce):
    """JSON kept on disk. produce() is called when it is missing or old."""
    path = os.path.join(cache_dir(),
                        hashlib.sha1(key.encode("utf8")).hexdigest()
                        + ".json")
    if os.path.exists(path) and (time.time() - os.path.getmtime(path)
                                 < days * 86400):
        try:
            with open(path, encoding="utf8") as f:
                return json.load(f)
        except ValueError:
            pass
    data = produce()
    with open(path + ".tmp", "w", encoding="utf8") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)
    return data
