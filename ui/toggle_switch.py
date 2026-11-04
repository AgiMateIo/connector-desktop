"""A labelled on/off switch for settings that enable a feature."""

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from ui import branding


class ToggleSwitch(QAbstractButton):
    """A switch-shaped control with an ON/OFF word in its track.

    A checkbox's tick says "selected"; a track, a knob and the state word
    say "this feature is on" at a glance. The label sits at the left edge
    and the track at the right, so a form row reads as one setting.

    QAbstractButton supplies checkability, the toggled signal, mouse and
    keyboard activation, focus and the accessible role.
    """

    TRACK_WIDTH = 76
    TRACK_HEIGHT = 26
    TRACK_MARGIN = 3
    KNOB_INSET = 3
    LABEL_GAP = 12

    def __init__(
        self,
        text: str = "",
        theme: branding.Theme | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._theme = theme or branding.current_theme()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.setText(text)

    def setText(self, text: str) -> None:
        super().setText(text)
        self.setAccessibleName(text)
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:
        metrics = self.fontMetrics()
        label = metrics.horizontalAdvance(self.text())
        gap = self.LABEL_GAP if label else 0
        width = label + gap + self.TRACK_WIDTH + self.TRACK_MARGIN
        height = max(metrics.height(), self.TRACK_HEIGHT) + 8
        return QSize(width, height)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def keyPressEvent(self, event) -> None:
        """Space comes from QAbstractButton; Enter is the other habit."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            event.accept()
            return
        super().keyPressEvent(event)

    def _track_rect(self) -> QRectF:
        """The pill, pinned to the row's right edge."""
        x = self.width() - self.TRACK_WIDTH - self.TRACK_MARGIN
        y = (self.height() - self.TRACK_HEIGHT) / 2
        return QRectF(x, y, self.TRACK_WIDTH, self.TRACK_HEIGHT)

    def _knob_diameter(self) -> float:
        return self.TRACK_HEIGHT - self.KNOB_INSET * 2

    def paintEvent(self, event) -> None:
        theme = self._theme
        enabled = self.isEnabled()
        checked = self.isChecked()
        track = self._track_rect()

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Label, left. A custom paint does not inherit the stylesheet colour,
        # so both states are stated here.
        if self.text():
            painter.setPen(QColor(theme.foreground if enabled else theme.muted))
            label_rect = QRectF(
                0,
                0,
                max(0.0, track.left() - self.LABEL_GAP),
                self.height(),
            )
            painter.drawText(
                label_rect,
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self.text(),
            )

        if not enabled:
            fill, border = theme.surface, theme.border
        elif checked:
            fill, border = theme.accent, theme.accent
        else:
            fill = theme.surface_secondary
            border = theme.accent if self.underMouse() else theme.border

        painter.setPen(QPen(QColor(border), 1))
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(
            track, self.TRACK_HEIGHT / 2, self.TRACK_HEIGHT / 2
        )

        # The state word sits in the half the knob leaves free.
        state_font = QFont(painter.font())
        state_font.setPixelSize(branding.Type.SMALL_PX - 2)
        state_font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(state_font)
        if checked:
            state_color = theme.accent_foreground if enabled else theme.muted
            word_rect = QRectF(
                track.left() + 8,
                track.top(),
                track.width() - self._knob_diameter() - 18,
                track.height(),
            )
        else:
            state_color = theme.foreground if enabled else theme.muted
            word_rect = QRectF(
                track.left() + self._knob_diameter() + 10,
                track.top(),
                track.width() - self._knob_diameter() - 18,
                track.height(),
            )
        painter.setPen(QColor(state_color))
        painter.drawText(
            word_rect,
            Qt.AlignmentFlag.AlignCenter,
            "ON" if checked else "OFF",
        )

        # Knob.
        diameter = self._knob_diameter()
        knob_x = (
            track.right() - self.KNOB_INSET - diameter
            if checked
            else track.left() + self.KNOB_INSET
        )
        knob = QRectF(
            knob_x,
            track.top() + self.KNOB_INSET,
            diameter,
            diameter,
        )
        if not enabled:
            knob_color = theme.muted
        elif checked:
            knob_color = theme.accent_foreground
        else:
            knob_color = theme.foreground
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(knob_color))
        painter.drawEllipse(knob)

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.accent), 1.5))
            focus = track.adjusted(-3, -3, 3, 3)
            painter.drawRoundedRect(focus, focus.height() / 2, focus.height() / 2)
