"""Сводка админки Mini App: статистика и рефералы."""
from sqlalchemy import text as sql_text

from database.db import async_session

# Тот же источник, что рейтинг в Mini App: 5% веса выданных посылок приглашённых.
# Таблица referrals заполнялась не всегда и содержит старые начисления по заказам.
ISSUED_REF_BONUS_SQL = """
CASE
    WHEN UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
         AND COALESCE(p.weight, 0) > 0
    THEN ROUND((p.weight * 0.05)::numeric, 2)
    ELSE 0
END
"""


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def fill_issued_months(rows, current_month: str) -> list:
    """Месяцы выдачи от первой записи до текущего, новые сверху. Пустые месяцы — 0."""
    by = {}
    for row in rows or []:
        key = str(row[0] or "")
        if len(key) == 7 and key[4] == "-" and key[:4].isdigit() and key[5:7].isdigit():
            month_n = int(key[5:7])
            if 1 <= month_n <= 12:
                count = int(row[2] or 0) if len(row) > 2 else 0
                by[key] = (round(_num(row[1]), 1), count)
    end = str(current_month or "")
    if not (len(end) == 7 and end[4] == "-" and end[:4].isdigit() and end[5:7].isdigit()):
        end = max(by) if by else ""
    if not end or not (1 <= int(end[5:7]) <= 12):
        return []
    start = min(by) if by else end
    if start > end:
        start = end
    year, month = int(start[:4]), int(start[5:7])
    end_year, end_month = int(end[:4]), int(end[5:7])
    out = []
    guard = 0
    while (year < end_year or (year == end_year and month <= end_month)) and guard < 240:
        key = f"{year:04d}-{month:02d}"
        kg, count = by.get(key, (0.0, 0))
        out.append({"month": key, "kg": kg, "count": count})
        month += 1
        if month == 13:
            month = 1
            year += 1
        guard += 1
    out.reverse()
    return out


def _iso(dt):
    if dt is None:
        return None
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return str(dt)


def _hours_payload(rows, extra_keys=()):
    extra = {k: 0 for k in extra_keys}
    by_h = {}
    for r in rows or []:
        item = {"hour": int(r[0]), "n": int(r[1] or 0), **extra}
        for i, k in enumerate(extra_keys, start=2):
            if len(r) > i:
                item[k] = int(r[i] or 0)
        by_h[int(r[0])] = item
    return [{"hour": h, "n": 0, **extra, **by_h.get(h, {})} for h in range(24)]


def _peak_hour(hours, key="n"):
    if not hours:
        return None
    peak = max(hours, key=lambda h: h.get(key) or 0)
    return int(peak["hour"]) if peak.get(key) else None


_HOUR_BUCKETS_SQL = """
WITH hours AS (
  SELECT generate_series(0, 23) AS hour
),
hits AS (
  SELECT
    EXTRACT(HOUR FROM timezone('Asia/Dushanbe', {ts}::timestamptz))::int AS hour,
    COUNT(*) AS n
  FROM {table}
  WHERE {ts} IS NOT NULL
    {period}
  GROUP BY 1
)
SELECT hours.hour, COALESCE(hits.n, 0)
FROM hours
LEFT JOIN hits ON hits.hour = hours.hour
ORDER BY hours.hour
"""

_PERIOD_14D = "AND {ts} >= NOW() - interval '14 days'"

_VISIT_HOURS_SQL = """
WITH hours AS (
  SELECT generate_series(0, 23) AS hour
),
hits AS (
  SELECT
    EXTRACT(HOUR FROM timezone('Asia/Dushanbe', created_at))::int AS hour,
    COUNT(*) AS visits,
    COUNT(*) FILTER (WHERE source = 'bot') AS bot,
    COUNT(*) FILTER (WHERE source = 'miniapp') AS miniapp,
    COUNT(DISTINCT user_id) AS uniques
  FROM user_visits
  WHERE {where}
  GROUP BY 1
)
SELECT
  hours.hour,
  COALESCE(hits.visits, 0),
  COALESCE(hits.bot, 0),
  COALESCE(hits.miniapp, 0),
  COALESCE(hits.uniques, 0)
FROM hours
LEFT JOIN hits ON hits.hour = hours.hour
ORDER BY hours.hour
"""

_VISIT_TODAY = """
timezone('Asia/Dushanbe', created_at)::date
  = timezone('Asia/Dushanbe', now())::date
"""
_VISIT_14D = "created_at >= NOW() - interval '14 days'"


def _visit_hours(rows):
    hours = _hours_payload(rows, extra_keys=("bot", "miniapp", "unique"))
    for h in hours:
        h["visits"] = h["n"]
    return hours


async def get_admin_stats() -> dict:
    """Три вопроса: что лежит сейчас, что случилось сегодня, как шло по дням.

    Приёмка в Иу и выдача берутся из истории статуса, а не из даты
    последнего изменения строки. Заказы в сводку не входят.
    """
    live = ("AWAITING_IU", "IU_STOCK", "IN_TRANSIT", "AT_PVZ", "READY_FOR_PICKUP")
    async with async_session() as session:
        totals = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                      COUNT(*) AS packages,
                      COUNT(*) FILTER (WHERE status = 'ISSUED') AS issued_count,
                      COUNT(*) FILTER (WHERE status = 'AWAITING_IU') AS awaiting_iu,
                      COUNT(*) FILTER (WHERE status = 'IU_STOCK') AS iu_now,
                      COUNT(*) FILTER (WHERE status = 'IN_TRANSIT') AS in_transit,
                      COUNT(*) FILTER (WHERE status = 'AT_PVZ') AS at_pvz,
                      COUNT(*) FILTER (WHERE status = 'READY_FOR_PICKUP') AS ready_now,
                      COALESCE(SUM(weight) FILTER (WHERE status = 'ISSUED'), 0) AS issued_kg
                    FROM (
                      SELECT UPPER(TRIM(COALESCE(status, ''))) AS status, weight
                      FROM packages
                    ) p
                    """
                )
            )
        ).first()
        users = await session.scalar(sql_text("SELECT COUNT(*) FROM users")) or 0

        today_row = (
            await session.execute(
                sql_text(
                    """
                    WITH bounds AS (
                      SELECT timezone('Asia/Dushanbe', now())::date AS today
                    )
                    SELECT
                      (
                        SELECT COUNT(DISTINCT package_id)
                        FROM package_history, bounds
                        WHERE status = 'IU_STOCK'
                          AND timezone('Asia/Dushanbe', timestamp::timestamptz)::date = bounds.today
                      ),
                      (
                        SELECT COUNT(DISTINCT package_id)
                        FROM package_history, bounds
                        WHERE status = 'ISSUED'
                          AND timezone('Asia/Dushanbe', timestamp::timestamptz)::date = bounds.today
                      ),
                      (
                        SELECT COUNT(*)
                        FROM packages, bounds
                        WHERE created_at IS NOT NULL
                          AND timezone('Asia/Dushanbe', created_at::timestamptz)::date = bounds.today
                      ),
                      (
                        SELECT COUNT(*)
                        FROM users, bounds
                        WHERE created_at IS NOT NULL
                          AND timezone('Asia/Dushanbe', created_at::timestamptz)::date = bounds.today
                      )
                    """
                )
            )
        ).first()

        daily_rows = (
            await session.execute(
                sql_text(
                    """
                    WITH days AS (
                      SELECT generate_series(
                        (timezone('Asia/Dushanbe', now()))::date - 29,
                        (timezone('Asia/Dushanbe', now()))::date,
                        interval '1 day'
                      )::date AS day
                    ),
                    created AS (
                      SELECT
                        timezone('Asia/Dushanbe', created_at::timestamptz)::date AS day,
                        COUNT(*) AS n
                      FROM packages
                      WHERE created_at IS NOT NULL
                        AND created_at >= NOW() - interval '40 days'
                      GROUP BY 1
                    ),
                    issued AS (
                      SELECT
                        timezone('Asia/Dushanbe', first_at::timestamptz)::date AS day,
                        COUNT(*) AS n
                      FROM (
                        SELECT DISTINCT ON (package_id)
                          package_id,
                          timestamp AS first_at
                        FROM package_history
                        WHERE status = 'ISSUED'
                        ORDER BY package_id, timestamp
                      ) first_issue
                      WHERE first_at >= NOW() - interval '40 days'
                      GROUP BY 1
                    )
                    SELECT
                      to_char(days.day, 'YYYY-MM-DD'),
                      COALESCE(created.n, 0),
                      COALESCE(issued.n, 0)
                    FROM days
                    LEFT JOIN created ON created.day = days.day
                    LEFT JOIN issued ON issued.day = days.day
                    ORDER BY days.day
                    """
                )
            )
        ).fetchall()

        issued_month_rows = (
            await session.execute(
                sql_text(
                    """
                    SELECT
                      to_char(
                        timezone('Asia/Dushanbe', h.first_at::timestamptz),
                        'YYYY-MM'
                      ) AS month,
                      COALESCE(SUM(COALESCE(p.weight, 0)), 0) AS kg,
                      COUNT(*) AS n
                    FROM (
                      SELECT DISTINCT ON (package_id)
                        package_id,
                        timestamp AS first_at
                      FROM package_history
                      WHERE status = 'ISSUED'
                      ORDER BY package_id, timestamp
                    ) h
                    JOIN packages p ON p.id = h.package_id
                    GROUP BY 1
                    ORDER BY 1
                    """
                )
            )
        ).fetchall()
        current_month = await session.scalar(
            sql_text("SELECT to_char(timezone('Asia/Dushanbe', now()), 'YYYY-MM')")
        )

        visits_today = 0
        visitors_today = 0
        hours_rows = []
        hours_today_rows = []
        try:
            from services.user_visits import ensure_user_visits_table
            await ensure_user_visits_table()
            today_v = (
                await session.execute(
                    sql_text(
                        """
                        SELECT COUNT(*) AS visits, COUNT(DISTINCT user_id) AS visitors
                        FROM user_visits
                        WHERE timezone('Asia/Dushanbe', created_at)::date
                            = timezone('Asia/Dushanbe', now())::date
                        """
                    )
                )
            ).first()
            visits_today = int(today_v[0] or 0) if today_v else 0
            visitors_today = int(today_v[1] or 0) if today_v else 0
            hours_today_rows = (
                await session.execute(sql_text(_VISIT_HOURS_SQL.format(where=_VISIT_TODAY)))
            ).fetchall()
            hours_rows = (
                await session.execute(sql_text(_VISIT_HOURS_SQL.format(where=_VISIT_14D)))
            ).fetchall()
        except Exception:
            hours_rows = []
            hours_today_rows = []

        action_rows = (
            await session.execute(
                sql_text(
                    """
                    WITH hours AS (
                      SELECT generate_series(0, 23) AS hour
                    ),
                    reg AS (
                      SELECT
                        EXTRACT(HOUR FROM timezone('Asia/Dushanbe', created_at::timestamptz))::int AS hour,
                        COUNT(*) FILTER (
                          WHERE timezone('Asia/Dushanbe', created_at::timestamptz)::date
                            = timezone('Asia/Dushanbe', now())::date
                        ) AS today_n,
                        COUNT(*) AS d14
                      FROM users
                      WHERE created_at IS NOT NULL
                        AND created_at >= NOW() - interval '14 days'
                      GROUP BY 1
                    ),
                    pkg AS (
                      SELECT
                        EXTRACT(HOUR FROM timezone('Asia/Dushanbe', created_at::timestamptz))::int AS hour,
                        COUNT(*) FILTER (
                          WHERE timezone('Asia/Dushanbe', created_at::timestamptz)::date
                            = timezone('Asia/Dushanbe', now())::date
                        ) AS today_n,
                        COUNT(*) AS d14
                      FROM packages
                      WHERE created_at IS NOT NULL
                        AND created_at >= NOW() - interval '14 days'
                      GROUP BY 1
                    )
                    SELECT
                      hours.hour,
                      COALESCE(reg.today_n, 0),
                      COALESCE(pkg.today_n, 0),
                      COALESCE(reg.d14, 0),
                      COALESCE(pkg.d14, 0)
                    FROM hours
                    LEFT JOIN reg ON reg.hour = hours.hour
                    LEFT JOIN pkg ON pkg.hour = hours.hour
                    ORDER BY hours.hour
                    """
                )
            )
        ).fetchall()

    now_counts = {
        "AWAITING_IU": int(totals[2] or 0) if totals else 0,
        "IU_STOCK": int(totals[3] or 0) if totals else 0,
        "IN_TRANSIT": int(totals[4] or 0) if totals else 0,
        "AT_PVZ": int(totals[5] or 0) if totals else 0,
        "READY_FOR_PICKUP": int(totals[6] or 0) if totals else 0,
    }
    daily = [
        {"date": r[0], "created": int(r[1] or 0), "issued": int(r[2] or 0)}
        for r in daily_rows
    ]
    hours = _visit_hours(hours_rows)
    hours_today = _visit_hours(hours_today_rows)
    hours_actions_today = [
        {"hour": int(r[0]), "reg": int(r[1] or 0), "pkg": int(r[2] or 0)}
        for r in action_rows
    ]
    hours_actions = [
        {"hour": int(r[0]), "reg": int(r[3] or 0), "pkg": int(r[4] or 0)}
        for r in action_rows
    ]

    return {
        "users": int(users),
        "packages": int(totals[0] or 0) if totals else 0,
        "issued_count": int(totals[1] or 0) if totals else 0,
        "issued_kg": round(_num(totals[7] if totals else 0), 1),
        "issued_months": fill_issued_months(issued_month_rows, current_month),
        "now": [{"status": status, "count": now_counts[status]} for status in live],
        "iu_today": int(today_row[0] or 0) if today_row else 0,
        "issued_today": int(today_row[1] or 0) if today_row else 0,
        "packages_today": int(today_row[2] or 0) if today_row else 0,
        "registered_today": int(today_row[3] or 0) if today_row else 0,
        "visits_today": visits_today,
        "visitors_today": visitors_today,
        "daily": daily,
        "hours": hours,
        "hours_today": hours_today,
        "hours_actions_today": hours_actions_today,
        "hours_actions": hours_actions,
    }


async def get_admin_referrals(limit: int = 40) -> dict:
    limit = max(1, min(int(limit or 40), 80))
    async with async_session() as session:
        stats = (
            await session.execute(
                sql_text(
                    f"""
                    SELECT
                      (SELECT COUNT(DISTINCT referral_id) FROM users WHERE referral_id IS NOT NULL),
                      (SELECT COUNT(*) FROM users WHERE referral_id IS NOT NULL),
                      (
                        SELECT COALESCE(SUM({ISSUED_REF_BONUS_SQL}), 0)
                        FROM packages p
                        JOIN users u ON u.user_id = p.user_id
                        WHERE u.referral_id IS NOT NULL
                      )
                    """
                )
            )
        ).first()

        top = (
            await session.execute(
                sql_text(
                    f"""
                    SELECT
                        u.user_id,
                        u.full_name,
                        u.user_code,
                        u.phone,
                        COUNT(DISTINCT inv.user_id) AS invited,
                        COALESCE(SUM({ISSUED_REF_BONUS_SQL}), 0) AS bonus_kg
                    FROM users inv
                    JOIN users u ON inv.referral_id = u.user_id
                    LEFT JOIN packages p ON p.user_id = inv.user_id
                    GROUP BY u.user_id, u.full_name, u.user_code, u.phone
                    ORDER BY bonus_kg DESC, invited DESC
                    LIMIT :lim
                    """
                ),
                {"lim": limit},
            )
        ).fetchall()

        recent = (
            await session.execute(
                sql_text(
                    f"""
                    SELECT
                        u_ref.user_id,
                        u_ref.full_name,
                        u_ref.user_code,
                        u_inv.user_id,
                        u_inv.full_name,
                        u_inv.user_code,
                        COALESCE(SUM({ISSUED_REF_BONUS_SQL}), 0),
                        MAX(p.updated_at) FILTER (
                            WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                        )
                    FROM users u_inv
                    JOIN users u_ref ON u_inv.referral_id = u_ref.user_id
                    LEFT JOIN packages p ON p.user_id = u_inv.user_id
                    GROUP BY u_ref.user_id, u_ref.full_name, u_ref.user_code,
                             u_inv.user_id, u_inv.full_name, u_inv.user_code
                    ORDER BY MAX(p.updated_at) FILTER (
                            WHERE UPPER(TRIM(COALESCE(p.status, ''))) = 'ISSUED'
                        ) DESC NULLS LAST,
                        u_inv.user_id DESC
                    LIMIT :lim
                    """
                ),
                {"lim": limit},
            )
        ).fetchall()

    return {
        "referrers": int(stats[0] or 0) if stats else 0,
        "invited": int(stats[1] or 0) if stats else 0,
        "bonus_kg": round(_num(stats[2] if stats else 0), 2),
        "top": [
            {
                "user_id": int(r[0]),
                "full_name": r[1],
                "user_code": r[2],
                "phone": r[3],
                "invited": int(r[4] or 0),
                "bonus_kg": round(_num(r[5]), 2),
            }
            for r in top
        ],
        "recent": [
            {
                "referrer_id": int(r[0]),
                "referrer_name": r[1],
                "referrer_code": r[2],
                "invited_id": int(r[3]),
                "invited_name": r[4],
                "invited_code": r[5],
                "bonus_kg": round(_num(r[6]), 2),
                "last_bonus_at": _iso(r[7]),
            }
            for r in recent
        ],
    }
