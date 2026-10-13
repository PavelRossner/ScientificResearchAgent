import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BEAVER_URL = "http://localhost:23119/beaver/mcp"


async def test_beaver():

    print("Connecting to Beaver MCP server...")

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            print("Connected successfully!\n")
            print("Available Beaver tools:\n")

            result = await session.list_tools()

            for tool in result.tools:
                print(f"\n{'=' * 60}")
                print(f"TOOL: {tool.name}")
                print(f"{'=' * 60}")

                print("\nDescription:")
                print(tool.description)

                print("\nInput schema:")
                print(tool.input_schema)


if __name__ == "__main__":
    asyncio.run(test_beaver())