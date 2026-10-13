import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BEAVER_URL = "http://localhost:23119/beaver/mcp"


async def list_items():

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            print("\nListing items from your Zotero library...\n")

            result = await session.call_tool(
                "list_items",
                {}
            )

            for content in result.content:
                print(content.text)


if __name__ == "__main__":
    asyncio.run(list_items())