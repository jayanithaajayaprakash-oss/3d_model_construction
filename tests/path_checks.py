"""Check path handling in isolated folders without touching real Downloads."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paths import locate


class Paths(unittest.TestCase):
    def test_lookup(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            root = home / "Flyover"
            start = home / "Other"
            for folder in [root / "inputs", start, home / "Downloads"]:
                folder.mkdir(parents=True)
            for folder in [root / "inputs", start, home / "Downloads"]:
                file = folder / "Test A.xlsx"
                file.touch()
                for raw in [
                    file.name,
                    str(file),
                    file.as_uri(),
                    f'"{file}"',
                    str(file).replace(" ", r"\ "),
                    "$HOME/" + str(file.relative_to(home)),
                ]:
                    self.assertEqual(locate(raw, root, start, home), file)
                file.unlink()
            with self.assertRaisesRegex(FileNotFoundError, "Checked"):
                locate("missing.xlsx", root, start, home)
            for folder in [root / "inputs", home / "Downloads"]:
                (folder / "copy.xlsx").touch()
            with self.assertRaisesRegex(ValueError, "Multiple matches"):
                locate("copy.xlsx", root, start, home)
            self.assertEqual(
                locate("inputs/copy.xlsx", root, start, home), root / "inputs/copy.xlsx"
            )


if __name__ == "__main__":
    unittest.main()
