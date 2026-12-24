"""Provide classic emoticon selection and animated rendering."""

from uuid import uuid4

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import (
    QIcon,
    QImage,
    QMovie,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextImageFormat,
)
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QLabel,
    QScrollArea,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from client.emoticons import (
    Emoticon,
    load_emoticons,
    split_emoticons,
)

UNICODE_EMOJIS = (
    "😀", "😊", "😂", "😉", "😍", "😢",
    "😡", "😎", "❤️", "👍", "👋", "🎉",
)
EMOTICON_HEIGHT = 24
ATTACHMENT_MAX_WIDTH = 260
ATTACHMENT_MAX_HEIGHT = 220


class EmoticonPicker(QDialog):
    """Display available classic and Unicode emoticons."""

    selected = Signal(str)

    def __init__(
        self,
        emoticons: tuple[Emoticon, ...],
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the emoticon selection dialog."""
        super().__init__(parent)

        self.setWindowTitle("Port2K - Emoticons")
        self.resize(430, 330)

        layout = QVBoxLayout(self)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        container = QWidget()
        grid = QGridLayout(container)
        grid.setSpacing(4)

        for index, item in enumerate(emoticons):
            button = QToolButton()
            button.setIcon(QIcon(str(item.path)))
            button.setIconSize(QSize(30, 26))
            button.setFixedSize(38, 34)
            button.setToolTip(
                f"{item.label} {item.shortcut}",
            )
            button.clicked.connect(
                lambda checked=False, code=item.shortcut:
                self._choose(code),
            )

            grid.addWidget(button, index // 10, index % 10)

        if emoticons:
            scroll.setWidget(container)
            layout.addWidget(scroll, 1)
        else:
            layout.addWidget(
                QLabel("Classic emoticon pack is not installed."),
            )

        layout.addWidget(QLabel("Unicode emojis"))

        unicode_grid = QGridLayout()

        for index, emoji in enumerate(UNICODE_EMOJIS):
            button = QToolButton()
            button.setText(emoji)
            button.setFixedSize(38, 34)
            button.clicked.connect(
                lambda checked=False, code=emoji:
                self._choose(code),
            )

            unicode_grid.addWidget(
                button, index // 6, index % 6,
            )

        layout.addLayout(unicode_grid)

    def _choose(self, shortcut: str) -> None:
        """Emit the selected emoticon and close the dialog."""
        self.selected.emit(shortcut)
        self.accept()


class EmoticonTranscript(QTextEdit):
    """Display formatted text and animated local emoticons."""

    def __init__(
        self,
        parent: QWidget | None = None,
        emoticons: tuple[Emoticon, ...] | None = None,
    ) -> None:
        """Initialize a read-only animated transcript."""
        super().__init__(parent)

        self.setReadOnly(True)
        self.setAcceptRichText(False)

        self.emoticons = (
            load_emoticons() if emoticons is None else emoticons
        )

        self._movies: dict[str, QMovie] = {}

    def _update_frame(self, name: str) -> None:
        """Refresh an animated image inside the document."""
        movie = self._movies.get(name)

        if movie is None:
            return

        document = self.document()

        document.addResource(
            QTextDocument.ResourceType.ImageResource,
            QUrl(name),
            self._smooth_frame(movie)
        )

        document.markContentsDirty(
            0, document.characterCount(),
        )
        self.viewport().update()

    def _insert_image(
        self,
        cursor: QTextCursor,
        emoticon: Emoticon,
        text_format: QTextCharFormat,
    ) -> None:
        """Insert an animated image or its textual fallback."""
        name = f"emoticon:/{emoticon.name}.gif"

        movie = self._movies.get(name)

        if movie is None:
            movie = QMovie(str(emoticon.path), parent=self)

            if not movie.isValid() or not movie.jumpToFrame(0):
                movie.deleteLater()
                cursor.insertText(
                    emoticon.shortcut, text_format,
                )
                return

            self._movies[name] = movie

            movie.frameChanged.connect(
                lambda frame, resource=name:
                self._update_frame(resource),
            )

            self._update_frame(name)
            movie.start()

        image_format = QTextImageFormat()
        image_format.setName(name)
        frame = self._smooth_frame(movie)

        image_format.setWidth(frame.width())
        image_format.setHeight(frame.height())

        cursor.insertImage(image_format)

    def insert_emoticons(
        self,
        cursor: QTextCursor,
        text: str,
        text_format: QTextCharFormat | None = None,
    ) -> None:
        """Insert text while rendering recognized emoticons."""
        formatting = (
            text_format
            if text_format is not None
            else QTextCharFormat()
        )

        for part in split_emoticons(text, self.emoticons):
            if isinstance(part, Emoticon):
                self._insert_image(
                    cursor, part, formatting,
                )
            else:
                cursor.insertText(part, formatting)
    def insert_attachment(
        self, cursor: QTextCursor, content: bytes,
    ) -> None:
        """Insert a scaled image attachment into the transcript."""
        image = QImage.fromData(content)

        if image.isNull():
            cursor.insertText("[Unable to display image]")
            return

        if (
            image.width() > ATTACHMENT_MAX_WIDTH
            or image.height() > ATTACHMENT_MAX_HEIGHT
        ):
            image = image.scaled(
                ATTACHMENT_MAX_WIDTH,
                ATTACHMENT_MAX_HEIGHT,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

        name = f"attachment:/{uuid4()}"

        self.document().addResource(
            QTextDocument.ResourceType.ImageResource,
            QUrl(name),
            image,
        )

        image_format = QTextImageFormat()
        image_format.setName(name)
        image_format.setWidth(image.width())
        image_format.setHeight(image.height())

        cursor.insertImage(image_format)

    def insert_message_content(
        self,
        cursor: QTextCursor,
        content: str | bytes,
        text_format: QTextCharFormat | None = None,
    ) -> None:
        """Render text, emoticons or an image attachment."""
        if isinstance(content, bytes):
            cursor.insertText("\n")
            self.insert_attachment(cursor, content)
            cursor.insertText("\n\n", QTextCharFormat())
        else:
            self.insert_emoticons(
                cursor, content + "\n\n", text_format,
        )
    def clear(self) -> None:
        """Clear the transcript and release active animations."""
        for movie in self._movies.values():
            movie.stop()
            movie.deleteLater()

        self._movies.clear()
        super().clear()
    @staticmethod
    def _smooth_frame(movie: QMovie) -> QImage:
        """Scale an emoticon frame while preserving its proportions."""
        return movie.currentImage().scaledToHeight(
            EMOTICON_HEIGHT,
            Qt.TransformationMode.SmoothTransformation,
        )
