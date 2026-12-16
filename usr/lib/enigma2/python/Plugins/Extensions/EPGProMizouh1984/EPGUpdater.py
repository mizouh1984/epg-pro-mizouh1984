# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import json
import os
import subprocess
import threading

try:
    from urllib.request import urlopen, Request
    from urllib.error import HTTPError
except ImportError:
    from urllib2 import urlopen, Request, HTTPError

from . import _
from .EPGImport import setup_logger, _urlopen_compat

PLUGIN_DIR = "/usr/lib/enigma2/python/Plugins/Extensions/EPGProMizouh1984"
LEGACY_PLUGIN_DIR = "/usr/lib/enigma2/python/Plugins/Extensions/EPGProMizou1984"
PLUGIN_EPOCH = 1
OTA_PLUGIN_FILES = (
    "BouquetSelector.py",
    "plugin.py",
    "ChannelSelector.py",
    "EPGImport.py",
    "EPGScheduler.py",
    "EPGUpdater.py",
    "PosterFetcher.py",
    "SharedCache.py",
    "SmartMapper.py",
    "SatelliteScanner.py",
    "__init__.py",
    "skin.xml",
)


def _parse_ver(v, default_epoch=None):
    try:
        raw = str(v or "0").strip().lstrip("vV")
        epoch = default_epoch
        if ":" in raw:
            ep_str, raw = raw.split(":", 1)
            if ep_str.isdigit():
                epoch = int(ep_str)
        parts = tuple(int(x) for x in raw.split(".") if x.isdigit()) or (0,)
        if epoch is None:
            # Legacy 12.x releases had implicit epoch 0; 3.x+ uses PLUGIN_EPOCH
            epoch = 0 if parts[0] >= 10 or parts[0] < 3 else PLUGIN_EPOCH
        return (int(epoch), parts)
    except Exception:
        return (0, (0,))


def is_newer_version(latest, current, latest_epoch=None, current_epoch=PLUGIN_EPOCH):
    lt = _parse_ver(latest, default_epoch=latest_epoch)
    ct = _parse_ver(current, default_epoch=current_epoch)
    if lt != ct:
        return lt > ct
    return bool(latest and str(latest).strip() != str(current).strip())


class EPGUpdaterManager(object):
    """Downloads latest .ipk or raw GitHub OTA updates & bouquets cleanly with 404 resilience."""

    def __init__(self, repo="mizouh1984/epg-pro-mizouh1984", branch="main", current_version="3.0.0"):
        raw_repo = (repo or "mizouh1984/epg-pro-mizouh1984").strip("/")
        if not raw_repo or raw_repo.startswith("hamouzmizou/"):
            raw_repo = "mizouh1984/epg-pro-mizouh1984"
        self.repo = raw_repo
        self.branch = (branch or "main").strip()
        self.current_version = current_version
        self.logger = setup_logger()
        self._headers = {"User-Agent": "Mozilla/5.0 (compatible; EPGProMizouh1984/%s)" % self.current_version}

    def get_version_url(self, branch=None):
        br = (branch or self.branch or "main").strip()
        return "https://raw.githubusercontent.com/%s/%s/version.json" % (self.repo, br)

    def _fetch_remote_manifest(self):
        """Try version.json on configured branch, then master fallback, then GitHub Releases API."""
        branches = []
        for b in (self.branch, "main", "master"):
            if b and b not in branches:
                branches.append(b)

        last_exc = None
        all_404 = True

        for br in branches:
            url = self.get_version_url(br)
            try:
                resp = _urlopen_compat(Request(url, headers=self._headers), timeout=10)
                meta = json.loads(resp.read().decode("utf-8"))
                if isinstance(meta, dict) and meta.get("version"):
                    meta["_branch"] = br
                    return meta, False, None
            except HTTPError as herr:
                last_exc = herr
                if getattr(herr, "code", 0) != 404:
                    all_404 = False
            except Exception as exc:
                last_exc = exc
                all_404 = False

        # Fallback to GitHub Releases API
        try:
            api_url = "https://api.github.com/repos/%s/releases/latest" % self.repo
            resp = _urlopen_compat(Request(api_url, headers=self._headers), timeout=10)
            rel = json.loads(resp.read().decode("utf-8"))
            if isinstance(rel, dict) and rel.get("tag_name"):
                ipk_url = ""
                for asset in (rel.get("assets") or []):
                    if isinstance(asset, dict) and str(asset.get("name", "")).lower().endswith(".ipk"):
                        ipk_url = asset.get("browser_download_url", "")
                        break
                br = branches[0] if branches else "main"
                return {
                    "version": str(rel.get("tag_name", self.current_version)).lstrip("vV"),
                    "changelog": str(rel.get("body") or ""),
                    "ipk_url": ipk_url,
                    "channels_url": "https://raw.githubusercontent.com/%s/%s/etc/epg-pro-mizouh1984/custom.channels.xml" % (self.repo, br),
                    "sources_url": "https://raw.githubusercontent.com/%s/%s/etc/epg-pro-mizouh1984/custom.sources.xml" % (self.repo, br),
                    "_branch": br,
                }, False, None
        except HTTPError as herr:
            last_exc = herr
            if getattr(herr, "code", 0) != 404:
                all_404 = False
        except Exception as exc:
            last_exc = exc
            all_404 = False

        return None, all_404, last_exc

    def _sync_raw_plugin_files(self, branch, on_status=None):
        """Fallback OTA sync when GitHub repo has raw source files without a built Release .ipk."""
        if os.path.exists(LEGACY_PLUGIN_DIR):
            try:
                import shutil
                shutil.rmtree(LEGACY_PLUGIN_DIR, ignore_errors=True)
            except Exception:
                pass
        if not os.path.exists(PLUGIN_DIR):
            return 0
        updated_files = 0
        for fname in OTA_PLUGIN_FILES:
            raw_url = "https://raw.githubusercontent.com/%s/%s/usr/lib/enigma2/python/Plugins/Extensions/EPGProMizouh1984/%s" % (
                self.repo, branch, fname
            )
            try:
                if on_status:
                    on_status("Syncing %s..." % fname)
                data = _urlopen_compat(Request(raw_url, headers=self._headers), timeout=12).read()
                if data and (fname.endswith(".py") or fname.endswith(".xml")):
                    target = os.path.join(PLUGIN_DIR, fname)
                    tmp_path = target + ".tmp"
                    with open(tmp_path, "wb") as fp:
                        fp.write(data)
                    os.replace(tmp_path, target) if hasattr(os, "replace") else os.rename(tmp_path, target)
                    for pyc in (target + "c", target + "o"):
                        if os.path.exists(pyc):
                            try:
                                os.remove(pyc)
                            except Exception:
                                pass
                    updated_files += 1
            except Exception:
                pass
        for lc in ("ar", "en", "fr", "de", "es", "tr"):
            rel_po = "locale/%s/LC_MESSAGES/EPGProMizouh1984.po" % lc
            po_url = "https://raw.githubusercontent.com/%s/%s/usr/lib/enigma2/python/Plugins/Extensions/EPGProMizouh1984/%s" % (
                self.repo, branch, rel_po
            )
            try:
                data = _urlopen_compat(Request(po_url, headers=self._headers), timeout=10).read()
                if data and b"msgstr" in data:
                    target = os.path.join(PLUGIN_DIR, rel_po)
                    tdir = os.path.dirname(target)
                    if not os.path.exists(tdir):
                        os.makedirs(tdir)
                    with open(target, "wb") as fp:
                        fp.write(data)
            except Exception:
                pass
        return updated_files

    def check_version_async(self, on_result=None):
        def worker():
            try:
                meta, _all_404, exc = self._fetch_remote_manifest()
                if not meta:
                    if on_result:
                        on_result(False, self.current_version, "", str(exc or "Not found"))
                    return
                latest = meta.get("version", self.current_version)
                latest_epoch = meta.get("epoch", None)
                changelog = meta.get("changelog", "")
                has_upd = is_newer_version(latest, self.current_version, latest_epoch=latest_epoch)
                if on_result:
                    on_result(has_upd, latest, changelog, "")
            except Exception as exc:
                self.logger.info("Startup OTA version check skipped: %s", exc)
                if on_result:
                    on_result(False, self.current_version, "", str(exc))

        t = threading.Thread(target=worker)
        t.daemon = True
        t.start()

    def _resolve_release_ipk_url(self):
        try:
            api_url = "https://api.github.com/repos/%s/releases/latest" % self.repo
            resp = _urlopen_compat(Request(api_url, headers=self._headers), timeout=10)
            rel = json.loads(resp.read().decode("utf-8"))
            if isinstance(rel, dict):
                for asset in (rel.get("assets") or []):
                    if isinstance(asset, dict) and str(asset.get("name", "")).lower().endswith(".ipk"):
                        return str(asset.get("browser_download_url") or "").strip()
        except Exception:
            pass
        return ""

    def check_and_install_async(self, on_status=None, on_done=None):
        def worker():
            try:
                meta, all_404, exc = self._fetch_remote_manifest()
                if not meta:
                    if all_404 or "404" in str(exc or ""):
                        info_msg = _(
                            "No online update available yet.\nLocal EPG bouquets & feeds work normally."
                        )
                        self.logger.info("OTA check: remote manifest returned 404 (not published yet).")
                        if on_done:
                            on_done(False, info_msg, "info")
                        return
                    raise exc if exc else RuntimeError("Unable to reach update server")

                branch = meta.get("_branch") or self.branch or "main"
                latest = str(meta.get("version") or self.current_version)
                ipk_url = str(meta.get("ipk_url") or "").strip().replace("hamouzmizou/epg-pro-mizouh1984", self.repo)
                channels_url = str(meta.get("channels_url") or "").strip().replace("hamouzmizou/epg-pro-mizouh1984", self.repo)
                sources_url = str(meta.get("sources_url") or "").strip().replace("hamouzmizou/epg-pro-mizouh1984", self.repo)

                if not os.path.exists("/etc/epg-pro-mizouh1984"):
                    os.makedirs("/etc/epg-pro-mizouh1984")

                if channels_url:
                    try:
                        if on_status:
                            on_status("Updating famous EPG bouquets list...")
                        ch_data = _urlopen_compat(Request(channels_url, headers=self._headers), timeout=15).read()
                        if ch_data and b"<channel" in ch_data:
                            with open("/etc/epg-pro-mizouh1984/custom.channels.xml", "wb") as fp:
                                fp.write(ch_data)
                    except Exception as c_exc:
                        self.logger.warning("channels_url skipped (%s): %s", channels_url, c_exc)

                if sources_url:
                    try:
                        src_data = _urlopen_compat(Request(sources_url, headers=self._headers), timeout=15).read()
                        if src_data and b"<source" in src_data:
                            with open("/etc/epg-pro-mizouh1984/custom.sources.xml", "wb") as fp:
                                fp.write(src_data)
                    except Exception as s_exc:
                        self.logger.warning("sources_url skipped (%s): %s", sources_url, s_exc)

                latest_epoch = meta.get("epoch", None)
                if is_newer_version(latest, self.current_version, latest_epoch=latest_epoch):
                    installed = False
                    candidate_urls = []
                    if ipk_url:
                        candidate_urls.append(ipk_url)
                    rel_ipk = self._resolve_release_ipk_url()
                    if rel_ipk and rel_ipk not in candidate_urls:
                        candidate_urls.append(rel_ipk)

                    for cand_url in candidate_urls:
                        try:
                            if on_status:
                                on_status("Downloading v%s .ipk package..." % latest)
                            ipk_path = "/tmp/epg_pro_mizouh1984_update.ipk"
                            ipk_data = _urlopen_compat(Request(cand_url, headers=self._headers), timeout=30).read()
                            if ipk_data:
                                with open(ipk_path, "wb") as fp:
                                    fp.write(ipk_data)
                                if on_status:
                                    on_status("Installing v%s via opkg..." % latest)
                                rc = subprocess.call(["opkg", "install", "--force-overwrite", "--force-reinstall", "--force-downgrade", ipk_path])
                                if rc != 0:
                                    rc = subprocess.call(["opkg", "install", "--force-overwrite", "--force-reinstall", ipk_path])
                                if rc == 0:
                                    if os.path.exists(LEGACY_PLUGIN_DIR):
                                        try:
                                            import shutil
                                            shutil.rmtree(LEGACY_PLUGIN_DIR, ignore_errors=True)
                                        except Exception:
                                            pass
                                    installed = True
                                    break
                        except Exception as ipk_exc:
                            self.logger.warning("IPK download failed (%s): %s", cand_url, ipk_exc)

                    if not installed:
                        synced = self._sync_raw_plugin_files(branch, on_status=on_status)
                        if synced == 0:
                            info_msg = _(
                                "No online update available yet.\nLocal EPG bouquets & feeds work normally."
                            )
                            if on_done:
                                on_done(False, info_msg, "info")
                            return

                    msg = _("Updated to v%s. Restart Enigma2 GUI.") % latest
                else:
                    msg = _("Bouquets synced! Plugin v%s is up to date.") % self.current_version

                self.logger.info("OTA Updater: %s", msg)
                if on_done:
                    on_done(True, msg, "info")
            except Exception as exc:
                err_str = str(exc)
                if "404" in err_str:
                    info_msg = _(
                        "No online update available yet.\nLocal EPG bouquets & feeds work normally."
                    )
                    if on_done:
                        on_done(False, info_msg, "info")
                    return
                err_msg = "Update failed: %s" % err_str
                self.logger.error(err_msg)
                if on_done:
                    on_done(False, err_msg, "error")

        t = threading.Thread(target=worker)
        t.daemon = True
        t.start()
