import argparse
import asyncio

from pydantic import BaseModel

from app.config import Settings
from app.llm import get_provider
from app.llm.base import ProviderError


class Greeting(BaseModel):
    message: str


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-live", action="store_true", help="Permit a potentially paid call")
    args = parser.parse_args()
    settings = Settings()
    if settings.llm_provider == "openai" and not args.allow_live:
        parser.error("Live inference requires explicit approval with --allow-live")
    try:
        result = await get_provider(settings).generate_json("Say hello.", Greeting)
    except ProviderError as exc:
        raise SystemExit(str(exc)) from None
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())
