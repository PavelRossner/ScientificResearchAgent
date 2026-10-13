import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


BEAVER_URL = "http://localhost:23119/beaver/mcp"


async def read_papers(attachment_ids):

    evidence_package = []

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            for attachment_id in attachment_ids:

                print(
                    f"\nReading attachment: {attachment_id}"
                )

                try:

                    result = await session.call_tool(
                        "read_attachment",
                        {
                            "attachment_id": attachment_id,
                            "start_page": 1,
                            "end_page": 2
                        }
                    )

                    paper_text = ""

                    for content in result.content:
                        paper_text += content.text

                    evidence_package.append(
                        {
                            "attachment_id": attachment_id,
                            "text": paper_text
                        }
                    )

                    print("  ✓ Successfully read")

                except Exception as error:

                    print(
                        f"  ✗ Could not read attachment: {error}"
                    )

    return evidence_package


def display_evidence(evidence_package):

    print("\n")
    print("=" * 70)
    print("EVIDENCE PACKAGE")
    print("=" * 70)

    print(
        f"\nPapers successfully read: "
        f"{len(evidence_package)}"
    )

    for number, paper in enumerate(
        evidence_package,
        start=1
    ):

        print("\n")
        print("-" * 70)

        print(
            f"PAPER {number}"
        )

        print(
            f"Attachment ID: "
            f"{paper['attachment_id']}"
        )

        print("\nText preview:\n")

        # Display only the first 1,000 characters
        print(
            paper["text"][:1000]
        )

        print("\n...")


async def main():

    print("\n")
    print("=" * 70)
    print("EVIDENCE EXTRACTOR TEST")
    print("=" * 70)

    print(
        "\nEnter attachment IDs separated by commas."
    )

    print(
        "Example:"
    )

    print(
        "u-ABC123, u-DEF456, u-GHI789"
    )

    user_input = input(
        "\nAttachment IDs:\n\n> "
    )

    attachment_ids = [
        attachment_id.strip()
        for attachment_id
        in user_input.split(",")
    ]

    print("\nStarting evidence extraction...")

    evidence_package = await read_papers(
        attachment_ids
    )

    display_evidence(
        evidence_package
    )


if __name__ == "__main__":

    asyncio.run(main())