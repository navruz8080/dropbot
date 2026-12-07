"""
Разовая сверка боксов по отсечке времени (когда посылка появилась в БД).

1) Из боксов, которые OPEN и созданы не раньше отсечки (новые боксы), убираются
   посылки с created_at раньше отсечки.
2) В боксы попадают только посылки без box_id с created_at >= отсечки (и с pvz_id).

Пример (11 апреля 2026, 12:50 локально / как в БД):
  python assign_orphan_boxes_once.py --cutoff "2026-04-11T12:50:00"

Для другой даты смените --cutoff.
"""
import argparse
import asyncio
import sys

from services.admin_packages import reconcile_boxes_after_cutoff


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument(
        "--cutoff",
        required=True,
        help='ISO datetime, напр. 2026-04-11T12:50:00 (посылки «с этого момента»)',
    )
    args = p.parse_args()

    r = await reconcile_boxes_after_cutoff(args.cutoff)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(r.get("message", r))
    if not r.get("success"):
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
