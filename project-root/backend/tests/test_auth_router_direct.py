"""Direct async tests for auth/router endpoints (fast, no TestClient)."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException, Request, Response

from app.modules.auth.router import (
    AIKeyUpdate,
    create_api_token,
    disable_2fa,
    forgot_password,
    get_ai_key,
    link_telegram,
    list_users,
    login_json,
    logout,
    read_users_me,
    register,
    reset_password,
    revoke_api_token,
    setup_2fa,
    update_ai_key,
    update_user,
    update_users_me,
    verify_2fa_setup,
)
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import (
    ApiTokenCreate,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    ResetPasswordRequest,
    UserCreate,
    UserMeUpdate,
    UserUpdate,
)


def _mock_user(**kwargs):
    user = MagicMock()
    user.id = kwargs.get("id", 1)
    user.email = kwargs.get("email", "test@example.com")
    user.username = kwargs.get("username", "testuser")
    user.full_name = kwargs.get("full_name", "Test User")
    user.role = kwargs.get("role", "engineer")
    user.is_active = True
    user.is_superuser = kwargs.get("is_superuser", False)
    user.hashed_password = kwargs.get("hashed_password", "hashed")
    user.totp_enabled = kwargs.get("totp_enabled", False)
    user.totp_secret = kwargs.get("totp_secret", None)
    user.telegram_chat_id = kwargs.get("telegram_chat_id", None)
    user.birthdate = None
    user.created_at = datetime.now(timezone.utc)
    return user


def _mock_db():
    return AsyncMock()


def _result_mock(items=None, scalar=None):
    result = MagicMock()
    result.scalars.return_value.all.return_value = items or []
    result.scalar_one_or_none.return_value = scalar
    result.scalar_one.return_value = scalar
    result.scalar.return_value = scalar
    result.unique.return_value = result
    return result


def _request_with_query(**params):
    req = MagicMock(spec=Request)
    req.query_params = params
    req.cookies = {}
    return req


@pytest.mark.asyncio
async def test_register_duplicate_email():
    db = _mock_db()
    existing = _mock_user()
    with patch.object(UserRepository, "get_by_email", return_value=existing):
        with pytest.raises(HTTPException) as exc_info:
            await register(
                request=_request_with_query(),
                db=db,
                user_in=UserCreate(email="test@example.com", password="secret"),
            )
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_login_json_success():
    db = _mock_db()
    user = _mock_user(totp_enabled=False)
    with patch.object(UserRepository, "get_by_email", return_value=user), \
         patch("app.modules.auth.router.security.verify_password", return_value=True), \
         patch("app.modules.auth.router.security.create_access_token", return_value="a"), \
         patch("app.modules.auth.router.security.create_refresh_token", return_value="r"):
        result = await login_json(
            request=_request_with_query(response_type="json"),
            db=db,
            response=MagicMock(spec=Response),
            login_data=LoginRequest(email="test@example.com", password="secret"),
        )
    assert result["access_token"] == "a"
    assert result["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_read_users_me():
    user = _mock_user()
    result = await read_users_me(request=_request_with_query(), current_user=user)
    assert result == user


@pytest.mark.asyncio
async def test_update_me_email_conflict():
    db = _mock_db()
    existing = _mock_user(id=99)
    current = _mock_user(id=1)
    with patch.object(UserRepository, "get_by_email", return_value=existing):
        with pytest.raises(HTTPException) as exc_info:
            await update_users_me(
                request=_request_with_query(),
                updates=UserMeUpdate(email="taken@example.com"),
                db=db,
                current_user=current,
            )
    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_link_telegram():
    db = _mock_db()
    user = _mock_user()
    result = await link_telegram(chat_id="123", current_user=user, db=db)
    assert result["status"] == "linked"


@pytest.mark.asyncio
async def test_create_api_token():
    db = _mock_db()
    user = _mock_user()
    result_mock = _result_mock(items=[])
    db.execute = AsyncMock(return_value=result_mock)
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    with patch("app.modules.auth.router.security.get_password_hash", return_value="hash"):
        result = await create_api_token(
            request=_request_with_query(),
            data=ApiTokenCreate(name="ci"),
            current_user=user,
            db=db,
        )
    assert result.name == "ci"
    assert result.token.startswith("iris_")


@pytest.mark.asyncio
async def test_revoke_api_token():
    db = _mock_db()
    token = MagicMock()
    token.is_active = True
    db.execute = AsyncMock(return_value=_result_mock(scalar=token))
    db.commit = AsyncMock()
    user = _mock_user()
    result = await revoke_api_token(
        request=_request_with_query(), token_id="1", current_user=user, db=db
    )
    assert result["status"] == "revoked"


@pytest.mark.asyncio
async def test_list_users_forbidden():
    db = _mock_db()
    user = _mock_user(role="engineer")
    with pytest.raises(HTTPException) as exc_info:
        await list_users(request=_request_with_query(), db=db, current_user=user)
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_list_users_admin():
    db = _mock_db()
    admin = _mock_user(role="admin", is_superuser=True)
    with patch.object(UserRepository, "get_all", return_value=[]):
        result = await list_users(request=_request_with_query(), db=db, current_user=admin)
    assert result == []


@pytest.mark.asyncio
async def test_update_user_admin():
    db = _mock_db()
    admin = _mock_user(role="admin", is_superuser=True)
    target = _mock_user(id=2)
    target.full_name = "New"
    with patch.object(UserRepository, "get_by_id", return_value=target), \
         patch.object(UserRepository, "update", return_value=target):
        result = await update_user(
            request=_request_with_query(),
            user_id=2,
            updates=UserUpdate(full_name="New"),
            db=db,
            current_user=admin,
        )
    assert result.full_name == "New"


@pytest.mark.asyncio
async def test_logout():
    req = _request_with_query()
    req.cookies = {"session_id": "sid"}
    resp = MagicMock(spec=Response)
    result = await logout(request=req, response=resp)
    assert "logged out" in result["detail"].lower()


@pytest.mark.asyncio
async def test_setup_2fa():
    db = _mock_db()
    user = _mock_user()
    db.commit = AsyncMock()
    with patch("app.modules.auth.router.generate_totp_secret", return_value="SECRET"):
        result = await setup_2fa(current_user=user, db=db)
    assert result["secret"] == "SECRET"


@pytest.mark.asyncio
async def test_verify_2fa():
    db = _mock_db()
    user = _mock_user(totp_secret="SECRET")
    db.commit = AsyncMock()
    with patch("app.modules.auth.router.verify_totp", return_value=True):
        result = await verify_2fa_setup(token="123456", current_user=user, db=db)
    assert result["status"] == "enabled"


@pytest.mark.asyncio
async def test_disable_2fa():
    db = _mock_db()
    user = _mock_user(totp_enabled=True, totp_secret="SECRET")
    db.commit = AsyncMock()
    with patch("app.modules.auth.router.verify_totp", return_value=True):
        result = await disable_2fa(token="123456", current_user=user, db=db)
    assert result["status"] == "disabled"


@pytest.mark.asyncio
async def test_forgot_password_nonexistent():
    db = _mock_db()
    with patch.object(UserRepository, "get_by_email", return_value=None):
        result = await forgot_password(
            request=_request_with_query(),
            db=db,
            data=ForgotPasswordRequest(email="nobody@example.com"),
        )
    assert "If the email exists" in result.message


@pytest.mark.asyncio
async def test_reset_password_invalid_token():
    db = _mock_db()
    with patch("app.modules.auth.router.security.verify_reset_token", return_value=None):
        with pytest.raises(HTTPException) as exc_info:
            await reset_password(
                request=_request_with_query(),
                db=db,
                data=ResetPasswordRequest(token="bad", new_password="newpass"),
            )
    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_get_ai_key_admin():
    db = _mock_db()
    admin = _mock_user(role="admin", is_superuser=True)
    with patch("app.modules.auth.router.get_openai_api_key", new_callable=AsyncMock, return_value="sk-test"), \
         patch("app.modules.auth.router.mask_openai_api_key", return_value="sk..."):
        result = await get_ai_key(request=_request_with_query(), db=db, current_user=admin)
    assert result["configured"] is True


@pytest.mark.asyncio
async def test_update_ai_key_admin():
    db = _mock_db()
    admin = _mock_user(role="admin", is_superuser=True)
    with patch("app.modules.auth.router.set_openai_api_key", new_callable=AsyncMock, return_value="sk..."), \
         patch("app.modules.auth.router.is_openai_configured", new_callable=AsyncMock, return_value=True):
        result = await update_ai_key(
            request=_request_with_query(),
            data=AIKeyUpdate(openai_api_key="sk-new"),
            db=db,
            current_user=admin,
        )
    assert result["configured"] is True
