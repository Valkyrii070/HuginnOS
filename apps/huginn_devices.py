"""Devices: Huginn's own app for gaming mice, keyboards and their docks (Razer for now, huginn_razer.py), and the
background service that keeps them as you set them.

  the app       python3 huginn_app.py devices        (Devices.qml; this module's Devices object)
  the service   huginn_devices.py service             (huginn-devices.service, a user service)

Settings live in ~/.config/huginn/devices.json, by device family (the same mouse by cable or by its receiver is
one device). The service puts them back whenever a device appears (a receiver plugged in, a mouse woken up),
reads batteries every minute into $XDG_RUNTIME_DIR/huginn/devices.json for the top bar and the Control Centre,
and warns once when one runs low. Lighting that moves (games, the screen, sound) is huginn_lighting.py, run by the
same service."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import huginn_razer as rz

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "huginn" / "devices.json"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "huginn" / "devices.json"
PALETTE = ["#3DD68C", "#22B8CF", "#4C8BF5", "#8B5CF6", "#E07AC8", "#E5484D", "#F59E0B", "#FFFFFF"]
DEFAULT_LIGHT = {"effect": "spectrum", "colours": ["#3DD68C", "#4C8BF5"], "speed": 2, "direction": 1, "brightness": 80}
CORSAIR = 0x1B1C


def defaults(model: rz.Model) -> dict:
    d = {"light": dict(DEFAULT_LIGHT)}
    if model.kind == "keyboard":
        d["light"]["effect"] = "wave"
    if "dpi" in model.has:
        d.update(stages=[[400, 400], [800, 800], [1600, 1600], [3200, 3200]], active=2, polling=1000)
    if "idle" in model.has:
        d.update(idle=300, low=15)
    return d


def load_config(path: Path = None) -> dict:
    try:
        cfg = json.loads((path or CONFIG).read_text())
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(cfg: dict, path: Path = None) -> None:
    path = path or CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.new")
    tmp.write_text(json.dumps(cfg, indent=1, sort_keys=True))
    os.replace(tmp, path)


def settings_for(cfg: dict, model: rz.Model) -> dict:
    """This family's settings over its defaults; with Same lighting on everything, the shared lighting."""
    d = defaults(model)
    own = (cfg.get("devices") or {}).get(model.family) or {}
    d.update({k: v for k, v in own.items() if k != "light"})
    d["light"].update(own.get("light") or {})
    if cfg.get("sync") and cfg.get("light"):
        d["light"].update(cfg["light"])
    if d["light"].get("effect") not in model.effects:            # (a keyboard's wave on a mouse: its nearest)
        d["light"]["effect"] = "spectrum" if "spectrum" in model.effects else "static"
    return d


def corsair_headsets(sysfs: str = "/sys/bus/usb/devices") -> list:
    """Corsair headsets plugged in (by their receiver): recognised, so the app can say what works with them."""
    out = []
    try:
        names = os.listdir(sysfs)
    except OSError:
        return out
    for n in sorted(names):
        base = Path(sysfs) / n
        try:
            if int((base / "idVendor").read_text(), 16) != CORSAIR:
                continue
            product = (base / "product").read_text().strip()
        except (OSError, ValueError):
            continue
        if any(w in product.upper() for w in ("VIRTUOSO", "HS80", "HS70", "VOID", "HS65", "HS55")):
            out.append({"name": product.title().replace("Corsair", "Corsair").strip(), "port": n})
    return out


class Manager:
    """The devices plugged in now, and their settings. Used by the app and by the service; every exchange with a
    device is locked on its hidraw node, so the two never cross."""

    def __init__(self, finder=rz.find, opener=rz.Device, config: Path = None):
        self.finder, self.opener, self.config = finder, opener, config or CONFIG
        self.devices = {}             # node -> Device
        self.pending = set()          # nodes whose settings haven't gone in yet (asleep when they came)
        self.info = {}                # node -> {serial, firmware}

    def scan(self) -> tuple:
        found = {f.node: f for f in self.finder()}
        added = [n for n in found if n not in self.devices]
        gone = [n for n in self.devices if n not in found]
        for n in gone:
            self.devices.pop(n).close()
            self.pending.discard(n)
            self.info.pop(n, None)
        for n in added:
            try:
                self.devices[n] = self.opener(found[n])
            except OSError:
                continue
            self.pending.add(n)
        return [n for n in added if n in self.devices], gone

    def apply(self, node: str, what=("dpi", "polling", "idle", "low", "light")) -> bool:
        """Put this device's settings in. False when it didn't answer (it stays pending)."""
        dev = self.devices.get(node)
        if dev is None:
            return False
        m, s = dev.model, settings_for(load_config(self.config), dev.model)
        try:
            if "dpi" in what and "dpi" in m.has:
                dev.set_dpi_stages(s["active"], s["stages"])
            if "polling" in what and "polling" in m.has:
                dev.set_polling(int(s["polling"]))
            if "idle" in what and "idle" in m.has:
                dev.set_idle(int(s["idle"]))
            if "low" in what and "low" in m.has:
                dev.set_low_battery(int(s["low"]))
            if "light" in what:
                self.light(dev, s["light"])
        except (rz.Asleep, OSError):
            self.pending.add(node)
            return False
        except rz.Unsupported:
            pass
        self.pending.discard(node)
        return True

    @staticmethod
    def light(dev: rz.Device, light: dict) -> None:
        name = light.get("effect", "static")
        if "brightness" in dev.model.has:
            dev.set_brightness(int(light.get("brightness", 80)))
        dev.set_effect(name, light.get("colours") or [], int(light.get("speed", 2)), int(light.get("direction", 1)))

    def read(self, node: str) -> dict:
        """What the device says now: battery, DPI, polling, sleep, warning, brightness. asleep=True when it didn't
        answer."""
        dev = self.devices[node]
        m, out = dev.model, {"asleep": False}
        try:
            if node not in self.info:
                info = {}
                for key, fn in (("serial", dev.serial), ("firmware", dev.firmware)):
                    try:
                        info[key] = fn()
                    except rz.Unsupported:
                        info[key] = ""
                self.info[node] = info
            out.update(self.info[node])
            if "battery" in m.has:
                out["battery"], out["charging"] = dev.battery()
            if "dpi" in m.has:
                out["active"], out["stages"] = dev.dpi_stages()
                out["dpi"] = dev.dpi()
            if "polling" in m.has:
                out["polling"] = dev.polling()
            if "idle" in m.has:
                out["idle"], out["low"] = dev.idle(), dev.low_battery()
            if "brightness" in m.has:
                out["brightness"] = dev.brightness()
        except rz.Asleep:
            out["asleep"] = True
        except rz.Unsupported:
            pass
        return out

    def change(self, family: str, key: str, value, shared: bool = None) -> None:
        """Save one setting for a family (key "light" takes a dict merged into its lighting) and put it in."""
        cfg = load_config(self.config)
        if shared is not None:
            cfg["sync"] = bool(shared)
        if key == "light" and cfg.get("sync"):
            cfg["light"] = {**(cfg.get("light") or {}), **value}
        fam = cfg.setdefault("devices", {}).setdefault(family, {})
        if key == "light":
            fam["light"] = {**(fam.get("light") or {}), **value}
        elif key is not None:
            fam[key] = value
        save_config(cfg, self.config)
        what = {"stages": "dpi", "active": "dpi", "polling": "polling", "idle": "idle", "low": "low", "light": "light"}.get(key)
        for node, dev in list(self.devices.items()):
            if what and (dev.model.family == family or (what == "light" and cfg.get("sync"))):
                self.apply(node, (what,))

    def close(self) -> None:
        for d in self.devices.values():
            d.close()
        self.devices.clear()


def demo_manager(config: Path) -> Manager:
    fakes = {"fake-viper": (0x007B, {"battery": 163}), "fake-dock": (0x007E, {}), "fake-dsv2": (0x0290, {"battery": 206, "charging": True})}

    def finder():
        return [rz.Found(pid, rz.MODELS[pid], node, node) for node, (pid, _) in fakes.items()]

    def opener(found):
        return rz.Device(found, rz.Fake(found.pid, **fakes[found.node][1]))
    return Manager(finder, opener, config)


# ---------------------------------------------------------------------------------------------- the service
def status_of(mgr: Manager, batteries: dict) -> dict:
    out = []
    seen = set()
    for node, dev in mgr.devices.items():
        m = dev.model
        if m.family in seen:
            continue
        seen.add(m.family)
        b = batteries.get(node, {})
        out.append({"family": m.family, "name": m.name, "kind": m.kind, "wireless": m.wireless, "battery": b.get("battery", -1),
                    "charging": b.get("charging", False), "asleep": b.get("asleep", False),
                    "low": settings_for(load_config(mgr.config), m).get("low", 15)})
    return {"devices": out, "when": int(time.time())}


def write_status(status: dict, path: Path = None) -> None:
    path = path or RUNTIME
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.new")
        tmp.write_text(json.dumps(status))
        os.replace(tmp, path)
    except OSError:
        pass


def notify(title: str, body: str) -> None:
    try:
        subprocess.run(["notify-send", "--app-name=Devices", "--icon=huginn-devices", title, body], timeout=5,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        pass


def service(mgr: Manager = None, once: bool = False, clock=time.monotonic, sleep=time.sleep, warn=notify) -> None:
    """Every 2 s: devices that came or went; their settings put in (again every 10 s while one sleeps). Every
    minute: batteries, for the top bar, and a warning once a device is low."""
    mgr = mgr or Manager()
    lighting = None
    if not once:
        try:
            import huginn_lighting
            lighting = huginn_lighting.Engine(mgr)
            lighting.start()
        except Exception as e:                                         # noqa: BLE001  (lighting is extra; batteries still matter)
            print(f"huginn-devices: lighting didn't start: {e}", file=sys.stderr, flush=True)
    batteries, warned, last_battery, last_retry = {}, set(), -1e9, -1e9
    while True:
        added, gone = mgr.scan()
        now = clock()
        for node in added:
            mgr.apply(node)
        if mgr.pending and now - last_retry >= 10:
            last_retry = now
            for node in list(mgr.pending):
                mgr.apply(node)
        for node in gone:
            batteries.pop(node, None)
        if added or gone or now - last_battery >= 60:
            last_battery = now
            for node, dev in list(mgr.devices.items()):
                if "battery" not in dev.model.has:
                    continue
                try:
                    pct, charging = dev.battery()
                    batteries[node] = {"battery": pct, "charging": charging, "asleep": False}
                except (rz.Asleep, rz.Unsupported, OSError):
                    batteries[node] = {**batteries.get(node, {}), "asleep": True}
                    continue
                key = dev.model.family
                low = settings_for(load_config(mgr.config), dev.model).get("low", 15)
                if pct <= max(5, low) and not charging and key not in warned:
                    warned.add(key)
                    warn(f"{dev.model.name} is low", f"{pct}% left. Plug it in or put it on its dock.")
                elif charging or pct > max(5, low) + 5:
                    warned.discard(key)
            write_status(status_of(mgr, batteries))
            if lighting:
                lighting.devices_changed()
        if once:
            return
        sleep(2)


# ---------------------------------------------------------------------------------------------- the app
try:
    from PySide6.QtCore import Property, QObject, Signal, Slot
except ImportError:                                                    # (the service runs without Qt)
    QObject = object


if QObject is not object:
    class Devices(QObject):
        """The Devices app's backend. Hardware is spoken to on a worker thread (a wireless mouse takes 60 ms an
        answer); what it reads comes back through _back."""
        changed = Signal()
        said = Signal(str, bool)
        _back = Signal(object)

        def __init__(self, demo: bool = False, config: Path = None):
            super().__init__()
            self._demo = demo
            if demo:
                import tempfile
                config = Path(tempfile.mkdtemp(prefix="huginn-devices-")) / "devices.json"
            self.mgr = demo_manager(config) if demo else Manager(config=config)
            self._list, self._state, self._sel, self._busy = [], {}, "", False
            self._headsets = []
            self._jobs = queue.Queue()
            self._back.connect(lambda fn: fn())
            threading.Thread(target=self._worker, daemon=True).start()
            self.refresh()

        def _worker(self) -> None:
            while True:
                fn = self._jobs.get()
                try:
                    fn()
                except Exception as e:                                 # noqa: BLE001
                    self._back.emit(lambda e=e: self.said.emit(f"The device didn't take that: {e}", True))

        def _run(self, fn) -> None:
            self._jobs.put(fn)

        def _family_nodes(self, family: str) -> list:
            return [n for n, d in self.mgr.devices.items() if d.model.family == family]

        @Slot()
        def refresh(self) -> None:
            def job():
                self.mgr.scan()
                cfg = load_config(self.mgr.config)
                rows, seen = [], set()
                for node, dev in sorted(self.mgr.devices.items(), key=lambda kv: ("mouse", "keyboard", "dock").index(kv[1].model.kind)):
                    m = dev.model
                    if m.family in seen:
                        continue
                    seen.add(m.family)
                    st = self.mgr.read(node)
                    if node in self.mgr.pending and not st.get("asleep"):
                        self.mgr.apply(node)
                    rows.append({"family": m.family, "name": m.name, "kind": m.kind, "wireless": m.wireless, "node": node,
                                 "effects": list(m.effects), "has": sorted(m.has), "dpiMax": m.dpi_max, "keys": [m.rows, m.cols],
                                 "state": st, "settings": settings_for(cfg, m)})
                heads = corsair_headsets() if not self._demo else [{"name": "Corsair Virtuoso Max Wireless", "port": "fake"}]

                def done():
                    self._list, self._headsets = rows, heads
                    if rows and self._sel not in [r["family"] for r in rows] + ["headset", "lighting"]:
                        self._sel = rows[0]["family"]
                    self._sync = bool(cfg.get("sync"))
                    self.changed.emit()
                self._back.emit(done)
            self._run(job)

        def _row(self) -> dict:
            return next((r for r in self._list if r["family"] == self._sel), {})

        devices = Property("QVariantList", lambda self: self._list, notify=changed)
        headsets = Property("QVariantList", lambda self: self._headsets, notify=changed)
        current = Property("QVariantMap", lambda self: self._row(), notify=changed)
        selected = Property(str, lambda self: self._sel, notify=changed)
        sync = Property(bool, lambda self: getattr(self, "_sync", False), notify=changed)
        palette = Property("QVariantList", lambda self: PALETTE, constant=True)
        demo = Property(bool, lambda self: self._demo, constant=True)

        @Slot(str)
        def select(self, family: str) -> None:
            self._sel = family
            self.changed.emit()

        def _set(self, key: str, value, shared=None) -> None:
            fam = self._sel
            row = self._row()
            if not row:
                return
            if key == "light":                                          # the picture changes at once; the device follows
                row["settings"]["light"] = {**row["settings"]["light"], **value}
            elif key is not None:
                row["settings"][key] = value
            if shared is not None:
                self._sync = shared
            self.changed.emit()

            def job():
                self.mgr.change(fam, key, value, shared)
                asleep = [n for n in self._family_nodes(fam) if n in self.mgr.pending]
                if asleep:
                    self._back.emit(lambda: self.said.emit("It's asleep: the change goes in when it wakes.", False))
            self._run(job)

        # ---------------- performance
        @Slot(int, int)
        def setStage(self, index: int, dpi: int) -> None:
            st = [list(s) for s in self._row().get("settings", {}).get("stages", [])]
            if 0 <= index < len(st):
                dpi = max(100, min(self._row().get("dpiMax") or 45000, int(round(dpi / 50) * 50)))
                st[index] = [dpi, dpi]
                self._set("stages", st)

        @Slot()
        def addStage(self) -> None:
            st = [list(s) for s in self._row().get("settings", {}).get("stages", [])]
            if len(st) < 5:
                st.append([min((st[-1][0] * 2) if st else 800, self._row().get("dpiMax") or 45000)] * 2)
                self._set("stages", st)

        @Slot(int)
        def removeStage(self, index: int) -> None:
            s = self._row().get("settings", {})
            st = [list(x) for x in s.get("stages", [])]
            if len(st) > 1 and 0 <= index < len(st):
                st.pop(index)
                active = min(s.get("active", 1), len(st))
                self._set("stages", st)
                self._set("active", active)

        @Slot(int)
        def setActive(self, stage: int) -> None:
            self._set("active", int(stage))

        @Slot(int)
        def setPolling(self, hz: int) -> None:
            self._set("polling", int(hz))

        @Slot(int)
        def setIdle(self, seconds: int) -> None:
            self._set("idle", int(seconds))

        @Slot(int)
        def setLow(self, percent: int) -> None:
            self._set("low", int(percent))

        # ---------------- lighting
        @Slot(str)
        def setEffect(self, name: str) -> None:
            self._set("light", {"effect": name})

        @Slot(int, str)
        def setColour(self, index: int, colour: str) -> None:
            cols = list(self._row().get("settings", {}).get("light", {}).get("colours", []))
            while len(cols) <= index:
                cols.append(PALETTE[len(cols) % len(PALETTE)])
            cols[index] = colour
            self._set("light", {"colours": cols[:2]})

        @Slot(int)
        def setColours(self, count: int) -> None:
            cols = list(self._row().get("settings", {}).get("light", {}).get("colours", []))[:max(0, count)]
            while len(cols) < count:
                cols.append(PALETTE[len(cols) % len(PALETTE)])
            self._set("light", {"colours": cols})

        @Slot(int)
        def setSpeed(self, speed: int) -> None:
            self._set("light", {"speed": int(speed)})

        @Slot(int)
        def setBrightness(self, percent: int) -> None:
            self._set("light", {"brightness": int(percent)})

        @Slot(bool)
        def setSync(self, on: bool) -> None:
            light = self._row().get("settings", {}).get("light", {})
            self._set("light", dict(light), shared=bool(on))

        # ---------------- game lighting (huginn_lighting.py, in the service)
        def _games(self) -> list:
            if getattr(self, "_game_list", None) is None:
                try:
                    import huginn_games
                    found = []
                    for root in huginn_games.steam_roots():
                        found += huginn_games.steam_games(root)
                    self._game_list = sorted({g["id"]: g for g in found}.values(), key=lambda g: g["name"].lower())
                except Exception:                                      # noqa: BLE001
                    self._game_list = []
                if self._demo:
                    self._game_list = [{"id": "steam:730", "appid": "730", "name": "Counter-Strike 2", "folder": ""},
                                       {"id": "steam:570", "appid": "570", "name": "Dota 2", "folder": ""},
                                       {"id": "steam:1086940", "appid": "1086940", "name": "Baldur's Gate 3", "folder": ""}]
            return self._game_list

        def _lighting(self) -> dict:
            import huginn_lighting as hl
            lt = hl.lighting_config(load_config(self.mgr.config))
            games = []
            for g in self._games():
                own = lt["games"].get(g["id"]) or {}
                games.append({"id": g["id"], "name": g["name"], "mode": own.get("mode", ""), "keys": own.get("keys", hl.DEFAULT_SET.get(g.get("appid", ""), "wasd")),
                              "events": g.get("appid", "") in hl.GSI_GAMES})
            return {**{k: lt[k] for k in ("mode", "chroma", "gsi", "base", "pick")}, "games": games}

        lighting = Property("QVariantMap", lambda self: self._lighting(), notify=changed)

        def _lt_change(self, fn) -> None:
            cfg = load_config(self.mgr.config)
            fn(cfg.setdefault("lighting", {}))
            save_config(cfg, self.mgr.config)
            self.changed.emit()

        @Slot(str, str)
        def setLightingMode(self, game: str, mode: str) -> None:
            """game "" is the desktop; a game's mode "" follows the desktop's."""
            import huginn_lighting as hl
            if mode not in hl.MODES and not (game and mode == ""):
                return

            def fn(lt):
                if not game:
                    lt["mode"] = mode
                else:
                    g = lt.setdefault("games", {}).setdefault(game, {})
                    if mode:
                        g["mode"] = mode
                    else:
                        g.pop("mode", None)
            self._lt_change(fn)

        @Slot(str, str)
        def setGameKeys(self, game: str, keys: str) -> None:
            import huginn_lighting as hl
            if keys in hl.KEY_SETS:
                self._lt_change(lambda lt: lt.setdefault("games", {}).setdefault(game, {}).__setitem__("keys", keys))

        @Slot(str, str)
        def setKeyColour(self, which: str, colour: str) -> None:
            if which in ("base", "pick"):
                self._lt_change(lambda lt: lt.__setitem__(which, colour))

        @Slot(bool)
        def setChroma(self, on: bool) -> None:
            self._lt_change(lambda lt: lt.__setitem__("chroma", bool(on)))

        @Slot(bool)
        def setGameEvents(self, on: bool) -> None:
            """Counter-Strike 2 and Dota 2 send their game state to Huginn: a small file in each game's own cfg folder,
            taken out again when this is turned off."""
            import huginn_lighting as hl
            places = hl.gsi_places(self._games())
            done = []
            for kind, path in places.items():
                try:
                    if on:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_text(hl.gsi_config(kind))
                    else:
                        path.unlink(missing_ok=True)
                    done.append({"cs2": "Counter-Strike 2", "dota2": "Dota 2"}[kind])
                except OSError:
                    pass
            self._lt_change(lambda lt: lt.__setitem__("gsi", bool(on)))
            if on:
                self.said.emit(("Set up for " + " and ".join(done) + ": it starts with the next match.") if done
                               else "Counter-Strike 2 or Dota 2 isn't installed here yet: turn this on again once one is.", not done)

        def leaving(self) -> None:
            self.mgr.close()


def main(argv) -> int:
    if argv[1:2] == ["service"]:
        import fcntl
        RUNTIME.parent.mkdir(parents=True, exist_ok=True)
        lock = open(RUNTIME.parent / "devices.lock", "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)            # one copy a session: another is already at it
        except OSError:
            return 0
        service()
        return 0
    if argv[1:2] == ["list"]:
        mgr = Manager()
        mgr.scan()
        for node, dev in mgr.devices.items():
            print(node, dev.model.name, "wireless" if dev.model.wireless else "cable", mgr.read(node))
        return 0
    print("usage: huginn_devices.py service | list", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
