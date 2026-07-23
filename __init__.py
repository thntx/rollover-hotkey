import math
from datetime import datetime, timedelta

from aqt import mw, gui_hooks
from aqt.qt import (
    QShortcut,
    QKeySequence,
    QAction,
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QKeySequenceEdit,
    QSpinBox,
    QCheckBox,
    QDialogButtonBox,
    QTimer,
    QPushButton,
    QHBoxLayout,
)
from aqt.utils import tooltip, showWarning


def get_config():
    return mw.addonManager.getConfig(__name__) or {}


def save_config(cfg):
    mw.addonManager.writeConfig(__name__, cfg)


def get_rollover():
    return mw.col.get_preferences().scheduling.rollover


def set_rollover(hour):
    hour = hour % 24
    prefs = mw.col.get_preferences()
    prefs.scheduling.rollover = hour
    mw.col.set_preferences(prefs)
    return hour


def change_rollover(delta):
    if not mw.col:
        return
    new = set_rollover(get_rollover() + delta)
    tooltip("Reset time: %02d:00" % new, period=1000)
    schedule_extend()  # keep the auto-extend timer in sync with the manual change


def secs_to_rollover(hour):
    now = datetime.now()
    boundary = now.replace(hour=hour % 24, minute=0, second=0, microsecond=0)
    if boundary <= now:
        boundary += timedelta(days=1)
    return (boundary - now).total_seconds()


# On the final learning/relearning step Anki shows a longer "Hard" delay: the last
# step multiplied by 1.5 (e.g. a single 10 min step shows 15 min on Hard). We
# reproduce that so the detected value matches what actually appears on the buttons.
HARD_LAST_STEP_MULTIPLIER = 1.5


def max_intraday_button_minutes():
    """Largest time (in minutes) that can appear on an answer button while still
    staying within the day, across every deck preset. Besides the raw steps this
    accounts for Anki's Hard delay on the final step (last step x1.5), which is the
    real worst case."""
    best = 0.0
    try:
        for conf in mw.col.decks.all_config():
            for key in ("new", "lapse"):
                delays = conf.get(key, {}).get("delays", [])
                if not delays:
                    continue
                candidate = max(max(delays), delays[-1] * HARD_LAST_STEP_MULTIPLIER)
                if candidate > best:
                    best = candidate
    except Exception:
        return 0.0
    return best


def default_threshold_minutes():
    """Value used to seed the threshold on first install: the largest intraday
    button time detected from the decks, or 15 if none can be found."""
    calc = max_intraday_button_minutes()
    return max(1, math.ceil(calc)) if calc > 0 else 15


def threshold_minutes():
    return get_config().get("extend_threshold_minutes") or 15


_timer = None


def _ensure_timer():
    global _timer
    if _timer is None:
        _timer = QTimer(mw)
        _timer.setSingleShot(True)
        _timer.timeout.connect(on_extend_fire)
    return _timer


def cancel_extend():
    if _timer is not None:
        _timer.stop()


_expected_hour = None


def schedule_extend():
    """Arm a single-shot timer to fire exactly when only `threshold` minutes are
    left before the day ends. Only while reviewing and the option is on."""
    global _expected_hour
    cancel_extend()
    _expected_hour = None
    cfg = get_config()
    if not cfg.get("auto_extend_on_reviews") or not mw.col or mw.state != "review":
        return
    hour = get_rollover()
    delay = secs_to_rollover(hour) - threshold_minutes() * 60
    if delay < 0:
        delay = 0  # already inside the window: fire right away
    _expected_hour = hour
    _ensure_timer().start(int(delay * 1000) + 100)


def on_extend_fire():
    if mw.state != "review" or not get_config().get("auto_extend_on_reviews") or not mw.col:
        return
    # Only bump if the rollover is still where we scheduled against. If the user
    # already moved it (hotkey, preferences...), leave it alone and re-arm.
    if get_rollover() != _expected_hour:
        schedule_extend()
        return
    new = set_rollover(get_rollover() + 1)
    tooltip("Day extended — reset time now %02d:00" % new, period=2000)
    schedule_extend()  # re-arm for the next boundary (~1h later)


def on_state_change(new_state, old_state):
    if new_state == "review":
        schedule_extend()
    else:
        cancel_extend()


_shortcuts = []


def setup_shortcuts():
    cfg = get_config()
    for sc in _shortcuts:
        sc.setParent(None)
    _shortcuts.clear()

    inc = QShortcut(QKeySequence(cfg.get("increase_shortcut", "<")), mw)
    inc.activated.connect(lambda: change_rollover(1))

    dec = QShortcut(QKeySequence(cfg.get("decrease_shortcut", ">")), mw)
    dec.activated.connect(lambda: change_rollover(-1))

    reset = QShortcut(QKeySequence(cfg.get("default_shortcut", "Ctrl+<")), mw)
    reset.activated.connect(rollover_to_default)

    _shortcuts.extend([inc, dec, reset])


def rollover_to_default():
    cfg = get_config()
    default = cfg.get("default_rollover")
    if not mw.col or default is None:
        return
    set_rollover(default)
    tooltip("Reset time: %02d:00" % (default % 24), period=1000)
    schedule_extend()  # keep the auto-extend timer in sync


class ConfigDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Rollover Hotkey")
        cfg = get_config()

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.inc = QKeySequenceEdit(QKeySequence(cfg.get("increase_shortcut", "<")))
        self.dec = QKeySequenceEdit(QKeySequence(cfg.get("decrease_shortcut", ">")))
        self.setdef = QKeySequenceEdit(QKeySequence(cfg.get("default_shortcut", "Ctrl+<")))

        self.default = QSpinBox()
        self.default.setRange(0, 23)
        self.default.setSuffix(":00")
        default = cfg.get("default_rollover")
        self.default.setValue(default if default is not None else 4)

        self.reset = QCheckBox("Restore default reset time when finishing reviews")
        self.reset.setChecked(bool(cfg.get("reset_on_review_end")))

        self.extend = QCheckBox(
            "While reviewing, push reset time +1h when the day is about to end"
        )
        self.extend.setChecked(bool(cfg.get("auto_extend_on_reviews")))

        self.minutes = QSpinBox()
        self.minutes.setRange(1, 1440)
        self.minutes.setSuffix(" min")
        self.minutes.setValue(int(cfg.get("extend_threshold_minutes") or default_threshold_minutes()))

        detect = QPushButton("Detect from decks")
        detect.clicked.connect(self.on_detect)

        threshold_row = QHBoxLayout()
        threshold_row.addWidget(self.minutes)
        threshold_row.addWidget(detect)

        form.addRow("Increase key:", self.inc)
        form.addRow("Decrease key:", self.dec)
        form.addRow("Set-to-default key:", self.setdef)
        form.addRow("Default reset time:", self.default)
        layout.addLayout(form)
        layout.addWidget(self.reset)
        layout.addWidget(self.extend)

        form2 = QFormLayout()
        form2.addRow("Threshold:", threshold_row)
        layout.addLayout(form2)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def on_detect(self):
        step = max_intraday_button_minutes()
        if step <= 0:
            showWarning(
                "Could not detect a learning step from your decks. "
                "Keeping the current value.",
                parent=self,
            )
            return
        self.minutes.setValue(max(1, math.ceil(step)))

    def on_accept(self):
        cfg = get_config()
        inc = self.inc.keySequence().toString() or "<"
        dec = self.dec.keySequence().toString() or ">"
        cfg["increase_shortcut"] = inc
        cfg["decrease_shortcut"] = dec
        cfg["default_shortcut"] = self.setdef.keySequence().toString() or "Ctrl+<"
        cfg["default_rollover"] = self.default.value()
        cfg["reset_on_review_end"] = self.reset.isChecked()
        cfg["auto_extend_on_reviews"] = self.extend.isChecked()
        cfg["extend_threshold_minutes"] = self.minutes.value()
        save_config(cfg)
        setup_shortcuts()
        schedule_extend()  # re-arm with the new settings (no-op if disabled/not reviewing)
        self.accept()


def open_config_dialog():
    ConfigDialog(mw).exec()


def setup_menu():
    action = QAction("Rollover Hotkey Settings", mw)
    action.triggered.connect(open_config_dialog)
    mw.form.menuTools.addAction(action)


def on_profile_open():
    cfg = get_config()
    changed = False
    # First install: seed the default with whatever value the collection has now.
    if cfg.get("default_rollover") is None:
        cfg["default_rollover"] = get_rollover()
        changed = True
    # First install: seed the threshold from the user's own deck steps.
    if cfg.get("extend_threshold_minutes") is None:
        cfg["extend_threshold_minutes"] = default_threshold_minutes()
        changed = True
    if changed:
        save_config(cfg)
    setup_shortcuts()


def on_reviewer_end():
    cfg = get_config()
    default = cfg.get("default_rollover")
    if not cfg.get("reset_on_review_end") or default is None or not mw.col:
        return
    # Only restore when reviews are actually finished (empty queue), not when the
    # user simply leaves the reviewer mid-session.
    if sum(mw.col.sched.counts()) > 0:
        return
    set_rollover(default)
    tooltip("Reset time restored to %02d:00" % (default % 24), period=1000)


gui_hooks.profile_did_open.append(on_profile_open)
gui_hooks.reviewer_will_end.append(on_reviewer_end)
gui_hooks.state_did_change.append(on_state_change)

setup_menu()
mw.addonManager.setConfigAction(__name__, open_config_dialog)
