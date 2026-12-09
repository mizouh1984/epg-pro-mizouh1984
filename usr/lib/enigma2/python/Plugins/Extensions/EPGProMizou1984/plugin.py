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
config.plugins.epg_pro_mizou1984.max_desc_len = ConfigInteger(default=420, limits=(120, 200
