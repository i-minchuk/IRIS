"""Direct unit tests for variables router functions."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.modules.auth.models import User
from app.modules.variables.router import (
    create_variable,
    list_variables,
    substitute_variable,
    update_variable,
)
from app.modules.variables.models import Variable
from app.modules.variables.schemas import (
    VariableCreate,
    VariableSubstitute,
    VariableUpdate,
)


def _user(user_id=1):
    return User(
        id=user_id,
        email="u@test.com",
        username="u",
        hashed_password="x",
        full_name="U",
        role="engineer",
        is_active=True,
        is_superuser=False,
    )


def _var(var_id=1, key="k", value="v"):
    v = Variable(
        scope="global",
        key=key,
        value=value,
        is_computed=False,
    )
    v.id = var_id
    return v


def _result(scalar_one_or_none=None, scalars=None, scalar=0):
    r = MagicMock()
    r.scalar_one_or_none.return_value = scalar_one_or_none
    r.scalar.return_value = scalar
    r.scalars.return_value.all.return_value = scalars or []
    return r


@pytest.fixture
def db():
    d = AsyncMock()
    d.execute = AsyncMock()
    d.scalar = AsyncMock(return_value=1)
    d.add = MagicMock()
    d.commit = AsyncMock()

    def _refresh(obj):
        if getattr(obj, "id", None) is None:
            obj.id = 1

    d.refresh = AsyncMock(side_effect=_refresh)
    return d


@pytest.mark.asyncio
async def test_list_variables(db):
    db.execute.return_value = _result(scalars=[_var()])
    db.scalar.return_value = 1
    result = await list_variables(
        scope=None, project_id=None, page=1, page_size=20, db=db, current_user=_user()
    )
    assert result.total == 1


@pytest.mark.asyncio
async def test_create_variable(db):
    data = VariableCreate(
        scope="global", key="x", value="1", default_value="0"
    )
    result = await create_variable(
        data=data, db=db, current_user=_user()
    )
    assert result.key == "x"


@pytest.mark.asyncio
async def test_update_variable(db):
    var = _var(value="old")
    db.execute.return_value = _result(scalar_one_or_none=var)
    data = VariableUpdate(value="new", reason="test", triggered_by="user")
    result = await update_variable(
        1, data=data, db=db, current_user=_user()
    )
    assert result.value == "new"


@pytest.mark.asyncio
async def test_update_variable_not_found(db):
    db.execute.return_value = _result(scalar_one_or_none=None)
    with pytest.raises(HTTPException):
        await update_variable(
            1, data=VariableUpdate(), db=db, current_user=_user()
        )


@pytest.mark.asyncio
async def test_substitute_variable(db):
    var = _var(key="name", value="World")
    db.execute.return_value = _result(scalar_one_or_none=var)
    data = VariableSubstitute(template="Hello {{name}}!")
    result = await substitute_variable(
        1, data=data, db=db, current_user=_user()
    )
    assert result.substituted == "Hello World!"


@pytest.mark.asyncio
async def test_substitute_variable_not_found(db):
    db.execute.return_value = _result(scalar_one_or_none=None)
    with pytest.raises(HTTPException):
        await substitute_variable(
            1, data=VariableSubstitute(template="x"), db=db, current_user=_user()
        )
