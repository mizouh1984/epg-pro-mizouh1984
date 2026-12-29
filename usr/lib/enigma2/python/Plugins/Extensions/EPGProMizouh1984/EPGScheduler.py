# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import json
import time
from datetime import datetime, timedelta
from enigma import eTimer, eEPGCache, iPlayableService
from Components.config import config
from Tools import Notifications
from Screens.MessageBox import MessageBox
import NavigationInstance
from . import _
from .EPGImport import EPGImportEngine, setup_logger
from .EPGUpdater import EPGUpdaterManager
from .PosterFetcher import fetch_poster_async
from .SatelliteScanner import detect_sat_from_service_ref

try:
    from urllib.request import urlopen, Request
except ImportError:
    from urllib2 import urlopen, Request


class EPGSchedulerManager(object):
    def __init__(self, session):
        self.session = session
        self.logger = setup_logger()
        self.timer = eTimer()
        self.timer.callback.append(self.on_timer_fired)
        self.last_zap_sat_fetch = {}
        self._zap_hook_registered = False

    def start(self):
        self.reschedule()
        self.register_on_zap_hook()

    def register_on_zap_hook(self):
        if self._zap_hook_registered or not self.session or not hasattr(self.session, "nav"):
            return
        try:
            self.session.nav.event.append(self.on_service_event)
            self._zap_hook_registered = True
            self.logger.info("Registered On-Zap EPG satellite watcher.")
        except Exception as exc:
            self.logger.warning("Could not register On-Zap watcher: %s", exc)

    def on_service_event(self, event):
        if event != iPlayableService.evStart:
            return
        cfg = config.plugins.epg_pro_mizouh1984
        if not cfg.fetch_on_zap.value:
            return
        try:
            ref = self.session.nav.getCurrentlyPlayingServiceReference()
            if not ref:
                return
            sref = ref.toString()
            sat = detect_sat_from_service_ref(sref)
            if not sat:
                return
            # Check if channel already has upcoming EPG events + auto-fetch current poster
            epgcache = eEPGCache.getInstance()
            now_ts = int(time.time())
            events = epgcache.lookupEvent(["IBDT", (sref, 0, now_ts, 3600 * 6)])
            if events and len(events) > 0 and len(events[0]) >= 4 and events[0][3]:
                if getattr(getattr(cfg, "poster_enabled", None), "value", False):
                    fetch_poster_async(events[0][3])
            if events and len(events) >= 2:
                return
            # 10-minute cooldown per satellite (or IPTV) to keep zapping instant
            cooldown = 900 if sat == "IPTV" else 600
            last_t = self.last_zap_sat_fetch.get(sat, 0)
            if now_ts - last_t < cooldown:
                return
            self.last_zap_sat_fetch[sat] = now_ts
            self.logger.info("On-Zap EPG missing for %s (%s). Triggering background fetch...", sref, sat)
            engine = EPGImportEngine(target_sat=sat)
            engine.start_async()
        except Exception as exc:
            self.logger.warning("On-Zap check error: %s", exc)

    def _extract_hour_minute(self, clock_val):
        # Enigma2 ConfigClock.value is [hour, minute]; handle int fallback safely
        if isinstance(clock_val, (list, tuple)) and len(clock_val) >= 2:
            return int(clock_val[0]) % 24, int(clock_val[1]) % 60
        try:
            sec = int(clock_val)
            return (sec // 3600) % 24, (sec % 3600) // 60
        except Exception:
            return 4, 0

    def reschedule(self):
        self.timer.stop()
        cfg = config.plugins.epg_pro_mizouh1984
        if not cfg.enabled.value:
            return

        repeat_h = int(cfg.repeat_hours.value)
        if repeat_h > 0:
            delay_ms = repeat_h * 3600 * 1000
        else:
            now = datetime.now()
            target_h, target_m = self._extract_hour_minute(cfg.daily_time.value)
            target = now.replace(hour=target_h, minute=target_m, second=0, microsecond=0)
            if target <= now:
                target += timedelta(days=1)
            delay_ms = int((target - now).total_seconds() * 1000)

        self.timer.start(delay_ms, True)
        self.logger.info("Next scheduled satellite EPG import in %.1f minutes.", delay_ms / 60000.0)

    def on_timer_fired(self):
        cfg = config.plugins.epg_pro_mizouh1984
        if cfg.skip_recording.value and NavigationInstance.instance:
            try:
                if NavigationInstance.instance.RecordTimer.isRecording():
                    self.timer.start(15 * 60 * 1000, True)
                    return
            except Exception:
                pass

        if cfg.auto_self_update.value:
            updater = EPGUpdaterManager(
                repo=cfg.github_repo.value,
                branch="main",
                current_version="3.0.1",
            )
            updater.check_and_install_async(
                on_done=lambda ok, msg, *_args: self._start_daily_import()
            )
        else:
            self._start_daily_import()
        self.reschedule()

    def _start_daily_import(self):
        engine = EPGImportEngine(on_complete=self.on_import_complete)
        engine.start_async()

    def on_import_complete(self, summary):
        cfg = config.plugins.epg_pro_mizouh1984
        has_errors = summary.get("errors", 0) > 0

        if cfg.osd_notify.value and (not cfg.notify_error_only.value or has_errors):
            msg = _(
                "EPG PRO mizouh1984 Complete\n"
                "Events: %d | Channels: %d\n"
                "Duration: %.1fs | Errors: %d"
            ) % (
                summary.get("events", 0),
                summary.get("channels", 0),
                summary.get("duration", 0.0),
                summary.get("errors", 0),
            )
            msg_type = MessageBox.TYPE_WARNING if has_errors else MessageBox.TYPE_INFO
            Notifications.AddPopup(
                msg,
                msg_type,
                int(cfg.osd_duration.value),
                "EPGProMizouh1984Notify",
            )

        if cfg.webhook_enabled.value and cfg.webhook_url.value:
            self.send_webhook(cfg.webhook_url.value, summary)

    def send_webhook(self, url, summary):
        try:
            payload = json.dumps({
                "plugin": "epg-pro-mizouh1984",
                "status": "warning" if summary.get("errors", 0) else "ok",
                "summary": summary,
            }).encode("utf-8")
            req = Request(url, data=payload, headers={"Content-Type": "application/json"})
            urlopen(req, timeout=10)
        except Exception as exc:
            self.logger.error("Webhook notification failed: %s", exc)
