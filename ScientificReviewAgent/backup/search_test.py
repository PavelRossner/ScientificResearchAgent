import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BEAVER_URL = "http://localhost:23119/beaver/mcp"


async def search_beaver():

    query = input("\nEnter a research topic:\n\n> ")

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            print("\nSearching your Zotero library...\n")

            result = await session.call_tool(
                "search_by_topic",
                {
                    "topic_query": query,
                    "limit": 10
                }
            )

            print("RESULT:\n")

            for content in result.content:
                print(content.text)


if __name__ == "__main__":
    asyncio.run(search_beaver())