"""Screenshot an Ambience page without showing a window (for checking layouts).

    python tools/screenshot.py PAGE OUT.png [--size 1280x820] [--mode music|screen] [--fake-beat]

PAGE: 0 home, 1 room (--room NAME), 2 sync, 3 settings. Talks to the paired bridge READ-ONLY
(it never changes lights). Renders on the GPU: Qt's default offscreen renderer is the
software one, which silently skips shader effects (the edge glow, photo masks).
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
os.environ.setdefault("QT_QUICK_BACKEND", "rhi")
os.environ.setdefault("QSG_RHI_BACKEND", "opengl")

from PySide6.QtCore import QTimer, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("page", type=int)
ap.add_argument("out")
ap.add_argument("--size", default="1280x820")
ap.add_argument("--mode", choices=["music", "screen"])
ap.add_argument("--room", help="open this room (page 1)")
ap.add_argument("--scene", help="click this scene in the room (shows the scene panel)")
ap.add_argument("--fake-beat", action="store_true", help="pretend sync is running mid-beat")
args = ap.parse_args()

qInstallMessageHandler(lambda _t, _c, m: None if "MESA" in m or "EGL" in m else print("QML:", m, file=sys.stderr))
from ambience.gui.backend import Backend  # noqa: E402

GUI = ROOT / "ambience" / "gui"
app = QApplication(sys.argv)
for ttf in sorted((GUI / "fonts").glob("*.ttf")):
    QFontDatabase.addApplicationFont(str(ttf))
font = QFont("Manrope")
font.setPixelSize(14)
app.setFont(font)

backend = Backend()
if args.mode:
    backend.sync._mode = args.mode            # display only: not saved
engine = QQmlApplicationEngine()
engine.addImportPath(str(GUI))
engine.rootContext().setContextProperty("backend", backend)
engine.addImageProvider("sync", backend.sync_provider)
engine.load(QUrl.fromLocalFile(str(GUI / "qml" / "Main.qml")))
win = engine.rootObjects()[0]
w, h = (int(v) for v in args.size.split("x"))
if args.room:
    rid = next(g["id"] for g in backend.state.of("room") + backend.state.of("zone")
               if g["metadata"]["name"].lower() == args.room.lower())
    backend.openRoom(rid)
win.setProperty("page", args.page)
win.resize(w, h)
win.show()

if args.fake_beat:
    s = backend.sync
    s._state = "running"
    s._colours = {0: [1.0, 0.55, 0.0], 1: [0.05, 0.02, 0.1], 2: [0.0, 0.9, 1.0], 3: [0.1, 0.0, 0.2], 4: [0.9, 0.0, 0.6]}
    s._bands = {"bass": 0.85, "mids": 0.55, "highs": 0.3}
    s.changed.emit(); s.glowChanged.emit(); s.previewChanged.emit()


def pick_scene():
    from PySide6.QtQuick import QQuickItem
    sid = next(sc["id"] for sc in backend.state.scenes_for(backend.roomId) if sc["metadata"]["name"].lower() == args.scene.lower())
    backend.selectScene(sid)
    for it in win.findChildren(QQuickItem):
        if it.property("panel") in ("light", "scene"):
            it.setProperty("panel", "scene")


if args.scene:
    QTimer.singleShot(1500, pick_scene)


def grab():
    try:
        win.grabWindow().save(args.out)
    finally:
        sys.stderr.flush()
        os._exit(0)                            # skip teardown (its warnings are noise)


QTimer.singleShot(3000, grab)
app.exec()
