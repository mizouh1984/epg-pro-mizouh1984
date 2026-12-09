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
from .EPGImport import EPGImportEngine, setup_logger
from .EPGScheduler import EPGSchedulerManager
from .BouquetSelector import BouquetSelectorScreen
from .ChannelSelector import ChannelSelectorScreen
from .EPGUpdater import EPGUpdaterManager
from .SatelliteScanner import detect_installed_satellites

PLUGIN_VERSION = "2.8.0"
DEFAULT_GITHUB_REPO = "mizouh1984/epg-pro-mizouh1984"

# Proper Enigma2 ConfigClock default as epoch timestamp (list [H, M] internally)
_DEFAULT_CLOCK_TS = int(time.mktime((2020, 1, 1, 4, 0, 0, 0, 0, -1)))
_SAVED_LANG = read_saved_language("ar")

config.plugins.epg_pro_mizou1984 = ConfigSubsection()
config.plugins.epg_pro_mizou1984.enabled = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.daily_time = ConfigClock(default=_DEFAULT_CLOCK_TS)
config.plugins.epg_pro_mizou1984.repeat_hours = ConfigInteger(default=0, limits=(0, 24))
config.plugins.epg_pro_mizou1984.wake_standby = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.return_standby = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.skip_recording = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.boot_delay = ConfigInteger(default=5, limits=(0, 30))
config.plugins.epg_pro_mizou1984.auto_detect_satellites = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.fetch_on_zap = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.auto_self_update = ConfigYesNo(default=True)

config.plugins.epg_pro_mizou1984.osd_notify = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.osd_duration = ConfigInteger(default=10, limits=(3, 60))
config.plugins.epg_pro_mizou1984.notify_error_only = ConfigYesNo(default=False)
config.plugins.epg_pro_mizou1984.webhook_enabled = ConfigYesNo(default=False)
config.plugins.epg_pro_mizou1984.webhook_url = ConfigText(default="", fixed_size=False)

config.plugins.epg_pro_mizou1984.streaming_parser = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.incremental_updates = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.auto_purge_24h = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.worker_threads = ConfigInteger(default=3, limits=(1, 4))
config.plugins.epg_pro_mizou1984.fuzzy_matching = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.batch_size = ConfigInteger(default=5000, limits=(500, 20000))
config.plugins.epg_pro_mizou1984.max_days = ConfigInteger(default=7, limits=(1, 14))
config.plugins.epg_pro_mizou1984.clear_old = ConfigYesNo(default=False)
config.plugins.epg_pro_mizou1984.strip_desc = ConfigYesNo(default=True)
config.plugins.epg_pro_mizou1984.max_desc_len = ConfigInteger(default=420, limits=(120, 2000))
config.plugins.epg_pro_mizou1984.github_repo = ConfigText(default=DEFAULT_GITHUB_REPO, fixed_size=False)

# Auto-migrate any old saved repo setting in /etc/enigma2/settings
if config.plugins.epg_pro_mizou1984.github_repo.value.strip() in (
    "",
    "hamouzmizou/epg-pro-mizou1984",
    "hamouzmizou/epg-pro-mizouh1984",
    "mizouh1984/epg-pro-mizou1984",
):
    config.plugins.epg_pro_mizou1984.github_repo.value = DEFAULT_GITHUB_REPO
    config.plugins.epg_pro_mizou1984.github_repo.save()
    try:
        configfile.save()
    except Exception:
        pass

config.plugins.epg_pro_mizou1984.language = ConfigSelection(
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

set_plugin_language(config.plugins.epg_pro_mizou1984.language.value, persist=False)

SKIN_FHD = """
<screen name="EPGProMizou1984Settings" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#090d16" title="EPG PRO mizou1984 — Settings">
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
<screen name="EPGProMizou1984Settings" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#090d16" title="EPG PRO mizou1984 — Settings">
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
_engine_instance = None


class EPGProMizou1984SettingsScreen(ConfigListScreen, Screen):
    def __init__(self, session):
        set_plugin_language(config.plugins.epg_pro_mizou1984.language.value, persist=False)

        try:
            self.desktop_w = getDesktop(0).size().width()
        except Exception:
            self.desktop_w = 1920
        self.skin = SKIN_FHD if self.desktop_w >= 1900 else SKIN_HD

        Screen.__init__(self, session)
        # Unique skinName prevents OpenPLi global "Setup" skin from hiding widgets
        self.skinName = ["EPGProMizou1984Settings"]

        detected_sats = sorted(list(detect_installed_satellites()))
        self.sats_text = ", ".join(detected_sats) if detected_sats else "7.0W, 25.5E, 26.0E, 13.0E, 19.2E, 28.2E, 42.0E"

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
        self["update_status"] = Label(_("GitHub Repo: %s") % config.plugins.epg_pro_mizou1984.github_repo.value)
        self["progress"] = ProgressBar()

        self.list = []
        self._import_state = None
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
        self.setTitle(_("EPG PRO mizou1984 — Settings"))
        self["key_red"].setText(_("Cancel"))
        self["key_green"].setText(_("Save"))
        self["key_yellow"].setText(_("Manual Import"))
        self["key_blue"].setText(_("Channels List"))
        self["key_info"].setText(_("INFO: Download Update"))
        self["version_label"].setText("EPG PRO mizou1984 — %s" % _("Settings"))
        self["satellites_label"].setText(_("Satellites: %s") % self.sats_text)
        self["channels_count_label"].setText(_("Active EPG Channels: %d") % 43)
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

    def buildMenu(self):
        cfg = config.plugins.epg_pro_mizou1984
        self.list = [
            getConfigListEntry(_("Enable Daily Auto Update"), cfg.enabled),
            getConfigListEntry(_("Daily Import Time"), cfg.daily_time),
            getConfigListEntry(_("Auto-Detect Receiver Satellites"), cfg.auto_detect_satellites),
            getConfigListEntry(_("Auto-Fetch EPG On Channel Zap"), cfg.fetch_on_zap),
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
            getConfigListEntry(_("GitHub Update Repository"), cfg.github_repo),
            getConfigListEntry(_("Plugin Language"), cfg.language),
        ]
        self["config"].list = self.list
        if hasattr(self["config"], "setList"):
            self["config"].setList(self.list)
        elif hasattr(self["config"], "l") and self["config"].l:
            self["config"].l.setList(self.list)

    def refreshStats(self):
        stats_file = "/etc/epg-pro-mizou1984/last_stats.json"
        if fileExists(stats_file):
            try:
                import json
                with open(stats_file, "r") as fp:
                    data = json.load(fp)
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
        for x in self["config"].list:
            x[1].save()
        config.plugins.epg_pro_mizou1984.save()
        try:
            configfile.save()
        except Exception:
            pass
        # Apply & persist selected plugin language immediately
        set_plugin_language(config.plugins.epg_pro_mizou1984.language.value, persist=True)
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
        for x in self["config"].list:
            x[1].cancel()
        self.close(False)

    def runManualImport(self):
        global _engine_instance
        if _engine_instance and _engine_instance.is_running:
            self["status_label"].setText(_("Import already in progress..."))
            return
        msg = _("Starting satellite-aware streaming XMLTV import...")
        self["status_label"].setText(msg)
        self._import_state = {"percent": 5, "msg": msg, "done": False, "summary": None}
        _engine_instance = EPGImportEngine(
            on_progress=self._bg_on_progress,
            on_complete=self._bg_on_complete,
        )
        _engine_instance.start_async()
        self._ui_timer.start(250, False)

    def _bg_on_progress(self, percent, message):
        if self._import_state is not None:
            self._import_state["percent"] = int(percent)
            self._import_state["msg"] = str(message)

    def _bg_on_complete(self, summary):
        if self._import_state is not None:
            self._import_state["percent"] = 100
            self._import_state["summary"] = summary
            self._import_state["done"] = True

    def downloadUpdate(self):
        msg = _("Checking GitHub for plugin & bouquet updates...")
        self["update_status"].setText(msg)
        self._update_state = {"msg": msg, "done": False, "ok": False}
        repo_val = config.plugins.epg_pro_mizou1984.github_repo.value.strip() or DEFAULT_GITHUB_REPO
        updater = EPGUpdaterManager(
            repo=repo_val,
            branch="main",
            current_version=PLUGIN_VERSION,
        )
        updater.check_and_install_async(
            on_status=self._bg_upd_status,
            on_done=self._bg_upd_done,
        )
        self._ui_timer.start(250, False)

    def _bg_upd_status(self, msg):
        if self._update_state is not None:
            self._update_state["msg"] = str(msg)

    def _bg_upd_done(self, ok, msg):
        if self._update_state is not None:
            self._update_state["ok"] = bool(ok)
            self._update_state["msg"] = str(msg)
            self._update_state["done"] = True

    def _poll_async_tasks(self):
        still_active = False
        if self._import_state is not None:
            st = self._import_state
            try:
                self["progress"].setValue(st["percent"])
            except Exception:
                pass
            if st["done"]:
                summary = st.get("summary") or {}
                done_msg = _("Completed: %d events in %.1fs (%d errors)") % (
                    summary.get("events", 0),
                    summary.get("duration", 0.0),
                    summary.get("errors", 0),
                )
                self["status_label"].setText(done_msg)
                self.refreshStats()
                self._import_state = None
                self.session.open(MessageBox, done_msg, MessageBox.TYPE_INFO, timeout=6)
            else:
                self["status_label"].setText(st["msg"])
                still_active = True

        if self._update_state is not None:
            ust = self._update_state
            self["update_status"].setText(ust["msg"])
            if ust["done"]:
                ok = ust["ok"]
                msg = ust["msg"]
                self._update_state = None
                if ok:
                    self.session.open(
                        MessageBox,
                        _("Update downloaded successfully!\n%s") % msg,
                        MessageBox.TYPE_INFO,
                        timeout=8,
                    )
                else:
                    self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=8)
            else:
                still_active = True

        if not still_active:
            self._ui_timer.stop()

    def openChannelSelector(self):
        try:
            self.session.open(ChannelSelectorScreen)
        except Exception as exc:
            self.session.open(MessageBox, "Channels Error: %s" % str(exc), MessageBox.TYPE_ERROR, timeout=8)


def sessionstart(reason, **kwargs):
    global _scheduler_instance
    try:
        if reason == 0 and "session" in kwargs:
            _scheduler_instance = EPGSchedulerManager(kwargs["session"])
            _scheduler_instance.start()
    except Exception:
        logger = setup_logger()
        logger.error("sessionstart failed:\n%s", traceback.format_exc())


def main(session, **kwargs):
    try:
        set_plugin_language(config.plugins.epg_pro_mizou1984.language.value, persist=False)
        def open_settings(on_done=None):
            if on_done:
                session.openWithCallback(on_done, EPGProMizou1984SettingsScreen)
            else:
                session.open(EPGProMizou1984SettingsScreen)
        session.open(BouquetSelectorScreen, open_settings_cb=open_settings)
    except Exception as exc:
        logger = setup_logger()
        logger.error("Failed to open BouquetSelectorScreen:\n%s", traceback.format_exc())
        try:
            session.open(
                MessageBox,
                "EPG PRO mizou1984 Error:\n%s\nCheck /var/log/epg-pro-mizou1984.log" % str(exc),
                MessageBox.TYPE_ERROR,
                timeout=10,
            )
        except Exception:
            pass


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name="EPG PRO mizou1984",
            description=_("Full-HD XMLTV EPG importer with bouquet checklist, satellite sync, and OTA updates"),
            where=[PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU],
            needsRestart=False,
            fnc=main,
        ),
        PluginDescriptor(
            where=PluginDescriptor.WHERE_SESSIONSTART,
            fnc=sessionstart,
        ),
    ]
