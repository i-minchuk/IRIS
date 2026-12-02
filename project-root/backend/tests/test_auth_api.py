"""Tests for auth API endpoints."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import UserCreate
from app.db.session import get_db


@pytest.fixture(scope="module")
def mock_db():
    from sqlalchemy.ext.asyncio import AsyncSession
    return MagicMock(spec=AsyncSession)


@pytest.fixture(scope="module")
def mock_user():
    user = MagicMock()
    user.id = 1
    user.email = "test@example.com"
    user.username = "testuser"
    user.full_name = "Test User"
    user.role = "engineer"
    user.is_active = True
    user.is_superuser = False
    user.hashed_password = "hashed_secret"
    user.telegram_chat_id = None
    user.birthdate = None
    user.totp_enabled = False
    user.totp_secret = None
    return user


@pytest.fixture
def client_with_auth(mock_db, mock_user):
    async def override_get_db():
        yield mock_db

    async def override_get_current_user():
        return mock_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_active_user] = override_get_current_user
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


class TestAuthRegister:
    """Tests for POST /auth/register."""

    def test_register_success(self, client_with_auth, mock_db):
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=None) as mock_get, \
                 patch.object(UserRepository, "create") as mock_create:
                mock_created = MagicMock()
                mock_created.id = 1
                mock_created.email = "new@example.com"
                mock_created.username = "newuser"
                mock_created.full_name = "New User"
                mock_created.role = "engineer"
                mock_created.is_active = True
                mock_created.telegram_chat_id = None
                mock_created.birthdate = None
                mock_created.totp_enabled = False
                mock_created.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
                mock_create.return_value = mock_created

                response = client.post(
                    "/api/v1/auth/register",
                    json={"email": "new@example.com", "password": "secret123", "full_name": "New User"},
                )
                assert response.status_code == 200
                data = response.json()
                assert data["email"] == "new@example.com"
                assert data["full_name"] == "New User"
                assert "hashed_password" not in data, "hashed_password must not be exposed in response"
                mock_get.assert_awaited_once_with(email="new@example.com")
                mock_create.assert_awaited_once()

    def test_register_duplicate_email(self, client_with_auth, mock_db, mock_user):
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=mock_user):
                response = client.post(
                    "/api/v1/auth/register",
                    json={"email": "test@example.com", "password": "secret123", "full_name": "Test User"},
                )
                assert response.status_code == 400
                assert "already exists" in response.json()["detail"]


class TestAuthLogin:
    """Tests for POST /auth/login."""

    def test_login_success(self, client_with_auth, mock_user):
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=mock_user), \
                 patch("app.modules.auth.router.security.verify_password", return_value=True), \
                 patch("app.modules.auth.router.security.create_access_token", return_value="access_123"), \
                 patch("app.modules.auth.router.security.create_refresh_token", return_value="refresh_456"):
                response = client.post(
                    "/api/v1/auth/login",
                    json={"email": "test@example.com", "password": "secret123"},
                )
                assert response.status_code == 200
                data = response.json()
                assert data["access_token"] == "access_123"
                assert data["refresh_token"] == "refresh_456"
                assert data["token_type"] == "bearer"

    def test_login_with_totp(self, client_with_auth, mock_user):
        mock_user.totp_enabled = True
        mock_user.totp_secret = "SECRET123"
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=mock_user), \
                 patch("app.modules.auth.router.security.verify_password", return_value=True), \
                 patch("app.modules.auth.router.verify_totp", return_value=True), \
                 patch("app.modules.auth.router.security.create_access_token", return_value="access_123"), \
                 patch("app.modules.auth.router.security.create_refresh_token", return_value="refresh_456"):
                response = client.post(
                    "/api/v1/auth/login?totp_token=123456",
                    json={"email": "test@example.com", "password": "secret123"},
                )
                assert response.status_code == 200
                data = response.json()
                assert data["access_token"] == "access_123"

    def test_login_totp_missing(self, client_with_auth, mock_user):
        mock_user.totp_enabled = True
        mock_user.totp_secret = "SECRET123"
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=mock_user), \
                 patch("app.modules.auth.router.security.verify_password", return_value=True):
                response = client.post(
                    "/api/v1/auth/login",
                    json={"email": "test@example.com", "password": "secret123"},
                )
                assert response.status_code == 401
                assert "TOTP" in response.json()["detail"]

    def test_login_wrong_password(self, client_with_auth, mock_user):
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=mock_user), \
                 patch("app.modules.auth.router.security.verify_password", return_value=False):
                response = client.post(
                    "/api/v1/auth/login",
                    json={"email": "test@example.com", "password": "wrong"},
                )
                assert response.status_code == 401
                assert "Incorrect" in response.json()["detail"]

    def test_login_user_not_found(self, client_with_auth):
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=None):
                response = client.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "secret123"},
                )
                assert response.status_code == 401


class TestAuthRefresh:
    """Tests for POST /auth/refresh."""

    def test_refresh_success(self, client_with_auth, mock_user):
        with client_with_auth as client:
            with patch("jwt.decode", return_value={"sub": "1", "type": "refresh"}), \
                 patch.object(UserRepository, "get_by_id", return_value=mock_user), \
                 patch("app.modules.auth.router.security.create_access_token", return_value="new_access"), \
                 patch("app.modules.auth.router.security.create_refresh_token", return_value="new_refresh"):
                response = client.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": "valid.refresh.token"},
                )
                assert response.status_code == 200
                data = response.json()
                assert data["access_token"] == "new_access"
                assert data["refresh_token"] == "new_refresh"

    def test_refresh_invalid_token(self, client_with_auth):
        with client_with_auth as client:
            import jwt
            with patch("jwt.decode", side_effect=jwt.InvalidTokenError("bad token")):
                response = client.post(
                    "/api/v1/auth/refresh",
                    json={"refresh_token": "bad.token"},
                )
                assert response.status_code == 401


class TestAuthMe:
    """Tests for GET /auth/me."""

    def test_me_returns_current_user(self, client_with_auth, mock_user):
        with client_with_auth as client:
            response = client.get("/api/v1/auth/me")
            assert response.status_code == 200
            data = response.json()
            assert data["email"] == mock_user.email
            assert data["id"] == mock_user.id


class TestForgotPassword:
    """Tests for POST /auth/forgot-password."""

    def test_forgot_password_success(self, client_with_auth, mock_user):
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=mock_user), \
                 patch("app.modules.auth.router.security.create_reset_token", return_value="reset_token_123"):
                response = client.post(
                    "/api/v1/auth/forgot-password",
                    json={"email": "test@example.com"},
                )
                assert response.status_code == 200
                data = response.json()
                # Почта не настроена в тестах — ссылка возвращается в ответе
                assert "сброс" in data["message"]
                assert "reset-password?token=reset_token_123" in data["reset_link"]

    def test_forgot_password_nonexistent_email(self, client_with_auth):
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=None):
                response = client.post(
                    "/api/v1/auth/forgot-password",
                    json={"email": "nobody@example.com"},
                )
                assert response.status_code == 200
                # Не раскрываем, существует ли email
                data = response.json()
                assert "message" in data


class TestResetPassword:
    """Tests for POST /auth/reset-password."""

    def test_reset_password_success(self, client_with_auth, mock_user):
        with client_with_auth as client:
            mock_user.reset_token = "valid_reset_token"
            mock_user.reset_token_expires = None
            with patch("app.modules.auth.router.security.verify_reset_token", return_value={"sub": "1"}), \
                 patch.object(UserRepository, "get_by_id", return_value=mock_user), \
                 patch("app.modules.auth.router.security.get_password_hash", return_value="new_hashed_pass"):
                response = client.post(
                    "/api/v1/auth/reset-password",
                    json={"token": "valid_reset_token", "new_password": "newpass123"},
                )
                assert response.status_code == 200
                data = response.json()
                assert "successfully" in data["message"].lower()

    def test_reset_password_invalid_token(self, client_with_auth):
        with client_with_auth as client:
            with patch("app.modules.auth.router.security.verify_reset_token", return_value=None):
                response = client.post(
                    "/api/v1/auth/reset-password",
                    json={"token": "bad_token", "new_password": "newpass123"},
                )
                assert response.status_code == 400
                assert "Invalid" in response.json()["detail"]

    def test_reset_password_expired_token(self, client_with_auth, mock_user):
        from datetime import datetime, timezone, timedelta
        with client_with_auth as client:
            mock_user.reset_token = "expired_token"
            mock_user.reset_token_expires = datetime.now(timezone.utc) - timedelta(minutes=1)
            with patch("app.modules.auth.router.security.verify_reset_token", return_value={"sub": "1"}), \
                 patch.object(UserRepository, "get_by_id", return_value=mock_user):
                response = client.post(
                    "/api/v1/auth/reset-password",
                    json={"token": "expired_token", "new_password": "newpass123"},
                )
                assert response.status_code == 400
                assert "expired" in response.json()["detail"].lower()


class TestAuthLoginOAuth2:
    """Tests for POST /auth/login/oauth2."""

    def test_login_oauth2_success(self, client_with_auth, mock_user):
        mock_user.totp_enabled = False
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=mock_user), \
                 patch("app.modules.auth.router.security.verify_password", return_value=True), \
                 patch("app.modules.auth.router.security.create_access_token", return_value="access_123"), \
                 patch("app.modules.auth.router.security.create_refresh_token", return_value="refresh_456"):
                response = client.post(
                    "/api/v1/auth/login/oauth2",
                    data={"username": "test@example.com", "password": "secret123"},
                )
                assert response.status_code == 200
                data = response.json()
                assert data["access_token"] == "access_123"
                assert data["token_type"] == "bearer"


class TestAuthUpdateMe:
    """Tests for PATCH /auth/users/me."""

    def test_update_me_email_conflict(self, client_with_auth, mock_user):
        existing = MagicMock()
        existing.id = 99
        existing.email = "taken@example.com"
        with client_with_auth as client:
            with patch.object(UserRepository, "get_by_email", return_value=existing):
                response = client.patch(
                    "/api/v1/auth/users/me",
                    json={"email": "taken@example.com"},
                )
                assert response.status_code == 409

    def test_update_me_password_short(self, client_with_auth, mock_user):
        with client_with_auth as client:
            with patch("app.modules.auth.router.security.verify_password", return_value=True):
                response = client.patch(
                    "/api/v1/auth/users/me",
                    json={"current_password": "oldpass", "new_password": "123"},
                )
                assert response.status_code == 400


class TestAuthTokens:
    """Tests for /auth/users/me/tokens."""

    def test_list_api_tokens(self, client_with_auth, mock_user):
        token = MagicMock()
        token.id = 1
        token.name = "ci"
        token.created_at = datetime.now(timezone.utc)
        token.last4 = "1234"
        result = MagicMock()
        result.scalars.return_value.all.return_value = [token]
        mock_db = MagicMock()
        mock_db.execute = AsyncMock(return_value=result)

        async def override_get_db():
            yield mock_db

        app.dependency_overrides[get_db] = override_get_db
        with client_with_auth as client:
            response = client.get("/api/v1/auth/users/me/tokens")
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]["name"] == "ci"
        app.dependency_overrides.pop(get_db, None)

    def test_create_api_token(self, client_with_auth, mock_user):
        result = MagicMock()
        result.scalars.return_value.all.return_value = []
        mock_db = MagicMock()
        mock_db.execute = AsyncMock(return_value=result)
        mock_db.add = MagicMock()
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()

        async def override_get_db():
            yield mock_db

        app.dependency_overrides[get_db] = override_get_db
        with client_with_auth as client:
            with patch("app.modules.auth.router.security.get_password_hash", return_value="hash"):
                response = client.post(
                    "/api/v1/auth/users/me/tokens", json={"name": "ci"}
                )
            assert response.status_code == 200
            data = response.json()
            assert data["name"] == "ci"
            assert data["token"].startswith("iris_")
        app.dependency_overrides.pop(get_db, None)


class TestAuthUsersAdmin:
    """Tests for admin-only /auth/users and /auth/users/{id}."""

    @pytest.fixture
    def admin_user(self, mock_user):
        mock_user.role = "admin"
        mock_user.is_superuser = True
        return mock_user

    @pytest.fixture
    def client_with_admin(self, admin_user):
        async def override_get_current_user():
            return admin_user

        async def override_get_db():
            from sqlalchemy.ext.asyncio import AsyncSession
            yield MagicMock(spec=AsyncSession)

        app.dependency_overrides[get_current_active_user] = override_get_current_user
        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)
        yield client
        app.dependency_overrides.clear()

    def test_list_users_forbidden_for_engineer(self, client_with_auth):
        with client_with_auth as client:
            response = client.get("/api/v1/auth/users")
            assert response.status_code == 403

    def test_list_users_admin(self, client_with_admin):
        with client_with_admin as client:
            with patch.object(UserRepository, "get_all", return_value=[]):
                response = client.get("/api/v1/auth/users")
                assert response.status_code == 200
                assert response.json() == []

    def test_update_user_admin(self, client_with_admin):
        target = MagicMock()
        target.id = 2
        target.email = "updated@example.com"
        target.full_name = "Updated"
        target.username = "updated"
        target.role = "engineer"
        target.is_active = True
        target.telegram_chat_id = None
        target.birthdate = None
        target.totp_enabled = False
        target.created_at = datetime.now(timezone.utc)
        with client_with_admin as client:
            with patch.object(UserRepository, "get_by_id", return_value=target), \
                 patch.object(UserRepository, "update", return_value=target):
                response = client.patch(
                    "/api/v1/auth/users/2",
                    json={"full_name": "Updated"},
                )
                assert response.status_code == 200
                assert response.json()["full_name"] == "Updated"


class TestAuthLogout:
    def test_logout(self, client_with_auth):
        with client_with_auth as client:
            response = client.post("/api/v1/auth/logout")
            assert response.status_code == 200
            assert "logged out" in response.json()["detail"].lower()


class TestAuth2FA:
    """Tests for /auth/2fa/* endpoints."""

    def test_setup_2fa(self, client_with_auth, mock_user):
        with client_with_auth as client:
            with patch("app.modules.auth.router.generate_totp_secret", return_value="SECRET"):
                response = client.post("/api/v1/auth/2fa/setup")
                assert response.status_code == 200
                data = response.json()
                assert data["secret"] == "SECRET"
                assert data["qr_code"].startswith("data:image")

    def test_verify_2fa(self, client_with_auth, mock_user):
        mock_user.totp_secret = "SECRET"
        with client_with_auth as client:
            with patch("app.modules.auth.router.verify_totp", return_value=True):
                response = client.post("/api/v1/auth/2fa/verify?token=123456")
                assert response.status_code == 200
                assert response.json()["status"] == "enabled"

    def test_disable_2fa(self, client_with_auth, mock_user):
        mock_user.totp_enabled = True
        mock_user.totp_secret = "SECRET"
        with client_with_auth as client:
            with patch("app.modules.auth.router.verify_totp", return_value=True):
                response = client.post("/api/v1/auth/2fa/disable?token=123456")
                assert response.status_code == 200
                assert response.json()["status"] == "disabled"

    def test_generate_recovery_codes(self, client_with_auth, mock_user):
        mock_user.totp_enabled = True
        result_mock = MagicMock()
        result_mock.scalar_one.return_value = mock_user
        result_mock.scalar_one_or_none.return_value = mock_user
        mock_db = MagicMock()
        mock_db.execute = AsyncMock(return_value=result_mock)
        mock_db.commit = AsyncMock()

        async def override_get_db():
            yield mock_db

        app.dependency_overrides[get_db] = override_get_db
        with client_with_auth as client:
            response = client.post("/api/v1/auth/2fa/recovery-codes")
            assert response.status_code == 200
            data = response.json()
            assert len(data["codes"]) == data["count"]
        app.dependency_overrides.pop(get_db, None)


class TestAuthAdminSettings:
    """Tests for /auth/admin/settings/ai-key."""

    @pytest.fixture
    def admin_user(self, mock_user):
        mock_user.role = "admin"
        mock_user.is_superuser = True
        return mock_user

    @pytest.fixture
    def client_with_admin(self, admin_user):
        async def override_get_current_user():
            return admin_user

        async def override_get_db():
            from sqlalchemy.ext.asyncio import AsyncSession
            yield MagicMock(spec=AsyncSession)

        app.dependency_overrides[get_current_active_user] = override_get_current_user
        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)
        yield client
        app.dependency_overrides.clear()

    def test_get_ai_key(self, client_with_admin):
        with client_with_admin as client:
            with patch("app.modules.auth.router.get_openai_api_key", new_callable=AsyncMock, return_value="sk-test"), \
                 patch("app.modules.auth.router.mask_openai_api_key", return_value="sk...test"):
                response = client.get("/api/v1/auth/admin/settings/ai-key")
                assert response.status_code == 200
                data = response.json()
                assert data["configured"] is True

    def test_update_ai_key(self, client_with_admin):
        with client_with_admin as client:
            with patch("app.modules.auth.router.set_openai_api_key", new_callable=AsyncMock, return_value="sk...new"), \
                 patch("app.modules.auth.router.is_openai_configured", new_callable=AsyncMock, return_value=True):
                response = client.post(
                    "/api/v1/auth/admin/settings/ai-key",
                    json={"openai_api_key": "sk-new-key"},
                )
                assert response.status_code == 200
                assert response.json()["configured"] is True
