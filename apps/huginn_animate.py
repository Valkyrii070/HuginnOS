"""Animate: 2D animation, frame by frame and tweened, the way Adobe's Animate (Flash) works. A stage of a set size; layers
down the timeline, each a row of frames; keyframes hold drawings (vector shapes: brush strokes, rectangles, ellipses,
lines, text), and a keyframe can tween to the next one (each shape found in both moves, turns, grows, fades and
changes colour between them, with easing). Onion skin shows the frames around this one; Enter plays. Exports make
video (MP4, WebM), GIFs and PNG frames, drawn the same way as the stage.

The file is plain JSON (.hanim, "huginn-animate-1"):
    {"format", "w", "h", "fps", "bg", "length",
     "layers": [{"id", "name", "visible", "locked", "keys": [{"frame", "tween": ""|"motion", "ease": "linear"|"in"|"out"|"inout",
                                                             "shapes": [shape…]}]}]}
A shape: {"id", "kind": "path"|"rect"|"ellipse"|"line"|"text", "x", "y" (where its middle is), "rot" (degrees), "sx", "sy",
          "opacity", "fill", "stroke" ("#RRGGBB" or ""), "sw" (stroke width), and its own: "w", "h" (rect, ellipse),
          "pts" (path: points around its middle), "dx", "dy" (line: end minus start), "text", "size" (text)}.
A keyframe lasts until the next one in its layer (or the end). Editing on a frame that isn't a keyframe makes one
there first, from what the frame shows (so moving something there sets up a tween)."""
import copy
import json
import math
import shutil
import subprocess
import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, QPointF, QRectF, QStandardPaths, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen, QTransform
from PySide6.QtQuick import QQuickPaintedItem

FORMAT = "huginn-animate-1"
EASES = ("linear", "in", "out", "inout")
KINDS = ("path", "rect", "ellipse", "line", "text")
TOOLS = {"select": "V", "brush": "B", "rect": "R", "ellipse": "O", "line": "N", "text": "T", "eraser": "E"}


def new_doc(w: int = 1920, h: int = 1080, fps: int = 24) -> dict:
    return {"format": FORMAT, "w": w, "h": h, "fps": fps, "bg": "#FFFFFF", "length": fps * 2,
            "layers": [{"id": "L1", "name": "Layer 1", "visible": True, "locked": False, "keys": [{"frame": 0, "tween": "", "ease": "linear", "shapes": []}]}]}


def clean(doc: dict) -> dict:
    """A document as read from a file, made safe to use: sizes and numbers in range, keys in order."""
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise ValueError("That isn't an Animate file.")
    out = {"format": FORMAT, "w": int(min(8192, max(16, doc.get("w", 1920)))), "h": int(min(8192, max(16, doc.get("h", 1080)))),
           "fps": int(min(120, max(1, doc.get("fps", 24)))), "bg": str(doc.get("bg") or "#FFFFFF"), "length": int(min(100000, max(1, doc.get("length", 48)))),
           "layers": []}
    for n, layer in enumerate(doc.get("layers") or []):
        keys = []
        for k in sorted(layer.get("keys") or [], key=lambda k: int(k.get("frame", 0))):
            if keys and int(k.get("frame", 0)) == keys[-1]["frame"]:
                continue
            keys.append({"frame": max(0, int(k.get("frame", 0))), "tween": "motion" if k.get("tween") == "motion" else "",
                         "ease": k.get("ease") if k.get("ease") in EASES else "linear",
                         "shapes": [s for s in (k.get("shapes") or []) if isinstance(s, dict) and s.get("kind") in KINDS]})
        if not keys or keys[0]["frame"] != 0:
            keys.insert(0, {"frame": 0, "tween": "", "ease": "linear", "shapes": []})
        out["layers"].append({"id": str(layer.get("id") or f"L{n + 1}"), "name": str(layer.get("name") or f"Layer {n + 1}"),
                              "visible": layer.get("visible", True) is not False, "locked": bool(layer.get("locked")), "keys": keys})
    if not out["layers"]:
        out["layers"] = new_doc()["layers"]
    out["length"] = max(out["length"], max(k["frame"] + 1 for la in out["layers"] for k in la["keys"]))
    return out


# ---------------------------------------------------------------------------------------------- what a frame shows
def key_at(layer: dict, frame: int):
    """The keyframe showing at a frame, and the one after it (or None)."""
    keys = layer["keys"]
    at = 0
    for i, k in enumerate(keys):
        if k["frame"] <= frame:
            at = i
        else:
            break
    return keys[at], (keys[at + 1] if at + 1 < len(keys) else None)


def ease(t: float, how: str) -> float:
    t = max(0.0, min(1.0, t))
    if how == "in":
        return t * t
    if how == "out":
        return 1 - (1 - t) * (1 - t)
    if how == "inout":
        return 2 * t * t if t < 0.5 else 1 - 2 * (1 - t) * (1 - t)
    return t


def _mix_colour(a: str, b: str, t: float) -> str:
    if not a or not b:
        return a if t < 0.5 else b
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t), round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t)).name()


def _mix(a: dict, b: dict, t: float) -> dict:
    out = dict(a)
    for k in ("x", "y", "sx", "sy", "opacity", "sw", "w", "h", "dx", "dy", "size"):
        if isinstance(a.get(k), (int, float)) and isinstance(b.get(k), (int, float)):
            out[k] = a[k] + (b[k] - a[k]) * t
    if isinstance(a.get("rot"), (int, float)) and isinstance(b.get("rot"), (int, float)):
        out["rot"] = a["rot"] + (b["rot"] - a["rot"]) * t                # (as set: 0 → 360 is a whole turn)
    for k in ("fill", "stroke"):
        out[k] = _mix_colour(a.get(k, ""), b.get(k, ""), t)
    pa, pb = a.get("pts"), b.get("pts")
    if pa and pb and len(pa) == len(pb):
        out["pts"] = [[p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t] for p, q in zip(pa, pb)]
    return out


def shapes_at(layer: dict, frame: int) -> list:
    """What a layer shows at a frame: its keyframe's shapes, tweened toward the next keyframe's where it tweens."""
    k, nxt = key_at(layer, frame)
    if k["tween"] != "motion" or nxt is None or frame <= k["frame"]:
        return k["shapes"]
    t = ease((frame - k["frame"]) / max(1, nxt["frame"] - k["frame"]), k.get("ease", "linear"))
    later = {s["id"]: s for s in nxt["shapes"]}
    return [_mix(s, later[s["id"]], t) if s["id"] in later and later[s["id"]]["kind"] == s["kind"] else s for s in k["shapes"]]


def shape_path(s: dict) -> QPainterPath:
    """A shape's outline in its own space (around its middle)."""
    p = QPainterPath()
    kind = s["kind"]
    if kind == "rect":
        w, h = s.get("w", 0), s.get("h", 0)
        p.addRect(QRectF(-w / 2, -h / 2, w, h))
    elif kind == "ellipse":
        w, h = s.get("w", 0), s.get("h", 0)
        p.addEllipse(QRectF(-w / 2, -h / 2, w, h))
    elif kind == "line":
        dx, dy = s.get("dx", 0), s.get("dy", 0)
        p.moveTo(-dx / 2, -dy / 2)
        p.lineTo(dx / 2, dy / 2)
    elif kind == "path":
        pts = s.get("pts") or []
        if pts:
            p.moveTo(*pts[0])
            if len(pts) == 1:
                p.lineTo(pts[0][0] + 0.01, pts[0][1])
            for i in range(1, len(pts) - 1):                        # smoothed: through the middles of the points
                mx, my = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
                p.quadTo(pts[i][0], pts[i][1], mx, my)
            if len(pts) > 1:
                p.lineTo(*pts[-1])
            if s.get("closed"):
                p.closeSubpath()
    elif kind == "text":
        f = QFont("Inter")
        f.setPixelSize(max(1, int(s.get("size", 64))))
        p.addText(0, 0, f, s.get("text", ""))
        r = p.boundingRect()
        p.translate(-r.center().x(), -r.center().y())
    return p


def shape_matrix(s: dict) -> QTransform:
    t = QTransform()
    t.translate(s.get("x", 0), s.get("y", 0))
    t.rotate(s.get("rot", 0))
    t.scale(s.get("sx", 1) or 1e-6, s.get("sy", 1) or 1e-6)
    return t


def draw_shape(p: QPainter, s: dict, tint: QColor = None, alpha: float = 1.0) -> None:
    p.save()
    p.setTransform(shape_matrix(s), True)
    p.setOpacity(p.opacity() * max(0.0, min(1.0, s.get("opacity", 1))) * alpha)
    path = shape_path(s)
    fill, stroke = s.get("fill", ""), s.get("stroke", "")
    if tint is not None:
        fill, stroke = (tint.name() if fill else ""), (tint.name() if stroke else "")
    if s["kind"] == "text":
        fill, stroke = fill or stroke or "#000000", ""
    if fill and s["kind"] not in ("line",):
        p.fillPath(path, QColor(fill))
    if stroke and s.get("sw", 0) > 0:
        pen = QPen(QColor(stroke), s.get("sw", 4))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCosmetic(False)
        p.strokePath(path, pen)
    p.restore()


def render(doc: dict, frame: int, p: QPainter, bg: bool = True) -> None:
    """A frame as it will be seen, into a painter set up in stage units."""
    if bg:
        p.fillRect(QRectF(0, 0, doc["w"], doc["h"]), QColor(doc.get("bg") or "#FFFFFF"))
    for layer in reversed(doc["layers"]):                           # the first layer is on top, as in a timeline
        if layer.get("visible", True):
            for s in shapes_at(layer, frame):
                draw_shape(p, s)


def frame_image(doc: dict, frame: int, scale: float = 1.0) -> QImage:
    img = QImage(max(1, round(doc["w"] * scale)), max(1, round(doc["h"] * scale)), QImage.Format.Format_RGBA8888)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    p.scale(scale, scale)
    render(doc, frame, p)
    p.end()
    return img


def hit(s: dict, x: float, y: float, slack: float = 6) -> bool:
    """Whether a point (stage units) is on a shape: inside a filled one, or near its line."""
    inv, ok = shape_matrix(s).inverted()
    if not ok:
        return False
    lp = inv.map(QPointF(x, y))
    path = shape_path(s)
    if (s.get("fill") or s["kind"] == "text") and s["kind"] != "line" and path.contains(lp):
        return True
    stroker = QPainterPathStroker()
    scale = max(1e-6, (abs(s.get("sx", 1)) + abs(s.get("sy", 1))) / 2)
    stroker.setWidth(max(s.get("sw", 2), 2) + 2 * slack / scale)
    return stroker.createStroke(path).contains(lp)


def bounds(s: dict) -> QRectF:
    path = shape_path(s)
    if s.get("stroke") and s.get("sw", 0) > 0:
        stroker = QPainterPathStroker()
        stroker.setWidth(s["sw"])
        path = path.united(stroker.createStroke(path))
    return shape_matrix(s).map(path).boundingRect()


def centred(pts: list):
    """A stroke's points around their middle, and where that middle is."""
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return [[round(q[0] - cx, 2), round(q[1] - cy, 2)] for q in pts], cx, cy


def thin(pts: list, step: float = 2.5) -> list:
    """Fewer points along a hand-drawn stroke: no two closer than `step`."""
    out = []
    for q in pts:
        if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) >= step:
            out.append(q)
    if pts and out[-1] != pts[-1]:
        out.append(pts[-1])
    return out


# ---------------------------------------------------------------------------------------------- the app
class Animate(QObject):
    changed = Signal()                                    # the document, the frame, the choice
    painted = Signal()                                    # the stage needs drawing again
    said = Signal(str, bool)

    def __init__(self, demo: bool = False, target: str = ""):
        super().__init__()
        self._demo = demo
        self._doc = new_doc()
        self._path = None
        self._dirty = False
        self._frame, self._layer = 0, 0
        self._tool = "brush"
        self._fill, self._stroke, self._sw = "#43D9B8", "#1B1F24", 6.0
        self._sel = []
        self._onion = False
        self._loop = True
        self._undo, self._redo = [], []
        self._next = 1
        self._play = QTimer(self)
        self._play.timeout.connect(self._tick)
        self._autosave = QTimer(self, singleShot=True, interval=4000)      # saved as you go, a moment after each change
        self._autosave.timeout.connect(self.save)
        self._export = None                                # (kind, fraction) while exporting
        self._exportStep.connect(self._export_step)
        self._exported.connect(self._export_done)
        if demo:
            self._doc = demo_doc()
            self._next = 100
        elif target and Path(target).is_file():
            self.open(target)

    # ------------------------------------------------------------------ what the window reads
    doc = property(lambda self: self._doc)
    frame = Property(int, lambda self: self._frame, notify=changed)
    length = Property(int, lambda self: self._doc["length"], notify=changed)
    fps = Property(int, lambda self: self._doc["fps"], notify=changed)
    stageW = Property(int, lambda self: self._doc["w"], notify=changed)
    stageH = Property(int, lambda self: self._doc["h"], notify=changed)
    background = Property(str, lambda self: self._doc["bg"], notify=changed)
    layer = Property(int, lambda self: self._layer, notify=changed)
    tool = Property(str, lambda self: self._tool, notify=changed)
    fill = Property(str, lambda self: self._fill, notify=changed)
    stroke = Property(str, lambda self: self._stroke, notify=changed)
    strokeWidth = Property(float, lambda self: self._sw, notify=changed)
    onion = Property(bool, lambda self: self._onion, notify=changed)
    loop = Property(bool, lambda self: self._loop, notify=changed)
    playing = Property(bool, lambda self: self._play.isActive(), notify=changed)
    selection = Property("QVariantList", lambda self: list(self._sel), notify=changed)
    canUndo = Property(bool, lambda self: bool(self._undo), notify=changed)
    canRedo = Property(bool, lambda self: bool(self._redo), notify=changed)
    title = Property(str, lambda self: (self._path.stem if self._path else "Untitled Animation"), notify=changed)
    exporting = Property(float, lambda self: self._export[1] if self._export else -1.0, notify=changed)
    toolKeys = Property("QVariantMap", lambda self: dict(TOOLS), constant=True)

    def _layers_view(self) -> list:
        out = []
        for i, la in enumerate(self._doc["layers"]):
            keys = []
            for n, k in enumerate(la["keys"]):
                end = la["keys"][n + 1]["frame"] - 1 if n + 1 < len(la["keys"]) else self._doc["length"] - 1
                keys.append({"frame": k["frame"], "end": max(k["frame"], end), "empty": not k["shapes"], "tween": k["tween"] == "motion" and n + 1 < len(la["keys"]),
                             "ease": k.get("ease", "linear")})
            out.append({"id": la["id"], "name": la["name"], "visible": la["visible"], "locked": la["locked"], "keys": keys, "current": i == self._layer})
        return out
    layers = Property("QVariantList", _layers_view, notify=changed)

    def _here(self) -> dict:
        """The keyframe at this frame in this layer, if there is one there; what the timeline's menu acts on."""
        la = self._doc["layers"][self._layer]
        k, nxt = key_at(la, self._frame)
        return {"isKey": k["frame"] == self._frame, "keyFrame": k["frame"], "tween": k["tween"] == "motion", "ease": k.get("ease", "linear"),
                "canTween": nxt is not None, "first": k["frame"] == 0}
    here = Property("QVariantMap", _here, notify=changed)

    # ------------------------------------------------------------------ undo, and every change
    def _keep(self) -> None:
        self._undo.append(json.dumps(self._doc))
        del self._undo[:-200]
        self._redo.clear()

    def _done(self, repaint: bool = True) -> None:
        self._dirty = True
        self._autosave.start()
        self.changed.emit()
        if repaint:
            self.painted.emit()

    @Slot()
    def undo(self) -> None:
        if self._undo:
            self._redo.append(json.dumps(self._doc))
            self._doc = json.loads(self._undo.pop())
            self._layer = min(self._layer, len(self._doc["layers"]) - 1)
            self._sel = []
            self._done()

    @Slot()
    def redo(self) -> None:
        if self._redo:
            self._undo.append(json.dumps(self._doc))
            self._doc = json.loads(self._redo.pop())
            self._layer = min(self._layer, len(self._doc["layers"]) - 1)
            self._sel = []
            self._done()

    def _sid(self) -> str:
        self._next += 1
        return f"s{self._next}"

    # ------------------------------------------------------------------ moving through time
    @Slot(int)
    def goTo(self, frame: int) -> None:
        frame = max(0, min(self._doc["length"] - 1, int(frame)))
        if frame != self._frame:
            self._frame = frame
            self._sel = [i for i in self._sel if any(s["id"] == i for s in self._shapes_here())]
            self.changed.emit()
            self.painted.emit()

    @Slot(int)
    def pickLayer(self, i: int) -> None:
        if 0 <= i < len(self._doc["layers"]) and i != self._layer:
            self._layer, self._sel = i, []
            self.changed.emit()
            self.painted.emit()

    @Slot()
    def togglePlay(self) -> None:
        if self._play.isActive():
            self._play.stop()
        else:
            if self._frame >= self._doc["length"] - 1:
                self._frame = 0
            self._sel = []
            self._play.start(max(5, round(1000 / self._doc["fps"])))
        self.changed.emit()
        self.painted.emit()

    def _tick(self) -> None:
        if self._frame + 1 >= self._doc["length"]:
            if not self._loop:
                self._play.stop()
                self.changed.emit()
                return
            self._frame = 0
        else:
            self._frame += 1
        self.changed.emit()
        self.painted.emit()

    @Slot(bool)
    def setLoop(self, on: bool) -> None:
        self._loop = bool(on)
        self.changed.emit()

    @Slot(bool)
    def setOnion(self, on: bool) -> None:
        self._onion = bool(on)
        self.changed.emit()
        self.painted.emit()

    # ------------------------------------------------------------------ keyframes and frames
    def _key_here(self, make: bool = True):
        """This layer's keyframe at this frame; with make, one is made from what the frame shows when there isn't."""
        la = self._doc["layers"][self._layer]
        k, _ = key_at(la, self._frame)
        if k["frame"] == self._frame:
            return k
        if not make:
            return None
        new = {"frame": self._frame, "tween": k["tween"], "ease": k.get("ease", "linear"), "shapes": copy.deepcopy(shapes_at(la, self._frame))}
        la["keys"].append(new)
        la["keys"].sort(key=lambda x: x["frame"])
        return new

    def _shapes_here(self) -> list:
        return shapes_at(self._doc["layers"][self._layer], self._frame)

    @Slot()
    def insertKeyframe(self) -> None:
        """F6: a keyframe here, holding what the frame shows."""
        if self._key_here(make=False) is None:
            self._keep()
            self._key_here()
            self._fit_length()
            self._done()

    @Slot()
    def insertBlankKeyframe(self) -> None:
        """F7: an empty keyframe here."""
        la = self._doc["layers"][self._layer]
        k = self._key_here(make=False)
        self._keep()
        if k is None:
            la["keys"].append({"frame": self._frame, "tween": "", "ease": "linear", "shapes": []})
            la["keys"].sort(key=lambda x: x["frame"])
        else:
            k["shapes"] = []
        self._sel = []
        self._fit_length()
        self._done()

    @Slot()
    def insertFrame(self) -> None:
        """F5: one more frame here in this layer (what comes after moves along); the animation grows if it must."""
        self._keep()
        la = self._doc["layers"][self._layer]
        for k in la["keys"]:
            if k["frame"] > self._frame:
                k["frame"] += 1
        self._doc["length"] = max(self._doc["length"], max(k["frame"] for k in la["keys"]) + 1, self._frame + 2)
        self._done()

    @Slot()
    def removeFrame(self) -> None:
        """Shift+F5: this frame out of this layer (a keyframe on it goes, unless it's the first)."""
        la = self._doc["layers"][self._layer]
        self._keep()
        la["keys"] = [k for k in la["keys"] if k["frame"] != self._frame or k["frame"] == 0]
        for k in la["keys"]:
            if k["frame"] > self._frame:
                k["frame"] -= 1
        self._done()

    @Slot()
    def clearKeyframe(self) -> None:
        """This keyframe goes (the one before carries on over its frames); the first one is emptied instead."""
        la = self._doc["layers"][self._layer]
        k = self._key_here(make=False)
        if k is None:
            return
        self._keep()
        if k["frame"] == 0:
            k["shapes"] = []
        else:
            la["keys"].remove(k)
        self._sel = []
        self._done()

    @Slot(bool)
    def setTween(self, on: bool) -> None:
        """A motion tween from this frame's keyframe to the next: what's in both moves between them."""
        k, nxt = key_at(self._doc["layers"][self._layer], self._frame)
        if on and nxt is None:
            self.said.emit("A tween needs a keyframe after this one: go further along, change something there (or press F6), then come back.", True)
            return
        self._keep()
        k["tween"] = "motion" if on else ""
        self._done()

    @Slot(str)
    def setEase(self, how: str) -> None:
        if how in EASES:
            k, _ = key_at(self._doc["layers"][self._layer], self._frame)
            self._keep()
            k["ease"] = how
            self._done()

    @Slot(int)
    def setLength(self, n: int) -> None:
        last = max(k["frame"] for la in self._doc["layers"] for k in la["keys"])
        n = max(last + 1, min(100000, int(n)))
        if n != self._doc["length"]:
            self._keep()
            self._doc["length"] = n
            self._frame = min(self._frame, n - 1)
            self._done()

    @Slot(int)
    def setFps(self, fps: int) -> None:
        fps = max(1, min(120, int(fps)))
        if fps != self._doc["fps"]:
            self._keep()
            self._doc["fps"] = fps
            if self._play.isActive():
                self._play.setInterval(max(5, round(1000 / fps)))
            self._done(False)

    @Slot(str)
    def setBackground(self, colour: str) -> None:
        if QColor(colour).isValid():
            self._keep()
            self._doc["bg"] = QColor(colour).name()
            self._done()

    def _fit_length(self) -> None:
        self._doc["length"] = max(self._doc["length"], self._frame + 1)

    # ------------------------------------------------------------------ layers
    @Slot()
    def addLayer(self) -> None:
        self._keep()
        n = 1 + max([int(la["id"][1:]) for la in self._doc["layers"] if la["id"][1:].isdigit()] + [0])
        self._doc["layers"].insert(self._layer, {"id": f"L{n}", "name": f"Layer {n}", "visible": True, "locked": False,
                                                 "keys": [{"frame": 0, "tween": "", "ease": "linear", "shapes": []}]})
        self._sel = []
        self._done()

    @Slot()
    def deleteLayer(self) -> None:
        if len(self._doc["layers"]) > 1:
            self._keep()
            del self._doc["layers"][self._layer]
            self._layer = min(self._layer, len(self._doc["layers"]) - 1)
            self._sel = []
            self._done()

    @Slot()
    def duplicateLayer(self) -> None:
        self._keep()
        la = copy.deepcopy(self._doc["layers"][self._layer])
        n = 1 + max([int(x["id"][1:]) for x in self._doc["layers"] if x["id"][1:].isdigit()] + [0])
        la["id"], la["name"] = f"L{n}", la["name"] + " copy"
        mapping = {}
        for k in la["keys"]:
            for s in k["shapes"]:
                s["id"] = mapping.setdefault(s["id"], self._sid())
        self._doc["layers"].insert(self._layer, la)
        self._done()

    @Slot(int, int)
    def moveLayer(self, i: int, to: int) -> None:
        L = self._doc["layers"]
        if 0 <= i < len(L) and 0 <= to < len(L) and i != to:
            self._keep()
            L.insert(to, L.pop(i))
            self._layer = to
            self._done()

    @Slot(int, str, "QVariant")
    def setLayer(self, i: int, key: str, value) -> None:
        if 0 <= i < len(self._doc["layers"]) and key in ("name", "visible", "locked"):
            self._keep()
            la = self._doc["layers"][i]
            la[key] = str(value)[:80] if key == "name" else bool(value)
            if key in ("visible", "locked") and i == self._layer:
                self._sel = []
            self._done()

    # ------------------------------------------------------------------ tools and colours
    @Slot(str)
    def setTool(self, tool: str) -> None:
        if tool in TOOLS:
            self._tool = tool
            if tool != "select":
                self._sel = []
            self.changed.emit()
            self.painted.emit()

    @Slot(str, str)
    def setColour(self, which: str, colour: str) -> None:
        """Fill or stroke: for what's drawn next, and what's chosen ("" for none)."""
        if colour and not QColor(colour).isValid():
            return
        colour = QColor(colour).name() if colour else ""
        if which == "fill":
            self._fill = colour
        elif which == "stroke":
            self._stroke = colour
        else:
            return
        if self._sel:
            self._edit(lambda s: s.__setitem__(which, colour))
        self.changed.emit()

    @Slot(float)
    def setStrokeWidth(self, w: float) -> None:
        self._sw = max(0.5, min(200.0, float(w)))
        if self._sel:
            self._edit(lambda s: s.__setitem__("sw", self._sw))
        self.changed.emit()

    def _locked(self) -> bool:
        la = self._doc["layers"][self._layer]
        if la["locked"] or not la["visible"]:
            self.said.emit(f"“{la['name']}” is {'locked' if la['locked'] else 'hidden'}: unlock or show it to change it.", True)
            return True
        return False

    def _edit(self, fn, ids=None) -> None:
        """Change the chosen shapes (on a keyframe here, made if there isn't one)."""
        if self._locked():
            return
        self._keep()
        k = self._key_here()
        ids = set(ids if ids is not None else self._sel)
        for s in k["shapes"]:
            if s["id"] in ids:
                fn(s)
        self._fit_length()
        self._done()

    # ------------------------------------------------------------------ drawing
    def add_shape(self, shape: dict) -> str:
        if self._locked():
            return ""
        self._keep()
        k = self._key_here()
        shape = dict({"rot": 0, "sx": 1, "sy": 1, "opacity": 1}, **shape)
        shape["id"] = self._sid()
        k["shapes"].append(shape)
        self._fit_length()
        self._done()
        return shape["id"]

    def stroke_done(self, pts: list) -> str:
        pts = thin(pts)
        if len(pts) < 1:
            return ""
        rel, cx, cy = centred(pts)
        return self.add_shape({"kind": "path", "x": cx, "y": cy, "pts": rel, "fill": "", "stroke": self._stroke or self._fill or "#000000", "sw": self._sw})

    def box_done(self, kind: str, x0: float, y0: float, x1: float, y1: float) -> str:
        if kind == "line":
            if math.hypot(x1 - x0, y1 - y0) < 2:
                return ""
            return self.add_shape({"kind": "line", "x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "dx": x1 - x0, "dy": y1 - y0, "fill": "",
                                   "stroke": self._stroke or self._fill or "#000000", "sw": self._sw})
        w, h = abs(x1 - x0), abs(y1 - y0)
        if w < 2 or h < 2:
            return ""
        return self.add_shape({"kind": kind, "x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "w": w, "h": h, "fill": self._fill,
                               "stroke": self._stroke if self._sw > 0 else "", "sw": self._sw})

    @Slot(float, float, str, float)
    def addText(self, x: float, y: float, text: str, size: float = 72) -> None:
        if text.strip():
            iid = self.add_shape({"kind": "text", "x": x, "y": y, "text": text[:2000], "size": max(6.0, min(1000.0, size)), "fill": self._fill or self._stroke or "#000000",
                                  "stroke": "", "sw": 0})
            if iid:
                self._sel = [iid]
                self._tool = "select"
                self.changed.emit()

    def shape_under(self, x: float, y: float, slack: float = 6):
        la = self._doc["layers"][self._layer]
        if la["locked"] or not la["visible"]:
            return None
        for s in reversed(self._shapes_here()):
            if hit(s, x, y, slack):
                return s
        return None

    def choose(self, ids: list) -> None:
        self._sel = list(ids)
        self.changed.emit()
        self.painted.emit()

    def move_by(self, ids: list, dx: float, dy: float, keep: bool = True) -> None:
        if keep:
            self._edit(lambda s: (s.__setitem__("x", s["x"] + dx), s.__setitem__("y", s["y"] + dy)), ids)
        else:
            k = self._key_here()
            for s in k["shapes"]:
                if s["id"] in ids:
                    s["x"] += dx
                    s["y"] += dy
            self.painted.emit()

    def set_props(self, sid: str, props: dict) -> None:
        """(a drag on a handle, live: kept at its start)"""
        k = self._key_here()
        for s in k["shapes"]:
            if s["id"] == sid:
                s.update(props)
        self.painted.emit()

    def begin_drag(self) -> None:
        if not self._locked():
            self._keep()
            self._key_here()
            self._fit_length()

    def end_drag(self) -> None:
        self._done()

    def erase_at(self, x: float, y: float, slack: float = 10) -> None:
        s = self.shape_under(x, y, slack)
        if s is not None:
            self._keep()
            k = self._key_here()
            k["shapes"] = [t for t in k["shapes"] if t["id"] != s["id"]]
            self._sel = [i for i in self._sel if i != s["id"]]
            self._done()

    @Slot()
    def deleteChosen(self) -> None:
        if self._sel and not self._locked():
            self._keep()
            k = self._key_here()
            k["shapes"] = [s for s in k["shapes"] if s["id"] not in self._sel]
            self._sel = []
            self._done()

    @Slot()
    def duplicateChosen(self) -> None:
        if self._sel and not self._locked():
            self._keep()
            k = self._key_here()
            new = []
            for s in [s for s in k["shapes"] if s["id"] in self._sel]:
                c = copy.deepcopy(s)
                c["id"] = self._sid()
                c["x"] += 24
                c["y"] += 24
                k["shapes"].append(c)
                new.append(c["id"])
            self._sel = new
            self._done()

    @Slot(str)
    def arrange(self, how: str) -> None:
        """front, back: within this keyframe."""
        if self._sel and how in ("front", "back") and not self._locked():
            self._keep()
            k = self._key_here()
            chosen = [s for s in k["shapes"] if s["id"] in self._sel]
            rest = [s for s in k["shapes"] if s["id"] not in self._sel]
            k["shapes"] = rest + chosen if how == "front" else chosen + rest
            self._done()

    @Slot()
    def selectAll(self) -> None:
        self._tool = "select"
        self.choose([s["id"] for s in self._shapes_here()])

    def chosen_shapes(self) -> list:
        return [s for s in self._shapes_here() if s["id"] in self._sel]

    # ------------------------------------------------------------------ files
    def _docs_dir(self) -> Path:
        d = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or str(Path.home() / "Documents")
        return Path(d)

    @Slot()
    def newDoc(self) -> None:
        self.save()
        self._play.stop()
        self._doc, self._path, self._dirty = new_doc(), None, False
        self._frame, self._layer, self._sel, self._undo, self._redo = 0, 0, [], [], []
        self.changed.emit()
        self.painted.emit()

    @Slot(str)
    def open(self, path: str) -> None:
        path = path[7:] if path.startswith("file://") else path
        try:
            doc = clean(json.loads(Path(path).read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError, KeyError) as err:
            self.said.emit(f"Couldn't open it: {getattr(err, 'strerror', None) or err}", True)
            return
        if self._dirty:
            self.save()
        self._play.stop()
        self._doc, self._path, self._dirty = doc, Path(path), False
        self._frame, self._layer, self._sel, self._undo, self._redo = 0, 0, [], [], []
        ids = [int(s["id"][1:]) for la in doc["layers"] for k in la["keys"] for s in k["shapes"] if str(s.get("id", ""))[1:].isdigit()]
        self._next = max(ids + [0]) + 1
        self.changed.emit()
        self.painted.emit()

    @Slot()
    def save(self) -> None:
        if self._demo or not self._dirty:
            return
        if self._path is None:
            d = self._docs_dir()
            d.mkdir(parents=True, exist_ok=True)
            n, self._path = 1, d / "Untitled Animation.hanim"
            while self._path.exists():
                n += 1
                self._path = d / f"Untitled Animation {n}.hanim"
        try:
            tmp = self._path.with_suffix(".hanim.tmp")
            tmp.write_text(json.dumps(self._doc), encoding="utf-8")
            tmp.replace(self._path)
            self._dirty = False
        except OSError as err:
            self.said.emit(f"Couldn't save: {err.strerror or err}", True)
        self.changed.emit()

    @Slot(str)
    def saveAs(self, path: str) -> None:
        path = path[7:] if path.startswith("file://") else path
        if not path.endswith(".hanim"):
            path += ".hanim"
        self._path, self._dirty = Path(path), True
        self.save()

    # ------------------------------------------------------------------ exporting
    @Slot(str, str)
    def exportTo(self, kind: str, path: str) -> None:
        """mp4, webm, gif (through ffmpeg), or png (a folder of frames)."""
        path = path[7:] if path.startswith("file://") else path
        if kind not in ("mp4", "webm", "gif", "png") or self._export:
            return
        if kind != "png" and not shutil.which("ffmpeg"):
            self.said.emit("Exporting video needs ffmpeg, which isn't installed.", True)
            return
        doc = copy.deepcopy(self._doc)
        self._export = (kind, 0.0)
        self.changed.emit()
        threading.Thread(target=self._export_work, args=(doc, kind, Path(path)), daemon=True).start()

    _exported = Signal(str, str)
    _exportStep = Signal(float)

    def _export_work(self, doc: dict, kind: str, out: Path) -> None:
        try:
            n = doc["length"]
            even = 2 if kind in ("mp4", "webm") else 1               # (video encoders want even sizes)
            w, h = doc["w"] - doc["w"] % even, doc["h"] - doc["h"] % even
            if kind == "png":
                out.mkdir(parents=True, exist_ok=True)
                for f in range(n):
                    frame_image(doc, f).copy(0, 0, w, h).save(str(out / f"frame-{f + 1:05d}.png"))
                    self._exportStep.emit((f + 1) / n)
                self._exported.emit(str(out), "")
                return
            codec = {"mp4": ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast", "-movflags", "+faststart"],
                     "webm": ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30", "-row-mt", "1"],
                     "gif": ["-filter_complex", "[0:v]split[a][b];[a]palettegen=reserve_transparent=0[p];[b][p]paletteuse=dither=sierra2_4a",
                             "-loop", "0"]}[kind]
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(doc["fps"]), "-i", "-",
                   *codec, str(out)]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            try:
                for f in range(n):
                    img = frame_image(doc, f).copy(0, 0, w, h).convertToFormat(QImage.Format.Format_RGBA8888)
                    proc.stdin.write(bytes(img.constBits())[: w * h * 4] if img.bytesPerLine() == w * 4 else
                                     b"".join(bytes(img.constScanLine(y))[: w * 4] for y in range(h)))
                    self._exportStep.emit((f + 1) / n * 0.95)
                proc.stdin.close()
            except BrokenPipeError:
                pass
            err = proc.stderr.read().decode(errors="replace").strip()
            if proc.wait() != 0:
                raise OSError(err.splitlines()[-1] if err else f"ffmpeg stopped ({proc.returncode})")
            self._exported.emit(str(out), "")
        except Exception as err:                                    # noqa: BLE001
            self._exported.emit(str(out), str(getattr(err, "strerror", None) or err))

    def _export_step(self, f: float) -> None:
        if self._export and f - self._export[1] >= 0.02:
            self._export = (self._export[0], f)
            self.changed.emit()

    def _export_done(self, where: str, problem: str) -> None:
        self._export = None
        if problem:
            self.said.emit(f"Couldn't export: {problem}", True)
        else:
            self.said.emit(f"Exported to {where}", False)
        self.changed.emit()

    @Slot(str, result=str)
    def suggestedExport(self, kind: str) -> str:
        """Where an export goes: videos in Videos, GIFs and frames in Pictures, named after the animation, never over another."""
        where = QStandardPaths.StandardLocation.MoviesLocation if kind in ("mp4", "webm") else QStandardPaths.StandardLocation.PicturesLocation
        folder = Path(QStandardPaths.writableLocation(where) or Path.home())
        name = self._path.stem if self._path else "Untitled Animation"
        for n in range(1, 1000):
            stem = name if n == 1 else f"{name} {n}"
            out = folder / (stem + (" frames" if kind == "png" else "." + kind))
            if not out.exists():
                return str(out)
        return str(folder / f"{name}.{kind}")

    @Slot()
    def leaving(self) -> None:
        self._play.stop()
        self.save()


# ---------------------------------------------------------------------------------------------- the stage
class AnimStage(QQuickPaintedItem):
    """The stage, fitted to the view: the frame (with the frames around it faint, when onion skin is on), what's chosen,
    and the tools: brush strokes, boxes, lines, choosing, moving, sizing and turning."""
    backendChanged = Signal()
    textWanted = Signal(float, float, float, float)                # (view x, y; stage x, y): where a text tool click wants words

    def __init__(self, parent=None):
        super().__init__(parent)
        self._app = None
        self._drag = None
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton)
        self.setAcceptHoverEvents(True)
        self.setAntialiasing(True)
        self.setActiveFocusOnTab(True)
        self.widthChanged.connect(self.update)
        self.heightChanged.connect(self.update)

    def _get_backend(self):
        return self._app

    def _set_backend(self, app):
        if app is self._app:
            return
        self._app = app
        if app is not None:
            app.painted.connect(self.update)
        self.backendChanged.emit()
        self.update()

    backend = Property(QObject, _get_backend, _set_backend, notify=backendChanged)

    def _fit(self):
        doc = self._app.doc
        pad = 24
        k = max(0.01, min((self.width() - 2 * pad) / doc["w"], (self.height() - 2 * pad) / doc["h"]))
        return k, (self.width() - doc["w"] * k) / 2, (self.height() - doc["h"] * k) / 2

    def to_stage(self, x: float, y: float):
        k, ox, oy = self._fit()
        return (x - ox) / k, (y - oy) / k

    def paint(self, p: QPainter) -> None:
        if self._app is None:
            return
        a = self._app
        doc = a.doc
        k, ox, oy = self._fit()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(ox, oy)
        p.scale(k, k)
        p.fillRect(QRectF(4 / k, 6 / k, doc["w"], doc["h"]), QColor(0, 0, 0, 60))       # its shadow
        p.fillRect(QRectF(0, 0, doc["w"], doc["h"]), QColor(doc["bg"]))
        p.save()
        p.setClipRect(QRectF(0, 0, doc["w"], doc["h"]))
        if a.onion and not a.playing:
            for d, tint in ((-2, QColor("#E5484D")), (-1, QColor("#E5484D")), (1, QColor("#30A46C")), (2, QColor("#30A46C"))):
                f = a.frame + d
                if 0 <= f < doc["length"]:
                    for la in reversed(doc["layers"]):
                        if la["visible"]:
                            for s in shapes_at(la, f):
                                draw_shape(p, s, tint, 0.22 if abs(d) == 1 else 0.1)
        render(doc, a.frame, p, bg=False)
        p.restore()
        if a.playing:
            return
        # what's chosen: its box, corner handles to size it, a knob above to turn it
        handle = 9 / k
        for s in a.chosen_shapes():
            path = shape_path(s)
            m = shape_matrix(s)
            r = path.boundingRect().adjusted(-4 / k, -4 / k, 4 / k, 4 / k)
            pen = QPen(QColor("#2F81F7"), 1.5 / k)
            pen.setCosmetic(False)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(m.map(r))
            p.setBrush(QBrush(QColor("#FFFFFF")))
            for c in (r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()):
                q = m.map(c)
                p.drawRect(QRectF(q.x() - handle / 2, q.y() - handle / 2, handle, handle))
            top = m.map(QPointF(r.center().x(), r.top()))
            knob = self._knob(s, k)
            p.drawLine(top, knob)
            p.drawEllipse(knob, handle / 1.6, handle / 1.6)
        d = self._drag
        if d and d["kind"] in ("rect", "ellipse", "line"):
            pen = QPen(QColor("#2F81F7"), 1.5 / k, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            x0, y0, x1, y1 = d["from"][0], d["from"][1], d["to"][0], d["to"][1]
            if d["kind"] == "line":
                p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
            elif d["kind"] == "ellipse":
                p.drawEllipse(QRectF(QPointF(x0, y0), QPointF(x1, y1)).normalized())
            else:
                p.drawRect(QRectF(QPointF(x0, y0), QPointF(x1, y1)).normalized())
        if d and d["kind"] == "brush" and len(d["pts"]) > 1:
            pen = QPen(QColor(a.stroke or a.fill or "#000000"), a.strokeWidth)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            path = QPainterPath()
            path.moveTo(*d["pts"][0])
            for q in d["pts"][1:]:
                path.lineTo(*q)
            p.drawPath(path)

    def _knob(self, s: dict, k: float) -> QPointF:
        r = shape_path(s).boundingRect().adjusted(-4 / k, -4 / k, 4 / k, 4 / k)
        m = shape_matrix(s)
        top = m.map(QPointF(r.center().x(), r.top()))
        centre = m.map(r.center())
        v = QPointF(top.x() - centre.x(), top.y() - centre.y())
        n = math.hypot(v.x(), v.y()) or 1
        return QPointF(top.x() + v.x() / n * 28 / k, top.y() + v.y() / n * 28 / k)

    def _handle_at(self, x: float, y: float):
        """A chosen shape's knob or corner under the pointer: ("turn"|"size", shape)."""
        k, _, _ = self._fit()
        near = 10 / k
        for s in self._app.chosen_shapes():
            q = self._knob(s, k)
            if math.hypot(q.x() - x, q.y() - y) <= near:
                return "turn", s
            r = shape_path(s).boundingRect().adjusted(-4 / k, -4 / k, 4 / k, 4 / k)
            m = shape_matrix(s)
            for c in (r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()):
                q = m.map(c)
                if math.hypot(q.x() - x, q.y() - y) <= near:
                    return "size", s
        return None, None

    def mousePressEvent(self, e) -> None:
        if self._app is None or self._app.playing:
            e.ignore()
            return
        self.forceActiveFocus()
        a = self._app
        x, y = self.to_stage(e.position().x(), e.position().y())
        tool = a.tool
        if tool == "select":
            what, s = self._handle_at(x, y)
            if s is not None:
                a.begin_drag()
                self._drag = {"kind": what, "id": s["id"], "start": dict(s), "from": (x, y)}
                return
            s = a.shape_under(x, y)
            if s is None:
                a.choose([])
                self._drag = None
                return
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                a.choose([i for i in a.selection if i != s["id"]] if s["id"] in a.selection else a.selection + [s["id"]])
            elif s["id"] not in a.selection:
                a.choose([s["id"]])
            a.begin_drag()
            self._drag = {"kind": "move", "ids": list(a.selection), "from": (x, y), "last": (x, y), "moved": False}
        elif tool == "brush":
            self._drag = {"kind": "brush", "pts": [[round(x, 2), round(y, 2)]]}
        elif tool in ("rect", "ellipse", "line"):
            self._drag = {"kind": tool, "from": (x, y), "to": (x, y)}
        elif tool == "eraser":
            a.erase_at(x, y)
            self._drag = {"kind": "erase"}
        elif tool == "text":
            self.textWanted.emit(e.position().x(), e.position().y(), x, y)
        self.update()

    def mouseMoveEvent(self, e) -> None:
        d = self._drag
        if not d or self._app is None:
            return
        a = self._app
        x, y = self.to_stage(e.position().x(), e.position().y())
        if d["kind"] == "brush":
            d["pts"].append([round(x, 2), round(y, 2)])
        elif d["kind"] in ("rect", "ellipse", "line"):
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier and d["kind"] != "line":
                side = max(abs(x - d["from"][0]), abs(y - d["from"][1]))
                x, y = d["from"][0] + math.copysign(side, x - d["from"][0]), d["from"][1] + math.copysign(side, y - d["from"][1])
            d["to"] = (x, y)
        elif d["kind"] == "move":
            dx, dy = x - d["last"][0], y - d["last"][1]
            d["last"], d["moved"] = (x, y), True
            a.move_by(d["ids"], dx, dy, keep=False)
        elif d["kind"] == "erase":
            a.erase_at(x, y)
        elif d["kind"] == "turn":
            s0 = d["start"]
            a0 = math.degrees(math.atan2(d["from"][1] - s0["y"], d["from"][0] - s0["x"]))
            a1 = math.degrees(math.atan2(y - s0["y"], x - s0["x"]))
            rot = s0.get("rot", 0) + (a1 - a0)
            if e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                rot = round(rot / 15) * 15
            a.set_props(d["id"], {"rot": round(rot, 2)})
        elif d["kind"] == "size":
            s0 = d["start"]
            d0 = math.hypot(d["from"][0] - s0["x"], d["from"][1] - s0["y"]) or 1
            d1 = math.hypot(x - s0["x"], y - s0["y"])
            f = max(0.02, d1 / d0)
            a.set_props(d["id"], {"sx": round(s0.get("sx", 1) * f, 4), "sy": round(s0.get("sy", 1) * f, 4)})
        self.update()

    def mouseReleaseEvent(self, e) -> None:
        d, self._drag = self._drag, None
        if not d or self._app is None:
            return
        a = self._app
        if d["kind"] == "brush":
            sid = a.stroke_done(d["pts"])
            if sid:
                a.painted.emit()
        elif d["kind"] in ("rect", "ellipse", "line"):
            a.box_done(d["kind"], d["from"][0], d["from"][1], d["to"][0], d["to"][1])
        elif d["kind"] in ("move", "turn", "size"):
            if d["kind"] != "move" or d["moved"]:
                a.end_drag()
            elif a._undo:
                a._undo.pop()                                        # (a click that didn't move anything changed nothing)
        self.update()

    def keyPressEvent(self, e) -> None:
        a = self._app
        if a is None:
            return
        key, mods = e.key(), e.modifiers()
        if mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier):
            e.ignore()
            return
        step = 10 if mods & Qt.KeyboardModifier.ShiftModifier else 1
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and a.selection:
            a.deleteChosen()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down) and a.selection:
            dx = {Qt.Key.Key_Left: -step, Qt.Key.Key_Right: step}.get(key, 0)
            dy = {Qt.Key.Key_Up: -step, Qt.Key.Key_Down: step}.get(key, 0)
            a.move_by(a.selection, dx, dy)
        else:
            letter = e.text().upper()
            tool = next((t for t, k in TOOLS.items() if k == letter), None)
            if tool and not mods:
                a.setTool(tool)
            else:
                e.ignore()
                return
        e.accept()


# ---------------------------------------------------------------------------------------------- the demo
def demo_doc() -> dict:
    """A ball bouncing across, squashing as it lands, over a sun that rises and a line of hills."""
    doc = new_doc(1920, 1080, 24)
    doc["bg"] = "#DFF3FF"
    doc["length"] = 48
    hills = {"id": "s1", "kind": "path", "x": 960, "y": 960, "rot": 0, "sx": 1, "sy": 1, "opacity": 1, "fill": "#7BC67E", "stroke": "#4E9A52", "sw": 6, "closed": True,
             "pts": [[-980, 140], [-980, -40], [-640, -150], [-300, -40], [40, -170], [420, -50], [760, -160], [980, -60], [980, 140]]}
    sun0 = {"id": "s2", "kind": "ellipse", "x": 1560, "y": 760, "w": 220, "h": 220, "rot": 0, "sx": 1, "sy": 1, "opacity": 0.6, "fill": "#FFC46B", "stroke": "", "sw": 0}
    sun1 = dict(sun0, y=260, opacity=1, fill="#FFB43B")
    ball = {"id": "s3", "kind": "ellipse", "w": 140, "h": 140, "rot": 0, "sx": 1, "sy": 1, "opacity": 1, "fill": "#7B61FF", "stroke": "#3B2A9E", "sw": 6}
    path = [(0, 260, 200, 1, 1), (12, 760, 760, 1.18, 0.78), (24, 1160, 300, 1, 1), (36, 1520, 760, 1.18, 0.78), (47, 1700, 520, 1, 1)]
    title = {"id": "s4", "kind": "text", "x": 960, "y": 120, "text": "Animate", "size": 96, "rot": 0, "sx": 1, "sy": 1, "opacity": 1, "fill": "#1B1F24", "stroke": "", "sw": 0}
    doc["layers"] = [
        {"id": "L3", "name": "Ball", "visible": True, "locked": False,
         "keys": [{"frame": f, "tween": "motion", "ease": "in" if n % 2 == 0 else "out", "shapes": [dict(ball, x=x, y=y, sx=sx, sy=sy, rot=f * 15)]}
                  for n, (f, x, y, sx, sy) in enumerate(path)]},
        {"id": "L2", "name": "Sky", "visible": True, "locked": False,
         "keys": [{"frame": 0, "tween": "motion", "ease": "inout", "shapes": [sun0, title]}, {"frame": 40, "tween": "", "ease": "linear", "shapes": [sun1, title]}]},
        {"id": "L1", "name": "Hills", "visible": True, "locked": True, "keys": [{"frame": 0, "tween": "", "ease": "linear", "shapes": [hills]}]},
    ]
    return doc
