from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.stats import StatsRepository
from app.schemas.stats import StatsRead, TokenUsage


class StatsService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = StatsRepository(session)

    async def get(self, slug: str | None) -> StatsRead:
        usage = await self._repo.token_usage(slug)

        def pack(is_mock: bool) -> TokenUsage:
            n, prompt, completion = usage.get(is_mock, (0, 0, 0))
            return TokenUsage(requests=n, prompt_tokens=prompt, completion_tokens=completion)

        return StatsRead(
            items_by_status=await self._repo.items_by_status(slug),
            tokens={"real": pack(False), "mock": pack(True)},
            deliveries=await self._repo.deliveries_by_status(slug),
        )