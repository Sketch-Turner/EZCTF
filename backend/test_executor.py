import asyncio

from app.engine.executor import Executor
from app.modules.registry import registry


async def main():
    executor = Executor(registry)

    result = await executor.execute(
        module_name="Ping",
        config={"count": 2, "timeout": 2},
        inputs={"host": "127.0.0.1"}
    )

    print(result)


asyncio.run(main())