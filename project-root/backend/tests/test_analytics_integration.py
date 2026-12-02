"""Integration tests for analytics router endpoints."""

import pytest


@pytest.fixture(scope="module")
def analytics_db(client_with_project_db):
    return client_with_project_db


def test_dashboard_default(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/dashboard")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "kpis" in data
    assert "scorecard" in data
    assert "team" in data


def test_dashboard_periods(analytics_db):
    for period in ["today", "week", "month", "quarter", "year", "all", "invalid"]:
        resp = analytics_db.get(f"/api/v1/analytics/dashboard?period={period}")
        assert resp.status_code == 200, resp.text


def test_kpi_tiles(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/kpi")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "tiles" in data
    assert len(data["tiles"]) == 6


def test_portfolio(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/portfolio")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "items" in data


def test_trend_periods(analytics_db):
    for period in ["today", "week", "month", "quarter", "year"]:
        resp = analytics_db.get(f"/api/v1/analytics/trend?period={period}")
        assert resp.status_code == 200, resp.text
        assert "points" in resp.json()


def test_finance_summary(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/finance-summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "revenue_plan_m" in data


def test_shipments_calendar(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/shipments/calendar")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "week" in data
    assert "days" in data
    assert "pipeline" in data


def test_sparklines(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/sparklines")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "charts" in data
    assert len(data["charts"]) == 4


def test_alerts(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/alerts")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "alerts" in data


def test_tender_pipeline(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/tender-pipeline")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "stages" in data
    assert "win_rate" in data


def test_documents_by_project(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/documents-by-project")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "projects" in data


def test_action_items(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/action-items")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "items" in data


def test_production_sqcdp(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/production-sqcdp")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "pillars" in data
    assert len(data["pillars"]) == 5


def test_team_time_tracking(analytics_db):
    for period in ["today", "week", "month", "quarter", "year", "all"]:
        resp = analytics_db.get(f"/api/v1/analytics/time-tracking/team?period={period}")
        assert resp.status_code == 200, resp.text
        assert isinstance(resp.json(), list)


def test_department_load(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/department-load")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "departments" in data


def test_escalations_report(analytics_db):
    resp = analytics_db.get("/api/v1/analytics/escalations")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "items" in data
    assert "total_escalations" in data
