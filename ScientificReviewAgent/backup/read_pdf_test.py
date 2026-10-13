import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BEAVER_URL = "http://localhost:23119/beaver/mcp"


async def read_pdf():

    attachment_id = input(
        "\nEnter the attachment ID:\n\n> "
    )

    start_page = 1
    end_page = 3

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            print(
                f"\nReading pages {start_page}-{end_page}...\n"
            )

            result = await session.call_tool(
                "read_attachment",
                {
                    "attachment_id": attachment_id,
                    "start_page": start_page,
                    "end_page": end_page
                }
            )

            print("PDF CONTENT:\n")

            for content in result.content:
                print(content.text)


if __name__ == "__main__":
    asyncio.run(read_pdf())