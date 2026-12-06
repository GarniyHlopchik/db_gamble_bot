from unittest.mock import MagicMock
import pytest

from src.services.user_service import UserService

def test_register_user_creates_and_commits() -> None:
    db = MagicMock()
    service = UserService(db)
    service.users = MagicMock()
    service.users.create_user.return_value = MagicMock(id=1, tg_id=8298342920)

    user = service.register_user(tg_id = 8298342920)

    assert user != None
    assert user.id == 1
    assert user.tg_id == 8298342920

    service.users.create_user.assert_called_once_with(tg_id=8298342920)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)
