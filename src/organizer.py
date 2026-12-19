"""Безопасные файловые операции File Organizer для Windows."""

from dataclasses import dataclass
import os
from pathlib import Path
import stat


CATEGORIES = {
    "Изображения": ".jpg .jpeg .png .gif .bmp .webp .tif .tiff .svg .ico .heic",
    "Документы": ".txt .pdf .doc .docx .xls .xlsx .ppt .pptx .odt .ods .odp .rtf .csv .md",
    "Видео": ".mp4 .avi .mkv .mov .wmv .webm .mpeg .mpg .m4v",
    "Аудио": ".mp3 .wav .flac .ogg .aac .m4a .wma .opus",
    "Архивы": ".zip .rar .7z .tar .gz .bz2 .xz",
    "Программы": ".exe .msi .com .bat .cmd .ps1 .py .pyw .jar .dll .apk",
}
EXTENSIONS = {
    extension: category
    for category, extensions in CATEGORIES.items()
    for extension in extensions.split()
}


class OrganizerError(Exception):
    """Ошибка, которую можно показать пользователю."""


def category_for(path: Path) -> str:
    return EXTENSIONS.get(path.suffix.lower(), "Прочее")


def _is_link(info: os.stat_result) -> bool:
    # В Windows точки повторной обработки включают также junction и облачные файлы.
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _stat(path: Path) -> os.stat_result | None:
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def _directory(path: Path) -> tuple[int, int]:
    info = _stat(path)
    if info is None or _is_link(info) or not stat.S_ISDIR(info.st_mode):
        raise OrganizerError(f"Недоступна обычная папка: {path}")
    return info.st_dev, info.st_ino


def _root_identity(root: Path) -> tuple[int, int]:
    # Проверяем путь без resolve(), чтобы не переходить через ссылки.
    for parent in reversed(root.parents):
        _directory(parent)
    return _directory(root)


def _fingerprint(info: os.stat_result) -> tuple[int, ...]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_mode


def _file_identity(path: Path) -> tuple[int, ...]:
    info = _stat(path)
    if info is None or _is_link(info) or not stat.S_ISREG(info.st_mode):
        raise OrganizerError(f"Файл отсутствует или небезопасен: {path}")
    return _fingerprint(info)


def _validate_prefix(prefix: str) -> None:
    invalid = '<>:"/\\|?*'
    if not prefix or prefix != prefix.strip() or any(
        char in invalid or ord(char) < 32 for char in prefix
    ) or prefix.endswith("."):
        raise OrganizerError("Введите префикс без пробелов по краям, точки в конце и запрещённых символов.")


@dataclass(frozen=True)
class Change:
    source: Path
    target: Path
    identity: tuple[int, ...]
    conflict: str = ""

    @property
    def unchanged(self) -> bool:
        return self.source.name == self.target.name and self.source.parent == self.target.parent


@dataclass(frozen=True)
class Plan:
    root: Path
    root_identity: tuple[int, int]
    operation: str
    prefix: str
    changes: tuple[Change, ...]
    skipped: int
    folders: tuple[tuple[Path, tuple[int, int] | None], ...]

    @property
    def pending(self) -> tuple[Change, ...]:
        return tuple(change for change in self.changes if not change.unchanged)

    @property
    def has_conflicts(self) -> bool:
        return any(change.conflict for change in self.changes)


@dataclass(frozen=True)
class Outcome:
    moved: tuple[Change, ...]
    error: str = ""


class Organizer:
    """Хранит историю последней операции в рамках сеанса."""

    def __init__(self) -> None:
        self._last: tuple[Change, ...] = ()
        self._last_root: Path | None = None
        self._last_root_identity: tuple[int, int] | None = None

    @property
    def can_undo(self) -> bool:
        return bool(self._last)

    @property
    def undo_folder(self) -> Path | None:
        return self._last_root if self._last else None

    def preview(self, folder: str | Path, operation: str, prefix: str = "") -> Plan:
        if not str(folder):
            raise OrganizerError("Выберите рабочую папку.")
        if operation not in {"sort", "rename"}:
            raise OrganizerError("Неизвестная операция.")
        if operation == "rename":
            _validate_prefix(prefix)
        else:
            prefix = ""
        root = Path(os.path.abspath(folder))
        try:
            root_identity = _root_identity(root)
            files = []
            skipped = 0
            for path in sorted(root.iterdir(), key=lambda item: (item.name.casefold(), item.name)):
                info = path.lstat()
                if _is_link(info) or not stat.S_ISREG(info.st_mode):
                    skipped += 1
                    continue
                files.append((path, _fingerprint(info)))

            changes = []
            folders = {}
            unsafe_folders = set()
            reserved = set()
            width = max(3, len(str(len(files))))
            for number, (source, identity) in enumerate(files, 1):
                conflict = ""
                if operation == "sort":
                    parent = root / category_for(source)
                    if parent not in folders:
                        info = _stat(parent)
                        folders[parent] = None
                        if info is not None:
                            if _is_link(info) or not stat.S_ISDIR(info.st_mode):
                                unsafe_folders.add(parent)
                            else:
                                folders[parent] = (info.st_dev, info.st_ino)
                    target = parent / source.name
                    if parent in unsafe_folders:
                        conflict = "Путь категории занят или небезопасен."
                else:
                    name = f"{prefix}_{number:0{width}d}{source.suffix}"
                    if os.path.isreserved(name) or len(name.encode("utf-16-le")) // 2 > 255:
                        raise OrganizerError("Получается недопустимое или слишком длинное имя.")
                    target = root / name

                key = os.path.normcase(str(target))
                change = Change(source, target, identity)
                if not conflict and not change.unchanged:
                    if key in reserved or _stat(target) is not None:
                        conflict = "Имя уже занято."
                reserved.add(key)
                changes.append(Change(source, target, identity, conflict))

            return Plan(root, root_identity, operation, prefix, tuple(changes), skipped,
                        tuple(folders.items()))
        except OSError as error:
            raise OrganizerError(f"Не удалось прочитать папку или проверить пути: {error}") from error

    def apply(self, plan: Plan) -> Outcome:
        """Повторно строит план и выполняет только проверенные перемещения."""
        if plan.has_conflicts:
            raise OrganizerError("Устраните конфликты и создайте новый предварительный просмотр.")
        if self.preview(plan.root, plan.operation, plan.prefix) != plan:
            raise OrganizerError("Содержимое папки изменилось. Обновите предварительный просмотр.")
        moved = []
        folders = dict(plan.folders)
        error_message = ""
        for change in plan.pending:
            try:
                self._check_root(plan.root, plan.root_identity)
                if _file_identity(change.source) != change.identity:
                    raise OrganizerError(f"Исходный файл изменился: {change.source.name}")
                parent = change.target.parent
                if parent != plan.root:
                    expected = folders[parent]
                    if expected is None:
                        # mkdir без exist_ok: внезапно появившийся путь считается конфликтом.
                        if _stat(parent) is not None:
                            raise OrganizerError(f"Папка категории появилась после проверки: {parent.name}")
                        parent.mkdir()
                        folders[parent] = _directory(parent)
                    elif _directory(parent) != expected:
                        raise OrganizerError(f"Папка категории изменилась: {parent.name}")
                self._move(change.source, change.target)
                moved.append(change)
            except (OSError, OrganizerError) as error:
                error_message = f"Остановка на файле «{change.source.name}»: {error}"
                break
        if moved:
            self._last = tuple(moved)
            self._last_root = plan.root
            self._last_root_identity = plan.root_identity
        return Outcome(tuple(moved), error_message)

    def undo(self) -> Outcome:
        """Отменяет последнюю операцию; при частичной отмене сохраняет остаток."""
        if not self._last:
            raise OrganizerError("Нет операции для отмены.")
        root = self._last_root
        identity = self._last_root_identity
        assert root is not None and identity is not None
        pending = list(reversed(self._last))
        try:
            self._check_root(root, identity)
            for change in pending:
                self._check_undo(change)
        except (OSError, OrganizerError) as error:
            raise OrganizerError(f"Отмена невозможна: {error}") from error

        moved = []
        error_message = ""
        for change in pending:
            try:
                self._check_root(root, identity)
                self._check_undo(change)
                self._move(change.target, change.source)
                moved.append(change)
                self._last = self._last[:-1]
            except (OSError, OrganizerError) as error:
                error_message = f"Отмена остановлена на файле «{change.target.name}»: {error}"
                break
        return Outcome(tuple(moved), error_message)

    @staticmethod
    def _check_root(root: Path, expected: tuple[int, int]) -> None:
        if _root_identity(root) != expected:
            raise OrganizerError("Выбранная папка была заменена.")

    @staticmethod
    def _check_undo(change: Change) -> None:
        _directory(change.target.parent)
        if _file_identity(change.target) != change.identity:
            raise OrganizerError(f"Перемещённый файл изменился: {change.target}")
        if _stat(change.source) is not None:
            raise OrganizerError(f"Исходное имя уже занято: {change.source.name}")

    @staticmethod
    def _move(source: Path, target: Path) -> None:
        if os.name != "nt":
            raise OrganizerError("Файловые операции поддерживаются только в Windows.")
        if _stat(target) is not None:
            raise OrganizerError(f"Имя уже занято: {target.name}")
        # В Windows os.rename атомарно отклоняет существующий путь назначения.
        os.rename(source, target)
