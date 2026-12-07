"""
Снять все посылки с открытых боксов (OPEN): обнулить box_id, очистить box_items.

  python clear_open_boxes.py
"""
import asyncio
import sys

from services.admin_packages import clear_all_packages_from_open_boxes


async def main() -> None:
    r = await clear_all_packages_from_open_boxes()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(r.get("message", r))


if __name__ == "__main__":
    asyncio.run(main())
