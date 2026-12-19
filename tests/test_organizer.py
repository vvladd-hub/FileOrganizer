"""Проверки файловых операций в изолированных временных папках."""

from pathlib import Path
import tempfile
import unittest
import _winapi
from unittest.mock import patch

from src.organizer import Organizer, OrganizerError


class OrganizerTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="organizer-test-", dir=Path(__file__).parent)
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "files"
        self.root.mkdir()
        self.organizer = Organizer()

    def file(self, name: str, content: str = "Тестовые данные") -> Path:
        path = self.root / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_sort_all_categories_and_undo(self) -> None:
        expected = {
            "Фото.JPG": "Изображения",
            "договор.docx": "Документы",
            "clip.MP4": "Видео",
            "sound.wav": "Аудио",
            "backup.zip": "Архивы",
            "example.py": "Программы",
            "без_расширения": "Прочее",
        }
        for name in expected:
            self.file(name, name)
        nested = self.root / "вложенная"
        nested.mkdir()
        self.file("вложенная/не_трогать.txt", "вложенные данные")
        plan = self.organizer.preview(self.root, "sort")
        self.assertEqual(len(plan.pending), 7)
        self.assertEqual(plan.skipped, 1)
        self.assertTrue(all((self.root / name).is_file() for name in expected))
        result = self.organizer.apply(plan)
        self.assertFalse(result.error)
        self.assertEqual(len(result.moved), 7)
        for name, category in expected.items():
            self.assertFalse((self.root / name).exists())
            self.assertEqual((self.root / category / name).read_text(encoding="utf-8"), name)
        self.assertEqual((nested / "не_трогать.txt").read_text(encoding="utf-8"), "вложенные данные")
        result = self.organizer.undo()
        self.assertFalse(result.error)
        self.assertEqual(len(result.moved), 7)
        self.assertFalse(self.organizer.can_undo)
        for name in expected:
            self.assertEqual((self.root / name).read_text(encoding="utf-8"), name)

    def test_rename_order_and_original_extension(self) -> None:
        self.file("B.JPG", "B")
        self.file("a.txt", "A")
        self.file("c", "C")
        plan = self.organizer.preview(self.root, "rename", "Работа")
        self.assertEqual([change.target.name for change in plan.changes],
                         ["Работа_001.txt", "Работа_002.JPG", "Работа_003"])
        result = self.organizer.apply(plan)
        self.assertFalse(result.error)
        self.assertEqual((self.root / "Работа_002.JPG").read_text(encoding="utf-8"), "B")
        self.assertFalse(self.organizer.undo().error)
        self.assertEqual((self.root / "B.JPG").read_text(encoding="utf-8"), "B")

    def test_sort_existing_destination_blocks_entire_plan(self) -> None:
        source = self.file("image.png", "новый")
        self.file("plain.txt")
        (self.root / "Изображения").mkdir()
        existing = self.file("Изображения/image.png", "старый")
        plan = self.organizer.preview(self.root, "sort")
        self.assertTrue(plan.has_conflicts)
        with self.assertRaises(OrganizerError):
            self.organizer.apply(plan)
        self.assertEqual(existing.read_text(encoding="utf-8"), "старый")
        self.assertEqual(source.read_text(encoding="utf-8"), "новый")
        self.assertFalse((self.root / "Документы").exists())

    def test_category_path_occupied_by_file(self) -> None:
        self.file("a.txt")
        self.file("Документы")
        plan = self.organizer.preview(self.root, "sort")
        self.assertTrue(plan.has_conflicts)
        with self.assertRaises(OrganizerError):
            self.organizer.apply(plan)

    def test_rename_conflict_with_existing_source(self) -> None:
        self.file("a.txt", "первый")
        existing = self.file("z_001.txt", "второй")
        plan = self.organizer.preview(self.root, "rename", "z")
        self.assertTrue(plan.has_conflicts)
        with self.assertRaises(OrganizerError):
            self.organizer.apply(plan)
        self.assertEqual(existing.read_text(encoding="utf-8"), "второй")

    def test_rename_conflict_with_directory_and_case(self) -> None:
        self.file("a.txt")
        (self.root / "PREFIX_001.txt").mkdir()
        self.assertTrue(self.organizer.preview(self.root, "rename", "prefix").has_conflicts)

    def test_rename_already_correct_name(self) -> None:
        self.file("Файл_001.txt")
        plan = self.organizer.preview(self.root, "rename", "Файл")
        self.assertFalse(plan.pending)
        self.assertFalse(plan.has_conflicts)
        self.assertEqual(self.organizer.apply(plan).moved, ())
        self.assertFalse(self.organizer.can_undo)

    def test_empty_folder(self) -> None:
        plan = self.organizer.preview(self.root, "sort")
        self.assertEqual(plan.changes, ())
        self.assertEqual(self.organizer.apply(plan).moved, ())

    def test_bad_prefixes_and_missing_folder(self) -> None:
        self.file("a.txt")
        for prefix in ("", " пробел", "имя ", "слэш/имя", "обратный\\слэш", "имя:", "имя.", "имя\x00"):
            with self.subTest(prefix=prefix):
                with self.assertRaises(OrganizerError):
                    self.organizer.preview(self.root, "rename", prefix)
        with self.assertRaises(OrganizerError):
            self.organizer.preview(self.root / "отсутствует", "sort")
        with self.assertRaises(OrganizerError):
            self.organizer.preview(self.root, "rename", "я" * 255)

    def test_new_file_invalidates_preview(self) -> None:
        self.file("a.txt")
        plan = self.organizer.preview(self.root, "sort")
        self.file("b.txt")
        with self.assertRaisesRegex(OrganizerError, "изменилось"):
            self.organizer.apply(plan)
        self.assertTrue((self.root / "a.txt").is_file())
        self.assertFalse((self.root / "Документы").exists())

    def test_modified_file_invalidates_preview(self) -> None:
        source = self.file("a.txt")
        plan = self.organizer.preview(self.root, "rename", "item")
        source.write_text("Новое содержимое, другая длина", encoding="utf-8")
        with self.assertRaisesRegex(OrganizerError, "изменилось"):
            self.organizer.apply(plan)
        self.assertTrue(source.is_file())

    def test_new_destination_invalidates_preview(self) -> None:
        self.file("a.txt")
        plan = self.organizer.preview(self.root, "sort")
        (self.root / "Документы").mkdir()
        self.file("Документы/a.txt", "сохранить")
        with self.assertRaises(OrganizerError):
            self.organizer.apply(plan)
        self.assertEqual((self.root / "Документы/a.txt").read_text(encoding="utf-8"), "сохранить")

    def test_undo_conflict_blocks_every_file(self) -> None:
        self.file("a.txt")
        self.file("b.txt")
        self.organizer.apply(self.organizer.preview(self.root, "rename", "item"))
        conflict = self.file("a.txt", "чужие данные")
        with self.assertRaisesRegex(OrganizerError, "занято"):
            self.organizer.undo()
        self.assertEqual(conflict.read_text(encoding="utf-8"), "чужие данные")
        self.assertTrue((self.root / "item_002.txt").is_file())
        self.assertTrue(self.organizer.can_undo)

    def test_undo_refuses_modified_file(self) -> None:
        self.file("a.txt")
        self.organizer.apply(self.organizer.preview(self.root, "rename", "item"))
        self.file("item_001.txt", "Другое содержимое")
        with self.assertRaisesRegex(OrganizerError, "изменился"):
            self.organizer.undo()
        self.assertFalse((self.root / "a.txt").exists())
        self.assertTrue(self.organizer.can_undo)

    def test_partial_apply_can_be_undone(self) -> None:
        self.file("a.txt", "A")
        self.file("b.txt", "B")
        plan = self.organizer.preview(self.root, "rename", "item")
        real_move = self.organizer._move
        def fail_second(source: Path, target: Path) -> None:
            if source.name == "b.txt":
                raise PermissionError("Файл занят")
            real_move(source, target)

        with patch.object(self.organizer, "_move", side_effect=fail_second):
            result = self.organizer.apply(plan)
        self.assertEqual(len(result.moved), 1)
        self.assertIn("Файл занят", result.error)
        self.assertTrue((self.root / "item_001.txt").is_file())
        self.assertTrue((self.root / "b.txt").is_file())
        self.assertTrue(self.organizer.can_undo)
        self.assertFalse(self.organizer.undo().error)
        self.assertEqual((self.root / "a.txt").read_text(encoding="utf-8"), "A")

    def test_partial_undo_can_be_retried(self) -> None:
        self.file("a.txt", "A")
        self.file("b.txt", "B")
        self.organizer.apply(self.organizer.preview(self.root, "rename", "item"))
        real_move = self.organizer._move

        def fail_second(source: Path, target: Path) -> None:
            if target.name == "a.txt":
                raise PermissionError("Файл занят")
            real_move(source, target)

        with patch.object(self.organizer, "_move", side_effect=fail_second):
            result = self.organizer.undo()
        self.assertEqual(len(result.moved), 1)
        self.assertTrue(result.error)
        self.assertTrue(self.organizer.can_undo)
        self.assertEqual((self.root / "b.txt").read_text(encoding="utf-8"), "B")
        result = self.organizer.undo()
        self.assertFalse(result.error)
        self.assertEqual(len(result.moved), 1)
        self.assertEqual((self.root / "a.txt").read_text(encoding="utf-8"), "A")
        self.assertFalse(self.organizer.can_undo)

    def test_no_move_on_racing_destination(self) -> None:
        source = self.file("a.txt", "A")
        plan = self.organizer.preview(self.root, "rename", "item")
        real_move = self.organizer._move

        def create_destination_then_move(src: Path, dst: Path) -> None:
            dst.write_text("конфликт", encoding="utf-8")
            real_move(src, dst)

        with patch.object(self.organizer, "_move", side_effect=create_destination_then_move):
            result = self.organizer.apply(plan)
        self.assertTrue(result.error)
        self.assertEqual(result.moved, ())
        self.assertEqual(source.read_text(encoding="utf-8"), "A")
        self.assertEqual((self.root / "item_001.txt").read_text(encoding="utf-8"), "конфликт")

    def test_failed_operation_preserves_previous_undo(self) -> None:
        self.file("a.txt", "A")
        self.organizer.apply(self.organizer.preview(self.root, "rename", "item"))
        plan = self.organizer.preview(self.root, "rename", "new")
        with patch.object(self.organizer, "_move", side_effect=PermissionError("Файл занят")):
            result = self.organizer.apply(plan)
        self.assertTrue(result.error)
        self.assertTrue(self.organizer.can_undo)
        self.assertFalse(self.organizer.undo().error)
        self.assertTrue((self.root / "a.txt").is_file())

    def test_symlinks_are_ignored_and_unsafe_categories_blocked(self) -> None:
        outside = self.root.parent / "outside"
        outside.mkdir()
        target = outside / "secret.txt"
        target.write_text("сохранить", encoding="utf-8")
        try:
            (self.root / "link.txt").symlink_to(target)
            (self.root / "Документы").symlink_to(outside, target_is_directory=True)
            (self.root / "broken.txt").symlink_to(outside / "missing.txt")
        except OSError as error:
            self.skipTest(f"Создание символических ссылок недоступно: {error}")
        source = self.file("a.txt")
        plan = self.organizer.preview(self.root, "sort")
        self.assertEqual([change.source for change in plan.changes], [source])
        self.assertEqual(plan.skipped, 3)
        self.assertTrue(plan.has_conflicts)
        with self.assertRaises(OrganizerError):
            self.organizer.apply(plan)
        with self.assertRaises(OrganizerError):
            self.organizer.preview(self.root / "Документы", "rename", "item")
        self.assertEqual(target.read_text(encoding="utf-8"), "сохранить")

    def test_windows_rename_cannot_overwrite_even_after_destination_check(self) -> None:
        source = self.file("a.txt", "первый")
        destination = self.file("b.txt", "второй")
        with patch("src.organizer._stat", return_value=None):
            with self.assertRaises(FileExistsError):
                self.organizer._move(source, destination)
        self.assertEqual(source.read_text(encoding="utf-8"), "первый")
        self.assertEqual(destination.read_text(encoding="utf-8"), "второй")

    def test_directory_junction_is_not_traversed(self) -> None:
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "secret.txt").write_text("сохранить", encoding="utf-8")
        junction = self.root / "Документы"
        _winapi.CreateJunction(str(outside), str(junction))
        self.file("a.txt")
        plan = self.organizer.preview(self.root, "sort")
        self.assertTrue(plan.has_conflicts)
        self.assertEqual(plan.skipped, 1)
        with self.assertRaises(OrganizerError):
            self.organizer.apply(plan)
        with self.assertRaises(OrganizerError):
            self.organizer.preview(junction, "rename", "item")
        self.assertEqual((outside / "secret.txt").read_text(encoding="utf-8"), "сохранить")

    def test_undo_without_history(self) -> None:
        with self.assertRaises(OrganizerError):
            self.organizer.undo()


if __name__ == "__main__":
    unittest.main()
