from pathlib import Path


def test_documents(documents: Path) -> None:
    texts = {p.stem: p.read_text(encoding="utf-8").strip() for p in documents.iterdir()}
    assert texts == {
        "A": "Python basics",
        "B": "Python testing",
        "C": "Ёж, ёж! Поиск.",
        "D": "Поиск, ёж! ЁЖ.",
    }


def test_isolated_copy(documents: Path, db_path: Path) -> None:
    assert db_path.parent == documents
    assert not db_path.exists()
    (documents / "A.txt").write_text("Изменено", encoding="utf-8")
    original = Path(__file__).parents[1] / "demo" / "A.txt"
    assert original.read_text(encoding="utf-8").strip() == "Python basics"
