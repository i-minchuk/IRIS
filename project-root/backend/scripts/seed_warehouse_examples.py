"""Разовый сид примеров складских позиций с артикулами.

Проставляет артикулы существующим позициям и добавляет примеры
типовых монтажных материалов. Безопасен для повторного запуска:
существующие позиции (name, unit) пропускает.
"""
import asyncio
from datetime import datetime

from sqlalchemy import select

import app.models  # noqa: F401 — регистрация всех моделей для SQLAlchemy
from app.db.session import AsyncSessionLocal
from app.modules.srm.models import StockMove, WarehouseItem


async def main() -> None:
    async with AsyncSessionLocal() as db:
        # Артикулы для уже заведённых позиций
        existing_articles = {
            "Дюбель распорный 8х40": "ДР-8х40",
            "Дюбель распорный 8х40 (76436)": "76436",
            "Профиль направляющий ПН-27": "ПН-27",
        }
        result = await db.execute(select(WarehouseItem))
        items = list(result.scalars().all())
        for it in items:
            if it.name in existing_articles and not it.article:
                it.article = existing_articles[it.name]

        # Примеры типовых монтажных материалов (артикул, наименование, ед., остаток)
        examples = [
            ("СМ-35х25", "Саморез по металлу 3.5х25", "шт.", 5000),
            ("ВВГнг-3х2.5", "Кабель ВВГнг(А)-LS 3x2.5", "м", 300),
            ("АН-10х100", "Анкер распорный М10х100", "шт.", 400),
            ("ПС-50", "Профиль стоечный ПС-50х50", "шт.", 150),
            ("ЛМ-50", "Лента монтажная двусторонняя 50 мм", "шт.", 80),
            ("ХМ-25", "Хомут крепёжный 25 мм", "шт.", 600),
            ("ГВ-100", "Гвоздь строительный 100 мм", "шт.", 1000),
            ("ПП-60", "Подвес прямой 60х27", "шт.", 250),
        ]
        added = 0
        for article, name, unit, qty in examples:
            result = await db.execute(
                select(WarehouseItem).where(
                    WarehouseItem.name == name, WarehouseItem.unit == unit
                )
            )
            if result.scalar_one_or_none():
                continue
            item = WarehouseItem(
                name=name, article=article, unit=unit, quantity=qty
            )
            db.add(item)
            await db.flush()
            if qty > 0:
                db.add(
                    StockMove(
                        item_id=item.id,
                        change=qty,
                        balance_after=qty,
                        reason="create",
                        comment="Начальный остаток (пример)",
                        created_by="система",
                        created_at=datetime.utcnow(),
                    )
                )
            added += 1
        await db.commit()
        print(f"Готово: добавлено {added} примеров, артикулы проставлены.")


if __name__ == "__main__":
    asyncio.run(main())
