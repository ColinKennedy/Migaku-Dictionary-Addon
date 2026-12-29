"""A small wizard dialog made of pages linked by Back and Next."""

from __future__ import annotations

import typing

from aqt import qt

T = typing.TypeVar("T", bound="MiWizard", covariant=True)


# TODO: @ColinKennedy - What is all this? An abstract class without using ``abc``?
class MiWizardPage(typing.Generic[T], qt.QWidget):
    """One page of a ``MiWizard``."""

    def __init__(self, parent: typing.Optional[qt.QWidget] = None) -> None:
        """Set the page's default titles and button states."""
        super().__init__(parent)

        self.wizard: typing.Optional[T] = None
        self.title: typing.Optional[str] = None
        self.subtitle: typing.Optional[str] = None
        self.pixmap: typing.Optional[qt.QPixmap] = None

        self.back_text = "< Back"
        self.back_enabled = True
        self.back_visible = True

        self.next_text = "Next >"
        self.next_enabled = True
        self.next_visible = True

        self.cancel_text = "Cancel"
        self.cancel_enabled = True
        self.cancel_visible = True

    def on_show(self, is_next: bool) -> None:
        """React to the page being shown."""
        pass

    def on_hide(self, is_next: bool, is_back: bool) -> None:
        """React to the page being hidden."""
        pass

    def on_back(self) -> bool:
        """Decide whether the wizard may go back from this page."""
        return True

    def on_next(self) -> bool:
        """Decide whether the wizard may advance from this page."""
        return True

    def on_cancel(self) -> bool:
        """Decide whether the wizard may be cancelled from this page."""
        return True

    def refresh_wizard_states(self) -> None:
        """Ask the wizard to reread this page's titles and buttons."""
        if self.wizard:  # colint: ignore[API-001]
            self.wizard.refresh_states()


class MiWizard(qt.QDialog):
    """A dialog that shows one page at a time with navigation buttons."""

    def __init__(self, parent: typing.Optional[qt.QWidget] = None) -> None:
        """Build the wizard's header, page area and buttons."""
        super(MiWizard, self).__init__(parent)

        self._current_page: typing.Optional[MiWizardPage[MiWizard]] = None
        self._page_back: dict[
            MiWizardPage[MiWizard], typing.Optional[MiWizardPage[MiWizard]]
        ] = {}
        self._page_next: dict[
            MiWizardPage[MiWizard], typing.Optional[MiWizardPage[MiWizard]]
        ] = {}

        # wanna-split: ignore[WS201]
        lyt = self._build_page_layout()

        btn_lyt = qt.QHBoxLayout()
        lyt.addLayout(btn_lyt)
        margins = self._get_style_margins()
        btn_lyt.setContentsMargins(*margins)

        btn_lyt.addStretch()

        # NOTE: Its text is set by the current page and explains itself.
        self._btn_back = qt.QPushButton()
        self._btn_back.setFocusPolicy(qt.Qt.FocusPolicy.NoFocus)
        self._btn_back.clicked.connect(self.back)
        btn_lyt.addWidget(self._btn_back)

        # NOTE: Its text is set by the current page and explains itself.
        self._btn_next = qt.QPushButton()
        self._btn_next.setFocusPolicy(qt.Qt.FocusPolicy.NoFocus)
        self._btn_next.clicked.connect(self.next)
        btn_lyt.addWidget(self._btn_next)

        # NOTE: Its text is set by the current page and explains itself.
        self._btn_cancel = qt.QPushButton()
        self._btn_cancel.setFocusPolicy(qt.Qt.FocusPolicy.NoFocus)
        self._btn_cancel.clicked.connect(self.cancel)
        btn_lyt.addWidget(self._btn_cancel)

    def _get_style_margins(self) -> tuple[int, int, int, int]:
        style = self.style()

        if not style:
            raise RuntimeError("MiWizard has no style.")

        margins = (
            style.pixelMetric(qt.QStyle.PixelMetric.PM_LayoutLeftMargin),
            style.pixelMetric(qt.QStyle.PixelMetric.PM_LayoutTopMargin),
            style.pixelMetric(qt.QStyle.PixelMetric.PM_LayoutRightMargin),
            style.pixelMetric(qt.QStyle.PixelMetric.PM_LayoutBottomMargin),
        )

        return margins

    def _build_page_layout(self) -> qt.QVBoxLayout:
        lyt = qt.QVBoxLayout()
        lyt.setContentsMargins(0, 0, 0, 0)
        self.setLayout(lyt)

        page_frame = qt.QFrame()
        page_frame.setSizePolicy(
            qt.QSizePolicy.Policy.Expanding, qt.QSizePolicy.Policy.Expanding
        )
        page_frame.setBackgroundRole(qt.QPalette.ColorRole.Base)
        page_frame.setAutoFillBackground(True)
        lyt.addWidget(page_frame)

        page_hlyt = qt.QHBoxLayout(page_frame)

        pixmap_lyt = qt.QVBoxLayout()
        page_hlyt.addLayout(pixmap_lyt)

        # NOTE: A decorative image.
        self._pixmap_lbl = qt.QLabel()
        self._pixmap_lbl.setSizePolicy(
            qt.QSizePolicy.Policy.Fixed, qt.QSizePolicy.Policy.Fixed
        )
        pixmap_lyt.addWidget(self._pixmap_lbl)
        pixmap_lyt.addStretch()

        page_vlyt = qt.QVBoxLayout()
        page_hlyt.addLayout(page_vlyt)

        # NOTE: A caption that already says everything it shows.
        self._header_lbl = qt.QLabel()
        page_vlyt.addWidget(self._header_lbl)

        self._pages_lyt = qt.QHBoxLayout()
        self._pages_lyt.setSizeConstraint(qt.QLayout.SizeConstraint.SetMaximumSize)
        page_vlyt.addLayout(self._pages_lyt)

        return lyt

    def add_page(
        self,
        page: MiWizardPage[MiWizard],
        back_page: typing.Optional[MiWizardPage[MiWizard]] = None,
        next_page: typing.Optional[MiWizardPage[MiWizard]] = None,
        back_populate: bool = True,
    ) -> MiWizardPage[MiWizard]:
        """Add a page and link it to its neighbours."""
        page.wizard = self
        page.hide()
        page_lyt = page.layout()

        if page_lyt:
            page_lyt.setContentsMargins(0, 0, 0, 0)

        page.setSizePolicy(
            qt.QSizePolicy.Policy.Expanding, qt.QSizePolicy.Policy.Expanding
        )
        self._pages_lyt.addWidget(page)
        self.set_page_back(page, back_page)
        self.set_page_next(page, next_page)

        if self._current_page is None:
            self.set_current_page(page, is_next=True)

        return page

    def set_page_back(
        self,
        page: MiWizardPage[MiWizard],
        back_page: typing.Optional[MiWizardPage[MiWizard]],
        back_populate: bool = True,
    ) -> None:
        """Set which page Back leads to."""
        self._page_back[page] = back_page

        if back_populate and back_page:
            self.set_page_next(back_page, page, back_populate=False)

    def set_page_next(
        self,
        page: MiWizardPage[MiWizard],
        next_page: typing.Optional[MiWizardPage[MiWizard]],
        back_populate: bool = True,
    ) -> None:
        """Set which page Next leads to."""
        self._page_next[page] = next_page

        if back_populate and next_page:
            self.set_page_back(next_page, page, back_populate=False)

    def set_current_page(
        self, page: MiWizardPage[MiWizard], is_next: bool = False, is_back: bool = False
    ) -> None:
        """Switch to another page."""
        if self._current_page:
            self._current_page.on_hide(is_next, is_back)
            self._current_page.hide()

        self._current_page = page

        page.on_show(is_next)

        self.refresh_states()

        page.show()

    def back(self) -> None:
        """Go to the previous page."""
        if not self._current_page:  # colint: ignore[API-001]
            return

        if not self._current_page.on_back():
            return

        back_page = self._page_back.get(self._current_page)

        if back_page:
            self.set_current_page(back_page, is_back=True)

    def next(self) -> None:
        """Go to the next page, or finish on the last one."""
        if not self._current_page:  # colint: ignore[API-001]
            return

        if not self._current_page.on_next():
            return

        next_page = self._page_next.get(self._current_page)

        if next_page:
            self.set_current_page(next_page, is_next=True)
        else:
            self.accept()

    def cancel(self) -> None:
        """Close the wizard if the current page and the wizard allow it."""
        if self._current_page:
            if not self._current_page.on_cancel():
                return

        if not self.on_cancel():
            return

        self.reject()

    def on_cancel(self) -> bool:
        """Decide whether the wizard may be cancelled."""
        return True

    def refresh_states(self) -> None:
        """Update the header and buttons from the current page."""
        if self._current_page:  # colint: ignore[API-001]
            # wanna-split: ignore[WS209]
            header_text = self._make_header_text(self._current_page)

            if header_text:
                self._header_lbl.setText(header_text)
                self._header_lbl.setVisible(True)
            else:
                self._header_lbl.clear()
                self._header_lbl.setVisible(False)

            pixmap = self._current_page.pixmap

            if pixmap:
                self._pixmap_lbl.setPixmap(pixmap)
            else:
                self._pixmap_lbl.clear()

            self._pixmap_lbl.setVisible(bool(pixmap))

            self._btn_back.setText(self._current_page.back_text)
            self._btn_back.setEnabled(self._current_page.back_enabled)
            self._btn_back.setVisible(self._current_page.back_visible)
            self._btn_next.setText(self._current_page.next_text)
            self._btn_next.setEnabled(self._current_page.next_enabled)
            self._btn_next.setVisible(self._current_page.next_visible)
            self._btn_cancel.setText(self._current_page.cancel_text)
            self._btn_cancel.setEnabled(self._current_page.cancel_enabled)
            self._btn_cancel.setVisible(self._current_page.cancel_visible)

    def _make_header_text(self, page: MiWizardPage[MiWizard]) -> str:
        header_text = ""

        title = page.title

        if title:
            header_text += "<h2>%s</h2>" % title

        subtitle = page.subtitle

        if subtitle:
            header_text += "<h4>%s</h4>" % subtitle

        return header_text

    def closeEvent(self, event: typing.Optional[qt.QCloseEvent]) -> None:
        """Treat closing the window as cancelling."""
        self.cancel()

        if event:
            event.ignore()
