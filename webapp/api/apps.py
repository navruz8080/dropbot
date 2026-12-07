"""
API: приложения магазинов — раздача APK для тех, кого нет в Google Play.

Зачем вообще: Pinduoduo удалён из Google Play (март 2023), поэтому на Android
ссылки в стор для него нет и файл приходится отдавать самим. Для остальных
магазинов из раздела APK не нужен — они есть и в Play, и в App Store.

Файлы кладутся руками в webapp/media/apk и отдаются через GET /apps/apk/{slug}
(тот же /api-прокси, что и остальные запросы фронта).

Скачивание идёт из внешнего браузера или через нативный загрузчик Telegram,
а они не передают заголовок X-Init-Data — поэтому маршруты публичные, без
проверки пользователя. Ровно так же устроена раздача фото маркета.
"""
import os
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter(prefix="/apps", tags=["apps"])

APK_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "media", "apk")
os.makedirs(APK_DIR, exist_ok=True)

APK_MIME = "application/vnd.android.package-archive"

# Белый список: имя файла не приходит от клиента, поэтому подставить чужой путь нельзя.
# Добавить магазин — дописать строку и положить файл в webapp/media/apk.
APK_FILES = {
    "pinduoduo": "pinduoduo.apk",
    "drop-assist": "drop-assist.apk",
}


def _apk_path(slug: str) -> str:
    name = APK_FILES.get(slug)
    if not name:
        raise HTTPException(status_code=404, detail="Unknown app")
    return os.path.join(APK_DIR, name)


@router.get("/apk")
async def list_apk():
    """
    Что реально загружено на сервер. Фронт спрашивает это, чтобы не показывать
    кнопку скачивания, пока файла нет, и чтобы подписать размер и дату сборки —
    иначе пользователь не понимает, что именно он ставит.
    """
    out = {}
    for slug, name in APK_FILES.items():
        path = os.path.join(APK_DIR, name)
        if not os.path.exists(path):
            continue
        st = os.stat(path)
        out[slug] = {
            "size": st.st_size,
            "updated_at": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
        }
    return out


@router.get("/apk/{slug}")
async def download_apk(slug: str):
    path = _apk_path(slug)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(
        path,
        media_type=APK_MIME,
        filename=APK_FILES[slug],
    )
