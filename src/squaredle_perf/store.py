from types import TracebackType
from typing import Any, Self

from pymongo import MongoClient
from pymongo.database import Database

from squaredle_perf.config import Config

Doc = dict[str, Any]


class Store:
    """A connection to the perf database."""

    def __init__(self, uri: str, database: str) -> None:
        # tz_aware, so every datetime read back is UTC and never naive.
        self._client: MongoClient[Doc] = MongoClient(uri, tz_aware=True)
        self.db: Database[Doc] = self._client[database]

    @classmethod
    def from_config(cls, config: Config) -> Self:
        return cls(config.require_mongo_uri(), config.MONGO_DATABASE)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
