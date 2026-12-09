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


def _parse_ver(v):
    try:
        return tuple(int(x) for x in str(v or "0").strip().lstrip("vV").split(".") if x.isdigit())
    except Exception:
        return (0,)


def is_newer_version(latest, current):
    lt = _parse_ver(latest)
    ct = _parse_ver(current)
    if lt and ct:
        return lt > ct
    return bool(latest and str(latest).strip() != str(current).strip())


def _is_deb_system():
    return os.path.exists("/usr/bin/dpkg") and not os.path.exists("/usr/bin/opkg")


class EPGUpdaterManager(object):
    """Downloads latest .ipk/.deb and famous EPG channel updates directly from GitHub."""

    def __init__(self, repo="mizouh1984/epg-pro-mizouh1984", branch="main", current_version="2.10.1"):
        self.repo = (repo or "mizouh1984/epg-pro-mizouh1984").strip("/")
        self.branch = branch
        self.current_version = current_version
        self.logger = setup_logger()
        self._headers = {
            "User-Agent": "Mozilla/5.0 (compatible; EPGProMizouh1984/%s)" % self.current_version,
            "Accept": "application/vnd.github+json",
        }

    def get_version_url(self):
        return "https://raw.githubusercontent.com/%s/%s/version.json" % (self.repo, self.branch)

    def get_release_api_url(self):
        return "https://api.github.com/repos/%s/releases/latest" % self.repo

    def _fetch_latest_metadata(self, timeout=12):
        """Fetch latest release directly from GitHub Releases API, falling back to version.json."""
        latest = self.current_version
        pkg_url = ""
        changelog = ""
        channels_url = ""
        sources_url = ""

        # 1. الجلب المباشر من GitHub Releases API (لا يقع في 404 بسبب أسماء الملفات)
        try:
            req = Request(self.get_release_api_url(), headers=self._headers)
            resp = _urlopen_compat(req, timeout=timeout)
            rel = json.loads(resp.read().decode("utf-8"))
            tag = str(rel.get("tag_name", "")).strip().lstrip("vV")
            if tag:
                latest = tag
            changelog = rel.get("body", "") or ""
            want_ext = ".deb" if _is_deb_system() else ".ipk"
            fallback_ipk = ""
            for asset in rel.get("assets", []):
                dl = asset.get("browser_download_url", "")
                if dl.endswith(want_ext):
                    pkg_url = dl
                    break
                if dl.endswith(".ipk"):
                    fallback_ipk = dl
            if not pkg_url:
                pkg_url = fallback_ipk
        except Exception as exc:
            self.logger.info("GitHub Releases API check fallback to version.json: %s", exc)

        # 2. قراءة version.json للروابط الإضافية (channels/sources) أو كبديل احتياطي
        try:
            req_v = Request(self.get_version_url(), headers=self._headers)
            resp_v = _urlopen_compat(req_v, timeout=timeout)
            meta = json.loads(resp_v.read().decode("utf-8"))
            if not pkg_url:
                latest = str(meta.get("version", latest)).lstrip("vV")
                pkg_url = meta.get("ipk_url", "")
                if not changelog:
                    changelog = meta.get("changelog", "")
            channels_url = meta.get("channels_url", "")
            sources_url = meta.get("sources_url", "")
        except Exception as exc:
            if not pkg_url:
                raise exc

        return {
            "version": latest,
            "pkg_url": pkg_url,
            "changelog": changelog,
            "channels_url": channels_url,
            "sources_url": sources_url,
        }

    def check_version_async(self, on_result=None):
        def worker():
            try:
                meta = self._fetch_latest_metadata(timeout=8)
                latest = meta["version"]
                changelog = meta["changelog"]
                has_upd = is_newer_version(latest, self.current_version)
                if on_result:
                    on_result(has_upd, latest, changelog, "")
            except Exception as exc:
                self.logger.info("Startup OTA version check skipped: %s", exc)
                if on_result:
                    on_result(False, self.current_version, "", str(exc))

        t = threading.Thread(target=worker)
        t.daemon = True
        t.start()

    def check_and_install_async(self, on_status=None, on_done=None):
        def worker():
            try:
                meta = self._fetch_latest_metadata(timeout=15)
                latest = meta["version"]
                pkg_url = meta["pkg_url"]
                channels_url = meta["channels_url"]
                sources_url = meta["sources_url"]

                if not os.path.exists("/etc/epg-pro-mizouh1984"):
                    os.makedirs("/etc/epg-pro-mizouh1984")

                # تحديث قائمة القنوات والمصادر بأمان (تجاوز 404 في الملفات الثانوية حتى لا يوقف تحديث البلوغين)
                if channels_url:
                    try:
                        if on_status:
                            on_status("Updating famous EPG bouquets list...")
                        ch_data = _urlopen_compat(Request(channels_url, headers=self._headers), timeout=15).read()
                        if ch_data:
                            with open("/etc/epg-pro-mizouh1984/custom.channels.xml", "wb") as fp:
                                fp.write(ch_data)
                    except Exception as ch_exc:
                        self.logger.warning("Optional channels_url skipped: %s", ch_exc)

                if sources_url:
                    try:
                        src_data = _urlopen_compat(Request(sources_url, headers=self._headers), timeout=15).read()
                        if src_data:
                            with open("/etc/epg-pro-mizouh1984/custom.sources.xml", "wb") as fp:
                                fp.write(src_data)
                    except Exception as src_exc:
                        self.logger.warning("Optional sources_url skipped: %s", src_exc)

                if is_newer_version(latest, self.current_version) and pkg_url:
                    is_deb = pkg_url.endswith(".deb") or _is_deb_system()
                    ext_label = ".deb" if is_deb else ".ipk"
                    if on_status:
                        on_status("Downloading v%s %s package..." % (latest, ext_label))

                    pkg_path = "/tmp/epg_pro_mizouh1984_update" + ext_label
                    pkg_data = _urlopen_compat(Request(pkg_url, headers=self._headers), timeout=30).read()
                    if not pkg_data or len(pkg_data) < 512:
                        raise RuntimeError("Downloaded package is empty or invalid")

                    with open(pkg_path, "wb") as fp:
                        fp.write(pkg_data)

                    if on_status:
                        on_status("Installing v%s..." % latest)

                    if is_deb:
                        rc = subprocess.call(["dpkg", "-i", "--force-overwrite", pkg_path])
                    else:
                        rc = subprocess.call(["opkg", "install", "--force-overwrite", "--force-reinstall", pkg_path])

                    try:
                        os.remove(pkg_path)
                    except Exception:
                        pass

                    if rc != 0:
                        raise RuntimeError("Package installer exited with code %d" % rc)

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
