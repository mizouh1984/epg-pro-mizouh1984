# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
import time
import traceback
from enigma import getDesktop, eTimer, gFont
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.ActionMap import ActionMap
from Components.ConfigList import ConfigListScreen
from Components.Sources.StaticText import StaticText
from Components.Label import Label
from Components.ProgressBar import ProgressBar
from Components.config import (
    config,
    configfile,
    ConfigSubsection,
    ConfigYesNo,
    ConfigClock,
    ConfigInteger,
    ConfigSelection,
    ConfigText,
    getConfigListEntry,
)
from Tools.Directories import fileExists
from . import _, read_saved_language, set_plugin_language
from .EPGImport import get_bg_import_manager, setup_logger
from .EPGScheduler import EPGSchedulerManager
from .BouquetSelector import BouquetSelectorScreen
from .ChannelSelector import ChannelSelectorScreen
from .EPGUpdater import EPGUpdaterManager
from .SatelliteScanner import detect_installed_satellites

PLUGIN_VERSION = "3.0.1"

# Proper Enigma2 ConfigClock default as epoch timestamp (list [H, M] internally)
_DEFAULT_CLOCK_TS = int(time.mktime((2020, 1, 1, 4, 0, 0, 0, 0, -1)))
_SAVED_LANG = read_saved_language("ar")

config.plugins.epg_pro_mizouh1984 = ConfigSubsection()
config.plugins.epg_pro_mizouh1984.enabled = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.daily_time = ConfigClock(default=_DEFAULT_CLOCK_TS)
config.plugins.epg_pro_mizouh1984.repeat_hours = ConfigInteger(default=0, limits=(0, 24))
config.plugins.epg_pro_mizouh1984.wake_standby = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.return_standby = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.skip_recording = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.boot_delay = ConfigInteger(default=5, limits=(0, 30))
config.plugins.epg_pro_mizouh1984.auto_detect_satellites = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.fetch_on_zap = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.auto_self_update = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.check_update_on_start = ConfigYesNo(default=True)

config.plugins.epg_pro_mizouh1984.osd_notify = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.osd_duration = ConfigInteger(default=10, limits=(3, 60))
config.plugins.epg_pro_mizouh1984.notify_error_only = ConfigYesNo(default=False)
config.plugins.epg_pro_mizouh1984.webhook_enabled = ConfigYesNo(default=False)
config.plugins.epg_pro_mizouh1984.webhook_url = ConfigText(default="", fixed_size=False)

config.plugins.epg_pro_mizouh1984.streaming_parser = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.incremental_updates = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.auto_purge_24h = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.worker_threads = ConfigInteger(default=3, limits=(1, 4))
config.plugins.epg_pro_mizouh1984.fuzzy_matching = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.batch_size = ConfigInteger(default=5000, limits=(500, 20000))
config.plugins.epg_pro_mizouh1984.max_days = ConfigInteger(default=7, limits=(1, 14))
config.plugins.epg_pro_mizouh1984.clear_old = ConfigYesNo(default=False)
config.plugins.epg_pro_mizouh1984.strip_desc = ConfigYesNo(default=True)
config.plugins.epg_pro_mizouh1984.max_desc_len = ConfigInteger(default=420, limits=(120, 2000))
config.plugins.epg_pro_mizouh1984.poster_enabled = ConfigYesNo(default=False)
config.plugins.epg_pro_mizouh1984.poster_dir = ConfigSelection(
    default="/usr/share/enigma2/poster",
    choices=[
        ("/usr/share/enigma2/poster", "/usr/share/enigma2/poster (Standard Skin)"),
        ("/media/hdd/poster", "/media/hdd/poster (HDD)"),
        ("/media/usb/poster", "/media/usb/poster (USB)"),
        ("/tmp/poster", "/tmp/poster (RAM /tmp)"),
    ],
)
config.plugins.epg_pro_mizouh1984.poster_max_mb = ConfigInteger(default=40, limits=(5, 250))
config.plugins.epg_pro_mizouh1984.tmdb_api_key = ConfigText(default="", fixed_size=False)
config.plugins.epg_pro_mizouh1984.github_repo = ConfigText(default="mizouh1984/epg-pro-mizouh1984", fixed_size=False)
config.plugins.epg_pro_mizouh1984.language = ConfigSelection(
    default=_SAVED_LANG,
    choices=[
        ("ar", "العربية (Arabic)"),
        ("en", "English"),
        ("fr", "Français"),
        ("de", "Deutsch"),
        ("es", "Español"),
        ("tr", "Türkçe"),
    ],
)

set_plugin_language(config.plugins.epg_pro_mizouh1984.language.value, persist=False)

SKIN_FHD = """
<screen name="EPGProMizouh1984Settings" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#090d16" title="EPG PRO mizouh1984 — Settings">
    <eLabel position="0,0" size="1920,104" backgroundColor="#0f172a" zPosition="-1" />
    <eLabel position="0,104" size="1920,2" backgroundColor="#1e293b" />
    <widget name="version_label" position="60,24" size="760,56" font="Regular;34" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="satellites_label" position="820,24" size="720,56" font="Regular;23" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />
    <widget source="key_info" render="Label" position="1560,24" size="300,54" font="Regular;22" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0f766e" />

    <eLabel position="60,136" size="1180,720" backgroundColor="#111827" zPosition="-1" />
    <widget name="config" position="84,156" size="1132,680" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />

    <eLabel position="1270,136" size="590,720" backgroundColor="#111827" zPosition="-1" />
    <widget name="channels_count_label" position="1300,164" size="530,44" font="Regular;28" foregroundColor="#34d399" backgroundColor="#111827" transparent="1" />
    <widget name="schedule_info_label" position="1300,224" size="530,40" font="Regular;25" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" />
    <widget name="engine_mode_label" position="1300,278" size="530,40" font="Regular;24" foregroundColor="#94a3b8" backgroundColor="#111827" transparent="1" />
    <eLabel position="1300,340" size="530,2" backgroundColor="#1e293b" />
    <widget name="stats_label" position="1300,368" size="530,110" font="Regular;24" foregroundColor="#cbd5e1" backgroundColor="#111827" transparent="1" />
    <eLabel position="1300,496" size="530,2" backgroundColor="#1e293b" />
    <widget name="update_status" position="1300,524" size="530,180" font="Regular;23" foregroundColor="#2dd4bf" backgroundColor="#111827" transparent="1" />

    <widget name="status_label" position="60,876" size="1800,42" font="Regular;26" foregroundColor="#38bdf8" backgroundColor="#090d16" transparent="1" />
    <widget name="progress" position="60,928" size="1800,18" foregroundColor="#0ea5e9" backgroundColor="#1e293b" />

    <eLabel position="0,972" size="1920,108" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="key_red" render="Label" position="60,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#991b1b" />
    <widget source="key_green" render="Label" position="510,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#166534" />
    <widget source="key_yellow" render="Label" position="960,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#a16207" />
    <widget source="key_blue" render="Label" position="1410,994" size="450,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#1d4ed8" />
</screen>
"""

SKIN_HD = """
<screen name="EPGProMizouh1984Settings" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#090d16" title="EPG PRO mizouh1984 — Settings">
    <eLabel position="0,0" size="1280,70" backgroundColor="#0f172a" zPosition="-1" />
    <widget name="version_label" position="40,14" size="480,42" font="Regular;23" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="satellites_label" position="520,14" size="500,42" font="Regular;17" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />
    <widget source="key_info" render="Label" position="1040,16" size="200,38" font="Regular;16" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0f766e" />

    <eLabel position="40,90" size="780,480" backgroundColor="#111827" zPosition="-1" />
    <widget name="config" position="56,104" size="748,452" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />

    <eLabel position="840,90" size="400,480" backgroundColor="#111827" zPosition="-1" />
    <widget name="channels_count_label" position="860,110" size="360,30" font="Regular;20" foregroundColor="#34d399" backgroundColor="#111827" transparent="1" />
    <widget name="schedule_info_label" position="860,150" size="360,28" font="Regular;18" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" />
    <widget name="engine_mode_label" position="860,186" size="360,28" font="Regular;17" foregroundColor="#94a3b8" backgroundColor="#111827" transparent="1" />
    <widget name="stats_label" position="860,236" size="360,72" font="Regular;17" foregroundColor="#cbd5e1" backgroundColor="#111827" transparent="1" />
    <widget name="update_status" position="860,330" size="360,130" font="Regular;17" foregroundColor="#2dd4bf" backgroundColor="#111827" transparent="1" />

    <widget name="status_label" position="40,584" size="1200,30" font="Regular;18" foregroundColor="#38bdf8" backgroundColor="#090d16" transparent="1" />
    <widget name="progress" position="40,620" size="1200,12" foregroundColor="#0ea5e9" backgroundColor="#1e293b" />

    <eLabel position="0,648" size="1280,72" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="key_red" render="Label" position="40,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#991b1b" />
    <widget source="key_green" render="Label" position="340,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#166534" />
    <widget source="key_yellow" render="Label" position="640,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#a16207" />
    <widget source="key_blue" render="Label" position="940,662" size="300,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#1d4ed8" />
</screen>
"""

_scheduler_instance = None


class EPGProMizouh1984SettingsScreen(ConfigListScreen, Screen):
    def __init__(self, session):
        try:
            cfg = getattr(getattr(config, "plugins", None), "epg_pro_mizouh1984", None)
            if cfg and hasattr(cfg, "language") and cfg.language is not None:
                set_plugin_language(cfg.language.value, persist=False)
        except Exception:
            pass

        try:
            desk = getDesktop(0)
            sz = desk.size() if desk is not None else None
            self.desktop_w = int(sz.width()) if sz is not None else 1920
        except Exception:
            self.desktop_w = 1920
        self.skin = SKIN_FHD if self.desktop_w >= 1900 else SKIN_HD

        Screen.__init__(self, session)
        # Unique skinName prevents OpenPLi/OpenATV/EGAMI global "Setup" skin from hiding widgets
        self.skinName = ["EPGProMizouh1984Settings"]

        try:
            detected_sats = sorted(list(detect_installed_satellites() or []))
        except Exception:
            detected_sats = []
        self.sats_text = ", ".join(detected_sats) if detected_sats else "0.8W, 7.0W, 25.5E, 26.0E, 13.0E, 16.0E, 19.2E, 23.5E, 28.2E, 30.0W, 39.0E, 42.0E, IPTV"

        self["key_red"] = StaticText("")
        self["key_green"] = StaticText("")
        self["key_yellow"] = StaticText("")
        self["key_blue"] = StaticText("")
        self["key_info"] = StaticText("")

        self["version_label"] = Label("")
        self["satellites_label"] = Label("")
        self["channels_count_label"] = Label("")
        self["schedule_info_label"] = Label("")
        self["engine_mode_label"] = Label("")
        self["status_label"] = Label("")
        self["stats_label"] = Label("")
        self["update_status"] = Label(_("OTA Updates: Ready"))
        self["progress"] = ProgressBar()

        self.list = []
        self._watching_import = False
        self._update_state = None
        self._ui_timer = eTimer()
        self._ui_timer.callback.append(self._poll_async_tasks)

        ConfigListScreen.__init__(self, self.list, session=session)
        self.refresh_ui_texts()
        self.buildMenu()

        # Use distinct ActionMap key "epg_actions" at highest priority -3 so ConfigListScreen does not intercept Yellow/Blue
        self["epg_actions"] = ActionMap(
            ["SetupActions", "ColorActions", "EPGSelectActions"],
            {
                "cancel": self.keyCancel,
                "red": self.keyCancel,
                "save": self.keySave,
                "green": self.keySave,
                "yellow": self.runManualImport,
                "blue": self.openChannelSelector,
                "info": self.downloadUpdate,
                "epg": self.downloadUpdate,
            },
            -3,
        )
        self.onLayoutFinish.append(self.onScreenReady)

    def refresh_ui_texts(self):
        self.setTitle(_("EPG PRO mizouh1984 — Settings"))
        self["key_red"].setText(_("Cancel"))
        self["key_green"].setText(_("Save"))
        self["key_yellow"].setText(_("Manual Import"))
        self["key_blue"].setText(_("Channels List"))
        self["key_info"].setText(_("INFO: Download Update"))
        self["version_label"].setText("EPG PRO mizouh1984 — %s" % _("Settings"))
        self["satellites_label"].setText(_("Satellites: %s") % self.sats_text)
        self["channels_count_label"].setText(_("Active EPG Channels: %d") % 746)
        self["schedule_info_label"].setText(_("Daily Auto-Sync: %02d:%02d") % (4, 0))
        self["engine_mode_label"].setText(_("Engine: Delta + RAM (.gz/.xz/.zip) + %d Workers") % 3)
        self["status_label"].setText(_("Ready — Press Yellow to Import or INFO to Download Update"))

    def onScreenReady(self):
        try:
            self["progress"].setValue(0)
            if self.desktop_w >= 1900 and hasattr(self["config"], "l") and self["config"].l:
                self["config"].l.setFont(0, gFont("Regular", 26))
                self["config"].l.setFont(1, gFont("Regular", 26))
                self["config"].l.setItemHeight(48)
        except Exception:
            pass
        self.refreshStats()
        mgr = get_bg_import_manager(self.session)
        if mgr.get_state().get("running"):
            self._watching_import = True
            self._ui_timer.start(350, False)

    def buildMenu(self):
        cfg = config.plugins.epg_pro_mizouh1984
        self.list = [
            getConfigListEntry(_("Enable Daily Auto Update"), cfg.enabled),
            getConfigListEntry(_("Daily Import Time"), cfg.daily_time),
            getConfigListEntry(_("Auto-Detect Receiver Satellites"), cfg.auto_detect_satellites),
            getConfigListEntry(_("Auto-Fetch EPG On Channel Zap"), cfg.fetch_on_zap),
            getConfigListEntry(_("Check Online Updates on Startup"), cfg.check_update_on_start),
            getConfigListEntry(_("Auto Self-Update Before Sync"), cfg.auto_self_update),
            getConfigListEntry(_("Repeat Interval (hours, 0=daily)"), cfg.repeat_hours),
            getConfigListEntry(_("Wake from Deep Standby"), cfg.wake_standby),
            getConfigListEntry(_("Return to Standby After Import"), cfg.return_standby),
            getConfigListEntry(_("Skip During Active Recording"), cfg.skip_recording),
            getConfigListEntry(_("Show OSD Popup on Completion"), cfg.osd_notify),
            getConfigListEntry(_("OSD Notification Duration (sec)"), cfg.osd_duration),
            getConfigListEntry(_("Streaming Fast Parser (Large XMLTV)"), cfg.streaming_parser),
            getConfigListEntry(_("Incremental Delta Updates (Skip Unchanged)"), cfg.incremental_updates),
            getConfigListEntry(_("Auto-Purge Expired Events (>24h)"), cfg.auto_purge_24h),
            getConfigListEntry(_("Multi-Thread Background Workers"), cfg.worker_threads),
            getConfigListEntry(_("Smart Fuzzy Channel Mapping"), cfg.fuzzy_matching),
            getConfigListEntry(_("epg.dat Batch Commit Size"), cfg.batch_size),
            getConfigListEntry(_("Max Forecast Days"), cfg.max_days),
            getConfigListEntry(_("Clear Old EPG Before Import"), cfg.clear_old),
            getConfigListEntry(_("Truncate Long Descriptions"), cfg.strip_desc),
            getConfigListEntry(_("Auto-Fetch Posters (TMDB & elcinema)"), cfg.poster_enabled),
            getConfigListEntry(_("Poster Folder (Enigma2 Skin Path)"), cfg.poster_dir),
            getConfigListEntry(_("Max Poster Cache Size (MB)"), cfg.poster_max_mb),
            getConfigListEntry(_("TMDB API Key (Optional)"), cfg.tmdb_api_key),
            getConfigListEntry(_("Plugin Language"), cfg.language),
        ]
        self["config"].list = self.list
        if hasattr(self["config"], "setList"):
            self["config"].setList(self.list)
        elif hasattr(self["config"], "l") and self["config"].l:
            self["config"].l.setList(self.list)

    def refreshStats(self):
        stats_file = "/etc/epg-pro-mizouh1984/last_stats.json"
        if fileExists(stats_file):
            try:
                import json
                with open(stats_file, "r") as fp:
                    data = json.load(fp)
                if not isinstance(data, dict):
                    raise ValueError("Invalid stats")
                self["stats_label"].setText(
                    _("Updated: %d | Delta Skipped: %d | Purged: %d | %d ev/s")
                    % (
                        data.get("events", 0),
                        data.get("delta_skipped", 0),
                        data.get("purged", 0),
                        data.get("speed", 0),
                    )
                )
            except Exception:
                self["stats_label"].setText(_("No import statistics recorded yet"))
        else:
            self["stats_label"].setText(_("No import statistics recorded yet"))

    def keySave(self):
        try:
            self._ui_timer.stop()
        except Exception:
            pass
        cfg_list = getattr(self["config"], "list", None) or []
        for x in cfg_list:
            if x and len(x) > 1 and x[1] is not None:
                x[1].save()
        config.plugins.epg_pro_mizouh1984.save()
        try:
            configfile.save()
        except Exception:
            pass
        # Apply & persist selected plugin language immediately
        set_plugin_language(config.plugins.epg_pro_mizouh1984.language.value, persist=True)
        self.refresh_ui_texts()
        self.buildMenu()
        if _scheduler_instance:
            _scheduler_instance.reschedule()
        self.close(True)

    def keyCancel(self):
        try:
            self._ui_timer.stop()
        except Exception:
            pass
        cfg_list = getattr(self["config"], "list", None) or []
        for x in cfg_list:
            if x and len(x) > 1 and x[1] is not None:
                x[1].cancel()
        self.close(False)

    def runManualImport(self):
        mgr = get_bg_import_manager(self.session)
        started, _msg = mgr.start_import(session=self.session)
        if not started:
            self["status_label"].setText(_("Import already in progress..."))
            self._watching_import = True
            self._ui_timer.start(350, False)
            return
        msg = _("Background import started — you will be notified when complete.")
        self["status_label"].setText(msg)
        try:
            self["progress"].setValue(5)
        except Exception:
            pass
        self._watching_import = True
        self._ui_timer.start(350, False)

    def downloadUpdate(self):
        msg = _("Checking for plugin & bouquet updates...")
        self["update_status"].setText(msg)
        self._update_state = {"msg": msg, "done": False, "ok": False, "level": "info"}
        repo_val = (config.plugins.epg_pro_mizouh1984.github_repo.value or "").strip()
        if not repo_val or repo_val.startswith("hamouzmizou/"):
            repo_val = "mizouh1984/epg-pro-mizouh1984"
        updater = EPGUpdaterManager(
            repo=repo_val,
            branch="main",
            current_version=PLUGIN_VERSION,
        )
        updater.check_and_install_async(
            on_status=self._bg_upd_status,
            on_done=self._bg_upd_done,
        )
        self._ui_timer.start(350, False)

    def _bg_upd_status(self, msg):
        if self._update_state is not None:
            self._update_state["msg"] = str(msg)

    def _bg_upd_done(self, ok, msg, level="error"):
        if self._update_state is not None:
            self._update_state["ok"] = bool(ok)
            self._update_state["msg"] = str(msg)
            self._update_state["level"] = str(level or ("info" if ok else "error"))
            self._update_state["done"] = True

    def _poll_async_tasks(self):
        still_active = False
        if self._watching_import:
            mgr = get_bg_import_manager(self.session)
            st = mgr.get_state() if mgr else {}
            try:
                self["progress"].setValue(st.get("percent", 0))
            except Exception:
                pass
            if st.get("running"):
                self["status_label"].setText(st.get("msg", ""))
                still_active = True
            elif st.get("done"):
                summary = st.get("summary") or {}
                done_msg = _("Completed: %d events in %.1fs (%d errors)") % (
                    summary.get("events", 0),
                    summary.get("duration", 0.0),
                    summary.get("errors", 0),
                )
                self["status_label"].setText(done_msg)
                self.refreshStats()
                self._watching_import = False
                if mgr:
                    mgr.consume_ui_completion()
                self.session.open(MessageBox, done_msg, MessageBox.TYPE_INFO, timeout=8)
            else:
                self._watching_import = False

        if self._update_state is not None:
            ust = self._update_state
            self["update_status"].setText(ust["msg"])
            if ust["done"]:
                ok = ust["ok"]
                msg = ust["msg"]
                level = ust.get("level", "error")
                self._update_state = None
                if ok:
                    low = str(msg or "").lower()
                    if ("updated to" in low) or ("restart enigma2" in low) or ("تم التحديث" in str(msg or "")):
                        self.session.openWithCallback(
                            self._on_restart_gui_confirm,
                            MessageBox,
                            _("Update installed successfully!\n%s\n\nRestart Enigma2 GUI now to activate?") % msg,
                            MessageBox.TYPE_YESNO,
                        )
                    else:
                        self.session.open(
                            MessageBox,
                            _("Update downloaded successfully!\n%s") % msg,
                            MessageBox.TYPE_INFO,
                            timeout=8,
                        )
                elif level == "info":
                    self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=8)
                else:
                    self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=8)
            else:
                still_active = True

        if not still_active:
            try:
                self._ui_timer.stop()
            except Exception:
                pass

    def _on_restart_gui_confirm(self, confirmed):
        if confirmed:
            try:
                from Screens.Standby import TryQuitMainloop
                self.session.open(TryQuitMainloop, 3)
            except Exception:
                pass

    def openChannelSelector(self):
        try:
            self.session.open(ChannelSelectorScreen)
        except Exception as exc:
            self.session.open(MessageBox, "Channels Error: %s" % str(exc), MessageBox.TYPE_ERROR, timeout=8)


def sessionstart(reason, **kwargs):
    global _scheduler_instance
    try:
        if reason == 0 and "session" in kwargs:
            get_bg_import_manager(kwargs["session"])
            _scheduler_instance = EPGSchedulerManager(kwargs["session"])
            _scheduler_instance.start()
    except Exception:
        logger = setup_logger()
        logger.error("sessionstart failed:\n%s", traceback.format_exc())


def main(session, **kwargs):
    try:
        cfg = getattr(getattr(config, "plugins", None), "epg_pro_mizouh1984", None)
        if cfg and hasattr(cfg, "language") and cfg.language is not None:
            set_plugin_language(cfg.language.value, persist=False)
        def open_settings(on_done=None):
            if on_done:
                session.openWithCallback(on_done, EPGProMizouh1984SettingsScreen)
            else:
                session.open(EPGProMizouh1984SettingsScreen)
        session.open(BouquetSelectorScreen, open_settings_cb=open_settings)
    except Exception as exc:
        logger = setup_logger()
        tb_text = traceback.format_exc()
        logger.error("Failed to open BouquetSelectorScreen:\n%s", tb_text)
        origin = ""
        try:
            last_lines = [ln.strip() for ln in tb_text.strip().splitlines() if ln.strip().startswith("File ")]
            if last_lines:
                origin = "\n" + last_lines[-1]
        except Exception:
            origin = ""
        try:
            session.open(
                MessageBox,
                "EPG PRO mizouh1984 Error:\n%s%s\nCheck /var/log/epg-pro-mizouh1984.log" % (str(exc), origin),
                MessageBox.TYPE_ERROR,
                timeout=10,
            )
        except Exception:
            pass


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name="EPG PRO mizouh1984",
            description=_("Full-HD XMLTV EPG importer with bouquet checklist, satellite sync, and OTA updates"),
            where=[PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU],
            icon="plugin.png",
            needsRestart=False,
            fnc=main,
        ),
        PluginDescriptor(
            where=PluginDescriptor.WHERE_SESSIONSTART,
            fnc=sessionstart,
        ),
    ]
