import os
import uuid
from collections.abc import Iterator

import pytest
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from squaredle_perf.store import Doc

DEFAULT_TEST_URI = "mongodb://localhost:27017"


@pytest.fixture(scope="session")
def mongo_uri() -> str:
    """A reachable MongoDB for the tests, or a skip.

    CI sets REQUIRE_MONGO=1, so an unreachable server fails the run instead of
    skipping it. Tests only ever touch a randomly named database.
    """
    uri = os.environ.get("PERF_TEST_MONGO_URI", DEFAULT_TEST_URI)
    client: MongoClient[Doc] = MongoClient(uri, serverSelectionTimeoutMS=1000)
    try:
        client.admin.command("ping")
    except PyMongoError:
        message = f"no MongoDB at {uri}; docker run -d --rm -p 27017:27017 mongo:7"
        if os.environ.get("REQUIRE_MONGO") == "1":
            pytest.fail(message)
        pytest.skip(message)
    finally:
        client.close()
    return uri


@pytest.fixture
def db(mongo_uri: str) -> Iterator[Database[Doc]]:
    """An empty database with a random name, dropped afterwards."""
    client: MongoClient[Doc] = MongoClient(mongo_uri, tz_aware=True)
    name = f"perf_test_{uuid.uuid4().hex[:12]}"
    try:
        yield client[name]
    finally:
        client.drop_database(name)
        client.close()
