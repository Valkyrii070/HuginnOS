#!/usr/bin/env python3
"""Messages as one inbox (asked for in testing on the PC, 2026-11-29: "different from Matrix"): each chat says which
service it's on (from its bridge's state, else its people's addresses), the strip shows all of them or one service,
Services lists what can be connected and what is, and connecting one opens a chat with that service's bridge on your
server. Then the window (demo). Usage: messages_services_test.py <kit root>  (not as root; no server is reached)"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

KIT = Path(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ".").resolve()
WINDOW = "--window" in sys.argv
if os.geteuid() == 0:
    sys.exit("not as root")
home = tempfile.mkdtemp(prefix="messages-svc-")
os.environ.update(HOME=home, XDG_DATA_HOME=home + "/d", XDG_CONFIG_HOME=home + "/c", QT_QPA_PLATFORM=os.environ.get("QT_QPA_PLATFORM", "offscreen"))
sys.path[:0] = [str(KIT / "apps"), str(KIT / "shell")]
from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

if not WINDOW:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])

passed = failed = 0


def ok(what, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print("ok  ", what)
    else:
        failed += 1
        print("FAIL", what, extra)


def settle(ms=200):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def model_checks():
    import huginn_messages as hm
    me = "@astrid:huginn.example"
    ok("a chat's service from its people: Telegram's, Signal's, WhatsApp's, Discord's", [hm.network_of([me, u], "", me) for u in (
        "@telegram_123:huginn.example", "@signal_5f1c:huginn.example", "@whatsapp_4790:huginn.example", "@discord_8812:huginn.example")]
       == ["telegram", "signal", "whatsapp", "discord"])
    ok("…from its bridge's own word first (and Facebook's is Messenger)", hm.network_of([me, "@ingrid:matrix.org"], "facebook", me) == "messenger"
       and hm.network_of([me, "@telegram_1:x"], "signal", me) == "signal")
    ok("…and plain Matrix otherwise (a name like a bridge's on someone else isn't one)", hm.network_of([me, "@ingrid:matrix.org", "@telegramfan:matrix.org"], "", me) == "matrix")

    m = hm.Messages(demo=True)
    nets = {n["id"]: n for n in m.networks}
    ok("the demo's chats: on Matrix, Telegram, Signal and Discord", set(nets) == {"matrix", "telegram", "signal", "discord"} and nets["telegram"]["unread"] == 1, m.networks)
    m.showOnly("telegram")
    ok("one service at a time", [r["name"] for r in m.rooms] == ["Magnus"] and m.only == "telegram")
    m.showOnly("nonsense")
    ok("…or all of them", len(m.rooms) == 5 and m.only == "")
    svc = {s["id"]: s for s in m.services}
    ok("Services: each that can join, and which have", "matrix" not in svc and svc["telegram"]["connected"] and not svc["whatsapp"]["connected"]
       and "Linked devices" in svc["whatsapp"]["note"] and "rules" in svc["discord"]["note"])
    said = []
    m.said.connect(lambda t, bad: said.append(t))
    ok("connecting: the usual bridge on your own server", m.connectService("whatsapp", "") == "" and "@whatsappbot:huginn.example" in said[-1], said)
    ok("…or one you name; nonsense refused", m.connectService("whatsapp", "@wa:bridges.example") == "" and "@wa:bridges.example" in said[-1]
       and m.connectService("whatsapp", "not an address") != "" and m.connectService("carrier-pigeon", "") != "")

    class Room:
        room_id = "!x"

    class Ev:
        type = "m.bridge"
        source = {"content": {"protocol": {"id": "Telegram", "displayname": "Telegram"}}}
    asyncio.run(m._on_unknown(Room(), Ev()))
    ok("a room's m.bridge state is heard", m._bridges.get("!x") == "telegram")


# ---------------------------------------------------------------- the window (demo)
import huginn_app as ha  # noqa: E402
from PySide6.QtQml import QQmlExpression, qmlContext  # noqa: E402


def items(item):
    for k in item.childItems():
        yield k
        yield from items(k)


def checks(engine):
    root = engine.rootObjects()[0]
    ctx = qmlContext(root)

    def ev(code):
        x = QQmlExpression(ctx, root, code)
        v = x.evaluate()
        if x.hasError():
            raise RuntimeError(f"{code}: {x.error().toString()}")
        return v[0] if isinstance(v, tuple) else v

    def find(name):
        return next((k for k in items(root.contentItem()) if k.objectName() == name), None)
    settle(500)
    ok("the window: the services along the top", find("filters").property("visible") and find("only-telegram") is not None and find("only-discord") is not None)
    badge = find("net-!r3")
    ok("…a Telegram chat's face says Telegram", badge is not None and badge.property("visible") and find("net-!r1").property("visible") is False)
    ev("Backend.showOnly('signal')")
    settle(150)
    ok("…one service: the strip shows its chats", find("strip").property("count") == 1)
    ev("Backend.showOnly('')")
    ev("Backend.open('!r3')")
    settle(150)
    ok("the Services button is there", find("servicesBtn") is not None)
    ok("…the chat says where it is", json.loads(ev("JSON.stringify(Backend.current.networkName)")) == "Telegram")
    ev("sheet = { kind: 'services' }")
    settle(150)
    ok("Services: the sheet lists them, with Connect", find("services").property("visible") and find("connect-whatsapp") is not None)
    ok("no QML complaints", not heard, heard[:4])
    QGuiApplication.instance().quit()


def run(engine):
    try:
        checks(engine)
    except Exception as err:                                       # noqa: BLE001
        import traceback
        traceback.print_exc()
        ok("the window checks ran through", False, repr(err))
        QGuiApplication.instance().quit()


heard = []


class Engine(ha.QQmlApplicationEngine):
    def load(self, *a):
        self.warnings.connect(lambda ws: heard.extend(w.toString() for w in ws if "propagateSize" not in w.toString()))
        super().load(*a)
        QTimer.singleShot(900, lambda: run(self))


if not WINDOW:
    model_checks()
    import subprocess
    out = subprocess.run([sys.executable, __file__, str(KIT), "--window"], capture_output=True, text=True, timeout=240).stdout
    print(out.rsplit("\n", 2)[0] if out.strip() else "FAIL the window checks didn't run")
    last = out.strip().splitlines()[-1] if out.strip() else "0 passed, 1 failed"
    w_ok, w_bad = int(last.split()[0]), int(last.split()[2])
    passed, failed = passed + w_ok, failed + w_bad
    print(f"{passed} passed, {failed} failed")
    sys.exit(1 if failed or passed < 16 else 0)
ha.QQmlApplicationEngine = Engine
sys.argv = ["huginn_app.py", "messages", "--demo", "--shot", os.path.join(home, "shot.png")]
os.environ["HUGINN_SHOT_DELAY"] = "600000"
try:
    ha.main()
except SystemExit:
    pass
print(f"{passed} passed, {failed} failed")
