"""Unit tests for app.core.security."""
from datetime import timedelta

import jwt
import pytest

from app.core import security
from app.core.config import settings


def test_verify_password():
    hashed = security.get_password_hash("secret")
    assert security.verify_password("secret", hashed) is True
    assert security.verify_password("wrong", hashed) is False


def test_create_access_token():
    token = security.create_access_token({"sub": "1"}, expires_delta=timedelta(minutes=5))
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
        audience=security.JWT_AUDIENCE,
        issuer=security.JWT_ISSUER,
    )
    assert payload["sub"] == "1"
    assert payload["type"] == "access"
    assert payload["iss"] == security.JWT_ISSUER
    assert payload["aud"] == security.JWT_AUDIENCE


def test_create_refresh_token():
    token = security.create_refresh_token({"sub": "1"})
    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
        audience=security.JWT_AUDIENCE,
        issuer=security.JWT_ISSUER,
    )
    assert payload["type"] == "refresh"


def test_create_reset_token():
    token = security.create_reset_token({"sub": "1"})
    payload = security.verify_reset_token(token)
    assert payload is not None
    assert payload["type"] == "reset"
    assert payload["sub"] == "1"


def test_verify_reset_token_rejects_access_token():
    access_token = security.create_access_token({"sub": "1"}, expires_delta=timedelta(minutes=5))
    assert security.verify_reset_token(access_token) is None


def test_verify_reset_token_invalid():
    assert security.verify_reset_token("not.a.token") is None
