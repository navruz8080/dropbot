"""
Назначение открытых боксов по ПВЗ всем посылкам, добавленным в БД после якорной посылки
(у кого ещё нет бокса, но указан ПВЗ). Статусы не смотрим.

Якорь — по треку или по id строки в packages.

Примеры:
  python assign_after_anchor_track.py --track 78994292887855
  python assign_after_anchor_track.py --package-id 12345
"""
import argparse
import asyncio
import sys

from services.admin_packages import assign_iu_packages_after_anchor_track


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--track", default=None, help="Трек якорной посылки")
    p.add_argument("--package-id", type=int, default=None, dest="package_id", help="Id строки packages якоря")
    args = p.parse_args()

    r = await assign_iu_packages_after_anchor_track(
        anchor_track=args.track,
        anchor_package_id=args.package_id,
    )
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(r.get("message", r))
    if not r.get("success"):
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
