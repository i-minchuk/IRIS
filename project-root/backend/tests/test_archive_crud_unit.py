"""Direct unit tests for archive CRUD with a mocked AsyncSession."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.crud import archive as archive_crud
from app.models.archive import ArchiveConstruction, ArchiveEntry, ArchiveMaterial


def _result(scalar_one_or_none=None, scalars=None, scalar=0, all_data=None):
    r = MagicMock()
    r.scalar_one_or_none.return_value = scalar_one_or_none
    r.scalar.return_value = scalar
    r.unique.return_value.scalar_one_or_none.return_value = scalar_one_or_none
    r.unique.return_value.scalars.return_value.all.return_value = scalars or []
    r.scalars.return_value.all.return_value = scalars or []
    r.all.return_value = all_data or []
    return r


def _entry(entry_id=None):
    e = ArchiveEntry(
        project_id=1,
        entry_type="note",
        source_table="documents",
        source_id=uuid4(),
        title="Title",
        description="Desc",
    )
    e.id = entry_id or uuid4()
    return e


def _material(material_id=None):
    m = ArchiveMaterial(project_id=1, material_type="steel", name="Steel")
    m.id = material_id or uuid4()
    return m


def _construction(construction_id=None):
    c = ArchiveConstruction(
        project_id=1, name="Foundation", construction_type="concrete"
    )
    c.id = construction_id or uuid4()
    return c


@pytest.fixture
def db():
    d = AsyncMock()
    d.add = MagicMock()
    d.commit = AsyncMock()
    d.rollback = AsyncMock()
    d.refresh = AsyncMock()
    d.delete = AsyncMock()
    d.execute = AsyncMock()
    d.get = AsyncMock(return_value=None)
    return d


@pytest.mark.asyncio
async def test_create_entry(db):
    entry = await archive_crud.create_entry(
        db,
        project_id=1,
        entry_type="note",
        source_table="documents",
        source_id=uuid4(),
        title="T",
    )
    assert entry is not None
    db.add.assert_called_once()


@pytest.mark.asyncio
async def test_get_entry(db):
    entry = _entry()
    db.execute.return_value = _result(scalar_one_or_none=entry)
    got = await archive_crud.get_entry(db, entry.id)
    assert got is entry


@pytest.mark.asyncio
async def test_update_entry(db):
    entry = _entry()
    db.get.return_value = entry
    updated = await archive_crud.update_entry(db, entry.id, title="New")
    assert updated.title == "New"


@pytest.mark.asyncio
async def test_update_entry_not_found(db):
    db.get.return_value = None
    assert await archive_crud.update_entry(db, uuid4(), title="New") is None


@pytest.mark.asyncio
async def test_list_entries(db):
    entry = _entry()
    db.execute.side_effect = [
        _result(scalar=1),
        _result(scalars=[entry]),
    ]
    entries, total = await archive_crud.list_entries(db, project_id=1)
    assert total == 1
    assert entries == [entry]


@pytest.mark.asyncio
async def test_search(db):
    entry = _entry()
    material = _material()
    construction = _construction()
    db.execute.side_effect = [
        _result(scalars=[entry]),
        _result(scalars=[material]),
        _result(scalars=[construction]),
    ]
    entries, materials, constructions = await archive_crud.search(db, 1, "query")
    assert entries == [entry]
    assert materials == [material]
    assert constructions == [construction]


@pytest.mark.asyncio
async def test_material_crud(db):
    material = _material()
    db.get.return_value = material
    created = await archive_crud.create_material(db, 1, "steel", "Steel")
    assert created is not None

    updated = await archive_crud.update_material(db, material.id, name="New")
    assert updated.name == "New"

    assert await archive_crud.delete_material(db, material.id) is True
    db.get.return_value = None
    assert await archive_crud.delete_material(db, uuid4()) is False


@pytest.mark.asyncio
async def test_construction_crud(db):
    construction = _construction()
    db.get.return_value = construction
    created = await archive_crud.create_construction(db, 1, "Foundation", "concrete")
    assert created is not None

    updated = await archive_crud.update_construction(
        db, construction.id, name="New"
    )
    assert updated.name == "New"

    assert await archive_crud.delete_construction(db, construction.id) is True
    db.get.return_value = None
    assert await archive_crud.delete_construction(db, uuid4()) is False


@pytest.mark.asyncio
async def test_pin_unpin_and_soft_delete(db):
    entry = _entry()
    db.get.return_value = entry
    assert await archive_crud.pin_entry(db, entry.id) is entry
    assert entry.is_pinned is True
    assert await archive_crud.unpin_entry(db, entry.id) is entry
    assert entry.is_pinned is False
    assert await archive_crud.soft_delete_entry(db, entry.id) is True
    assert entry.is_deleted is True


@pytest.mark.asyncio
async def test_get_statistics(db):
    db.execute.side_effect = [
        _result(scalar=5),  # total
        _result(all_data=[("note", 3), ("event", 2)]),  # by_type
        _result(all_data=[(datetime(2025, 1, 1, tzinfo=timezone.utc),)]),  # months
        _result(scalar=10),  # materials
        _result(scalar=4),  # constructions
    ]
    stats = await archive_crud.get_statistics(db, 1)
    assert stats["total_entries"] == 5
    assert stats["materials_count"] == 10


@pytest.mark.asyncio
async def test_link_entries(db):
    entry = _entry()
    db.get.return_value = entry
    related = uuid4()
    result = await archive_crud.link_entries(db, entry.id, [related])
    assert result is entry
    assert related in entry.related_entry_ids
