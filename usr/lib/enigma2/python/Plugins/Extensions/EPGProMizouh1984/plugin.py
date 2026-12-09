# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
import time
import traceback
from enigma import getDesktop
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
    ConfigSubsection,
    ConfigYesNo,
    ConfigClock,
    ConfigInteger,
    ConfigSelection,
    ConfigText,
    getConfigListEntry,
)
from Tools.Directories import fileExists
from . import _
from .EPGImport import EPGImportEngine, setup_logger
from .EPGScheduler import EPGSchedulerManager
from .ChannelSelector import ChannelSelectorScreen
from .EPGUpdater import EPGUpdaterManager
from .SatelliteScanner import detect_installed_satellites

PLUGIN_VERSION = "2.7.0"

# Proper Enigma2 ConfigClock default as epoch timestamp (list [H, M] internally)
_DEFAULT_CLOCK_TS = int(time.mktime((2020, 1, 1, 4, 0, 0, 0, 0, -1)))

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
config.plugins.epg_pro_mizouh1984.github_repo = ConfigText(default="hamouzmizou/epg-pro-mizouh1984", fixed_size=False)
config.plugins.epg_pro_mizouh1984.language = ConfigSelection(
    default="ar",
    choices=[
        ("ar", "العربية (Arabic)"),
        ("en", "English"),
        ("fr", "Français"),
        ("de", "Deutsch"),
        ("es", "Español"),
        ("tr", "Türkçe"),
    ],
)

SKIN_FHD = """
<screen name="EPGProMizouh1984Screen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#090d16" title="epg-pro-mizouh1984">
    <eLabel position="0,0" size="1920,104" backgroundColor="#0f172a" zPosition="-1" />
    <eLabel position="0,104" size="1920,2" backgroundColor="#1e293b" />
    <widget name="version_label" position="60,26" size="960,52" font="Regular;34" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="satellites_label" position="1040,26" size="820,52" font="Regular;24" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />

    <eLabel position="60,136" size="1180,720" backgroundColor="#111827" zPosition="-1" />
    <widget name="config" position="84,156" size="1132,680" itemHeight="54" font="Regular;28" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />

    <eLabel position="1270,136" size="590,720" backgroundColor="#111827" zPosition="-1" />
    <widget name="channels_count_label" position="1300,164" size="530,44" font="Regular;28" foregroundColor="#34d399" backgroundColor="#111827" transparent="1" />
    <widget name="schedule_info_label" position="1300,224" size="530,40" font="Regular;25" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" />
    <widget name="engine_mode_label" position="1300,278" size="530,40" font="Regular;24" foregroundColor="#94a3b8" backgroundColor="#111827" transparent="1" />
    <eLabel position="1300,340" size="530,2" backgroundColor="#1e293b" />
    <widget name="stats_label" position="1300,368" size="530,100" font="Regular;24" foregroundColor="#cbd5e1" backgroundColor="#111827" transparent="1" />
    <eLabel position="1300,486" size="530,2" backgroundColor="#1e293b" />
    <widget name="update_status" position="1300,514" size="530,130" font="Regular;23" foregroundColor="#38bdf8" backgroundColor="#111827" transparent="1" />
    <widget source="key_info" render="Label" position="1300,770" size="530,54" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0369a1" />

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
<screen name="EPGProMizouh1984Screen" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#090d16" title="epg-pro-mizouh1984">
    <eLabel position="0,0" size="1280,70" backgroundColor="#0f172a" zPosition="-1" />
    <widget name="version_label" position="40,16" size="600,38" font="Regular;24" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="satellites_label" position="660,16" size="580,38" font="Regular;18" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />

    <eLabel position="40,90" size="780,480" backgroundColor="#111827" zPosition="-1" />
    <widget name="config" position="56,104" size="748,452" itemHeight="36" font="Regular;20" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />

    <eLabel position="840,90" size="400,480" backgroundColor="#111827" zPosition="-1" />
    <widget name="channels_count_label" position="860,110" size="360,30" font="Regular;20" foregroundColor="#34d399" backgroundColor="#111827" transparent="1" />
    <widget name="schedule_info_label" position="860,150" size="360,28" font="Regular;18" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" />
    <widget name="engine_mode_label" position="860,186" size="360,28" font="Regular;17" foregroundColor="#94a3b8" backgroundColor="#111827" transparent="1" />
    <widget name="stats_label" position="860,236" size="360,72" font="Regular;17" foregroundColor="#cbd5e1" backgroundColor="#111827" transparent="1" />
    <widget name="update_status" position="860,330" size="360,90" font="Regular;17" foregroundColor="#38bdf8" backgroundColor="#111827" transparent="1" />
    <widget source="key_info" render="Label" position="860,510" size="360,40" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0369a1" />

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


class EPGProMizouh1984Screen(ConfigListScreen, Screen):
    def __init__(self, session):
        # Select responsive embedded Full-HD or HD skin before Screen.__init__
        try:
            desktop_w = getDesktop(0).size().width()
        except Exception:
            desktop_w = 1920
        self.skin = SKIN_FHD if desktop_w >= 1900 else SKIN_HD

        Screen.__init__(self, session)
        self.skinName = ["EPGProMizouh1984Screen", "Setup"]
        self.setTitle(_("epg-pro-mizouh1984 — Full HD Control Center"))

        detected_sats = sorted(list(detect_installed_satellites()))
        sats_text = ", ".join(detected_sats) if detected_sats else "7.0W, 25.5E, 26.0E, 13.0E, 19.2E, 28.2E, 42.0E"

        self["key_red"] = StaticText(_("Cancel"))
        self["key_green"] = StaticText(_("Save"))
        self["key_yellow"] = StaticText(_("Manual Import"))
        self["key_blue"] = StaticText(_("Select Channels"))
        self["key_info"] = StaticText(_("Download Update"))

        self["version_label"] = Label("epg-pro-mizouh1984 v%s" % PLUGIN_VERSION)
        self["satellites_label"] = Label(_("Satellites: %s") % sats_text)
        self["channels_count_label"] = Label(_("Active EPG Channels: %d") % 43)
        self["schedule_info_label"] = Label(_("Daily Auto-Sync: %02d:%02d") % (4, 0))
        self["engine_mode_label"] = Label(_("Engine: Delta + RAM (.gz/.xz/.zip) + %d Workers") % 3)
        self["status_label"] = Label(_("Ready — Press Yellow to Import or INFO to Download Update"))
        self["stats_label"] = Label("")
        self["update_status"] = Label(_("GitHub Repo: hamouzmizou/epg-pro-mizouh1984"))
        self["progress"] = ProgressBar()

        self.list = []
        # Universal ConfigListScreen init (no non-standard on_change kwarg)
        ConfigListScreen.__init__(self, self.list, session=session)
        self.buildMenu()

        self["actions"] = ActionMap(
            ["SetupActions", "ColorActions", "EPGSelectActions"],
            {
                "cancel": self.keyCancel,
                "red": self.keyCancel,
                "save": self.keySave,
                "green": self.keySave,
                "yellow": self.runManualImport,
                "blue": self.openChannelSelector,
                "info": self.downloadUpdate,
            },
            -2,
        )
        self.onLayoutFinish.append(self.onScreenReady)

    def onScreenReady(self):
        try:
            self["progress"].setValue(0)
        except Exception:
            pass
        self.refreshStats()

    def buildMenu(self):
        cfg = config.plugins.epg_pro_mizouh1984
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
        stats_file = "/etc/epg-pro-mizouh1984/last_stats.json"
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
        for x in self["config"].list:
            x[1].save()
        config.plugins.epg_pro_mizouh1984.save()
        if _scheduler_instance:
            _scheduler_instance.reschedule()
        self.close(True)

    def keyCancel(self):
        for x in self["config"].list:
            x[1].cancel()
        self.close(False)

    def runManualImport(self):
        global _engine_instance
        if _engine_instance and _engine_instance.is_running:
            self["status_label"].setText(_("Import already in progress..."))
            return
        self["status_label"].setText(_("Starting satellite-aware streaming XMLTV import..."))
        _engine_instance = EPGImportEngine(
            on_progress=self.onProgress,
            on_complete=self.onImportComplete,
        )
        _engine_instance.start_async()

    def downloadUpdate(self):
        self["update_status"].setText(_("Checking GitHub for plugin & bouquet updates..."))
        updater = EPGUpdaterManager(
            repo=config.plugins.epg_pro_mizouh1984.github_repo.value,
            branch="main",
            current_version=PLUGIN_VERSION,
        )
        updater.check_and_install_async(
            on_status=lambda msg: self["update_status"].setText(str(msg)),
            on_done=self.onUpdateDone,
        )

    def onUpdateDone(self, ok, message):
        self["update_status"].setText(str(message))
        if ok:
            self.session.open(
                MessageBox,
                _("Update downloaded successfully!\n%s") % str(message),
                MessageBox.TYPE_INFO,
                timeout=8,
            )

    def onProgress(self, percent, message):
        try:
            self["progress"].setValue(int(percent))
        except Exception:
            pass
        self["status_label"].setText(str(message))

    def onImportComplete(self, summary):
        try:
            self["progress"].setValue(100)
        except Exception:
            pass
        self["status_label"].setText(
            _("Completed: %d events in %.1fs (%d errors)")
            % (summary.get("events", 0), summary.get("duration", 0.0), summary.get("errors", 0))
        )
        self.refreshStats()

    def openChannelSelector(self):
        self.session.open(ChannelSelectorScreen)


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
        session.open(EPGProMizouh1984Screen)
    except Exception as exc:
        logger = setup_logger()
        logger.error("Failed to open EPGProMizouh1984Screen:\n%s", traceback.format_exc())
        try:
            session.open(
                MessageBox,
                "epg-pro-mizouh1984 Error:\n%s\nCheck /var/log/epg-pro-mizouh1984.log" % str(exc),
                MessageBox.TYPE_ERROR,
                timeout=10,
            )
        except Exception:
            pass


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name="epg-pro-mizouh1984",
            description=_("Full-HD XMLTV EPG importer with receiver satellite auto-sync and OTA updates"),
            where=[PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU],
            needsRestart=False,
            fnc=main,
        ),
        PluginDescriptor(
            where=PluginDescriptor.WHERE_SESSIONSTART,
            fnc=sessionstart,
        ),
    ]
