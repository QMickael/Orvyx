from __future__ import annotations

import ast
from pathlib import Path

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "build",
    "dist",
    ".mypy_cache",
    ".pytest_cache",
    ".idea",
    ".vscode",
}

class ProjectStats:
    def __init__(self) -> None:
        self.directories = 0
        self.files = 0
        self.python_files = 0

        self.classes = 0
        self.functions = 0
        self.methods = 0

        self.total_lines = 0
        self.code_lines = 0

        self.class_sizes: list[int] = []
        self.method_sizes: list[int] = []

        self.biggest_files: list[tuple[int, Path]] = []

    def add_file(self, path: Path) -> None:
        self.python_files += 1

        try:
            source = path.read_text(encoding="utf-8")
        except Exception:
            return

        lines = source.splitlines()

        self.total_lines += len(lines)

        self.code_lines += sum(
            1
            for line in lines
            if line.strip()
            and not line.strip().startswith("#")
        )

        self.biggest_files.append((len(lines), path))

        try:
            tree = ast.parse(source)
        except SyntaxError:
            print(f"[ERREUR AST] {path}")
            return

        for node in ast.walk(tree):

            if isinstance(node, ast.ClassDef):
                self.classes += 1

                class_methods = 0

                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        self.methods += 1
                        class_methods += 1

                        if hasattr(child, "end_lineno"):
                            self.method_sizes.append(
                                child.end_lineno - child.lineno + 1
                            )

                self.class_sizes.append(class_methods)

            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not self._is_method(node, tree):
                    self.functions += 1

    def iter_python_files(root: Path):
        for path in root.rglob("*.py"):
            if any(part in EXCLUDED_DIRS for part in path.parts):
                continue
            yield path

    @staticmethod
    def _is_method(node: ast.AST, tree: ast.Module) -> bool:
        for parent in ast.walk(tree):
            if isinstance(parent, ast.ClassDef):
                if node in parent.body:
                    return True
        return False

    def print_report(self) -> None:

        print("=" * 60)
        print("ORVYX - ANALYSE DU PROJET")
        print("=" * 60)

        print(f"Dossiers          : {self.directories}")
        print(f"Fichiers          : {self.files}")
        print(f"Fichiers Python   : {self.python_files}")

        print()

        print(f"Classes           : {self.classes}")
        print(f"Fonctions         : {self.functions}")
        print(f"Méthodes          : {self.methods}")

        print()

        print(f"Lignes totales    : {self.total_lines}")
        print(f"Lignes de code    : {self.code_lines}")

        print()

        if self.class_sizes:
            avg = sum(self.class_sizes) / len(self.class_sizes)
            print(f"Méthodes / classe : {avg:.2f}")

        if self.method_sizes:
            avg = sum(self.method_sizes) / len(self.method_sizes)
            print(f"Taille méthode    : {avg:.2f} lignes")

        print()
        print("=" * 60)
        print("10 PLUS GROS FICHIERS")
        print("=" * 60)

        for size, path in sorted(
            self.biggest_files,
            reverse=True
        )[:10]:
            print(f"{size:6d}  {path}")


def main() -> None:

    root = Path("orvyx")

    stats = ProjectStats()

    stats.directories = sum(
        1
        for p in root.rglob("*")
        if p.is_dir()
        and not any(part in EXCLUDED_DIRS for part in p.parts)
    )

    stats.files = sum(
        1
        for p in root.rglob("*")
        if p.is_file()
        and not any(part in EXCLUDED_DIRS for part in p.parts)
    )

    for py_file in root.rglob("*.py"):
        stats.add_file(py_file)

    stats.print_report()


if __name__ == "__main__":
    main()