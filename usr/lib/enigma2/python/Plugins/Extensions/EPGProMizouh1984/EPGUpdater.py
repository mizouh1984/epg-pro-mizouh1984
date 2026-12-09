# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import json
import os
import subprocess
import threading

try:
    from urllib.request import urlopen, Request
except ImportError:
    from urllib2 import urlopen, Request

from .EPGImport import setup_logger, _urlopen_compat


class EPGUpdaterManager(object):
    """Downloads latest .ipk and famous EPG channel updates directly from GitHub."""

    def __init__(self, repo="mizouh1984/epg-pro-mizouh1984", branch="main", current_version="2.9.0"):
        self.repo = (repo or "mizouh1984/epg-pro-mizouh1984").strip("/")
        self.branch = branch
        self.current_version = current_version
        self.logger = setup_logger()
        self._headers = {"User-Agent": "Mozilla/5.0 (compatible; EPGProMizouh1984/%s)" % self.current_version}

    def get_version_url(self):
        return "https://raw.githubusercontent.com/%s/%s/version.json" % (self.repo, self.branch)

    def check_and_install_async(self, on_status=None, on_done=None):
        def worker():
            try:
                req = Request(self.get_version_url(), headers=self._headers)
                resp = _urlopen_compat(req, timeout=15)
                meta = json.loads(resp.read().decode("utf-8"))
                latest = meta.get("version", self.current_version)
                ipk_url = meta.get("ipk_url", "")
                channels_url = meta.get("channels_url", "")
                sources_url = meta.get("sources_url", "")

                if not os.path.exists("/etc/epg-pro-mizouh1984"):
                    os.makedirs("/etc/epg-pro-mizouh1984")

                if channels_url:
                    if on_status:
                        on_status("Updating famous EPG bouquets list...")
                    ch_data = _urlopen_compat(Request(channels_url, headers=self._headers), timeout=15).read()
                    with open("/etc/epg-pro-mizouh1984/custom.channels.xml", "wb") as fp:
                        fp.write(ch_data)

                if sources_url:
                    src_data = _urlopen_compat(Request(sources_url, headers=self._headers), timeout=15).read()
                    with open("/etc/epg-pro-mizouh1984/custom.sources.xml", "wb") as fp:
                        fp.write(src_data)

                if latest != self.current_version and ipk_url:
                    if on_status:
                        on_status("Downloading v%s .ipk package..." % latest)
                    ipk_path = "/tmp/epg_pro_mizouh1984_update.ipk"
                    ipk_data = _urlopen_compat(Request(ipk_url, headers=self._headers), timeout=30).read()
                    with open(ipk_path, "wb") as fp:
                        fp.write(ipk_data)
                    if on_status:
                        on_status("Installing v%s via opkg..." % latest)
                    subprocess.call(["opkg", "install", "--force-overwrite", ipk_path])
                    msg = "Updated to v%s. Restart Enigma2 GUI." % latest
                else:
                    msg = "Bouquets synced! Plugin v%s is up to date." % self.current_version

                self.logger.info("OTA Updater: %s", msg)
                if on_done:
                    on_done(True, msg)
            except Exception as exc:
                err_msg = "Update failed: %s" % exc
                self.logger.error(err_msg)
                if on_done:
                    on_done(False, err_msg)

        t = threading.Thread(target=worker)
        t.daemon = True
        t.start()
