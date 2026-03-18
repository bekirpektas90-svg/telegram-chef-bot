import pytest
import os
from bot.database import Database

@pytest.fixture
def db(tmp_path):
    db_path = tmp_path / "test.db"
    database = Database(str(db_path))
    database.init()
    yield database
    database.close()

class TestIngredients:
    def test_add_ingredient(self, db):
        db.add_ingredient(123, "domates")
        items = db.get_ingredients(123)
        assert len(items) == 1
        assert items[0]["name"] == "domates"

    def test_add_ingredient_with_quantity(self, db):
        db.add_ingredient(123, "süt", "1 litre")
        items = db.get_ingredients(123)
        assert items[0]["quantity"] == "1 litre"

    def test_remove_ingredient(self, db):
        db.add_ingredient(123, "domates")
        removed = db.remove_ingredient(123, "domates")
        assert removed is True
        items = db.get_ingredients(123)
        assert len(items) == 0

    def test_remove_nonexistent_ingredient(self, db):
        removed = db.remove_ingredient(123, "elma")
        assert removed is False

    def test_get_ingredients_empty(self, db):
        items = db.get_ingredients(999)
        assert items == []

    def test_ingredients_per_user(self, db):
        db.add_ingredient(1, "elma")
        db.add_ingredient(2, "armut")
        assert len(db.get_ingredients(1)) == 1
        assert db.get_ingredients(1)[0]["name"] == "elma"

    def test_clear_ingredients(self, db):
        db.add_ingredient(123, "elma")
        db.add_ingredient(123, "armut")
        db.clear_ingredients(123)
        assert db.get_ingredients(123) == []

class TestChatHistory:
    def test_add_message(self, db):
        db.add_message(123, "user", "merhaba")
        history = db.get_chat_history(123)
        assert len(history) == 1
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "merhaba"

    def test_get_recent_history(self, db):
        for i in range(25):
            db.add_message(123, "user", f"mesaj {i}")
        history = db.get_chat_history(123, limit=20)
        assert len(history) == 20
        assert history[0]["content"] == "mesaj 5"

    def test_clear_history(self, db):
        db.add_message(123, "user", "test")
        db.clear_history(123)
        assert db.get_chat_history(123) == []

    def test_history_per_user(self, db):
        db.add_message(1, "user", "selam")
        db.add_message(2, "user", "merhaba")
        assert len(db.get_chat_history(1)) == 1
