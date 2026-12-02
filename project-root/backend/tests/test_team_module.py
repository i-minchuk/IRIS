"""Tests for team/employees module integration."""

from unittest.mock import AsyncMock, MagicMock


class TestTeamEndpoints:
    """Tests for team-related API endpoints."""

    def test_leaderboard_sorted_by_rank(self, client_with_auth):
        """Leaderboard should be sorted by rank ascending."""
        with client_with_auth as client:
            from app.modules.gamification.router import get_service
            from app.modules.gamification.service import GamificationService

            mock_service = MagicMock(spec=GamificationService)
            mock_service.get_leaderboard = AsyncMock(
                return_value=[
                    {
                        "user_id": 1,
                        "username": "first",
                        "full_name": "First",
                        "score": 100,
                        "rank": 1,
                    },
                    {
                        "user_id": 2,
                        "username": "second",
                        "full_name": "Second",
                        "score": 50,
                        "rank": 2,
                    },
                ]
            )

            async def override_service():
                return mock_service

            from app.main import app

            original_overrides = dict(app.dependency_overrides)
            app.dependency_overrides[get_service] = override_service

            try:
                response = client.get("/api/v1/gamification/leaderboard")
                assert response.status_code == 200
                data = response.json()
                assert data[0]["rank"] == 1
                assert data[1]["rank"] == 2
            finally:
                app.dependency_overrides = original_overrides


class TestCalendarBirthdays:
    """Tests for calendar birthday endpoint."""

    def test_calendar_birthdays_returns_data(self, client_with_auth, mock_db):
        """Calendar birthdays API returns a list."""
        from datetime import date as date_type
        from unittest.mock import MagicMock

        user = MagicMock()
        user.id = 7
        user.full_name = "Иван Иванов"
        user.username = "ivanov"
        user.email = "ivanov@example.com"
        user.role = "engineer"
        user.birthdate = date_type(1990, 5, 15)

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [user]
        mock_db.execute.return_value = mock_result

        with client_with_auth as client:
            response = client.get("/api/v1/calendar/birthdays")
            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)
            assert len(data) == 1
            assert data[0]["id"] == "user-7"
            assert data[0]["name"] == "Иван Иванов"
            assert data[0]["date"] == "05-15"
            assert data[0]["role"] == "engineer"

    def test_calendar_birthdays_requires_auth(self, client):
        """Calendar birthdays API should require authentication."""
        response = client.get("/api/v1/calendar/birthdays")
        assert response.status_code in (401, 403)

    def test_calendar_events_include_birthday_type(self, client_with_auth, mock_db):
        """Calendar events API should return a list."""
        from unittest.mock import MagicMock

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_db.execute.return_value = mock_result

        with client_with_auth as client:
            response = client.get("/api/v1/calendar/events")
            assert response.status_code == 200
            data = response.json()
            assert isinstance(data, list)


class TestAdminDashboard:
    """Tests for admin dashboard API endpoints."""

    def test_admin_audit_api_returns_data(self, client_with_auth, mock_db, mock_user):
        """Admin audit API should return structured data."""
        # Properly mock the database result chain
        from unittest.mock import MagicMock

        from app.main import app
        from app.modules.auth.deps import get_current_active_user

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = []
        mock_result.scalar.return_value = 0
        mock_db.execute.return_value = mock_result

        admin_user = MagicMock()
        admin_user.id = 1
        admin_user.email = "admin@example.com"
        admin_user.full_name = "Admin User"
        admin_user.role = "admin"
        admin_user.is_active = True
        admin_user.is_superuser = True

        async def override_admin():
            return admin_user

        app.dependency_overrides[get_current_active_user] = override_admin
        try:
            with client_with_auth as client:
                response = client.get("/api/v1/audit")
                assert response.status_code == 200
        finally:
            app.dependency_overrides.pop(get_current_active_user, None)
            data = response.json()
            assert "items" in data
            assert "total" in data
            assert data["items"] == []
            assert data["total"] == 0

    def test_admin_audit_api_requires_auth(self, client):
        """Admin audit API should require authentication."""
        response = client.get("/api/v1/audit")
        assert response.status_code in (401, 403)
