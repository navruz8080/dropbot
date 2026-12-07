from aiogram import BaseMiddleware
from typing import Callable, Awaitable, Dict, Any
from database.db import async_session

class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Any, Dict[str, Any]], Awaitable[Any]],
        event: Any,
        data: Dict[str, Any]
    ) -> Any:
        
        async with async_session() as session:
            data["session"] = session
            return await handler(event, data)
