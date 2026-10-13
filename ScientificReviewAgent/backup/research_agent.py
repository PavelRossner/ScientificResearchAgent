import asyncio
import json

from dotenv import load_dotenv
from openai import OpenAI

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

client = OpenAI()

BEAVER_URL = "http://localhost:23119/beaver/mcp"


# --------------------------------------------------
# QUERY ANALYST
# --------------------------------------------------

def analyze_query(user_question):

    prompt = f"""
You are a scientific Query Analyst.

Your task is to analyse a user's scientific question before
searching a Zotero literature library.

The literature search system works best with concise academic
topic phrases containing approximately 2–8 words.

Analyse the question and return ONLY valid JSON in the following format:

{{
    "interpretation": "Brief explanation of what the user is asking.",

    "key_concepts": [
        "concept 1",
        "concept 2"
    ],

    "critical_issues": [
        "Possible ambiguity, assumption, or scientific issue"
    ],

    "search_queries": [
        "concise academic search phrase",
        "another search phrase"
    ]
}}

Rules:

- Generate between 2 and 5 search queries.
- Each search query should contain approximately 2–8 words.
- Use canonical scientific or academic terminology.
- Do not answer the user's scientific question.
- Do not evaluate the evidence yet.
- Focus on preparing a good literature search strategy.
- Return ONLY valid JSON.

User question:

{user_question}
"""

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    return json.loads(response.output_text)


# --------------------------------------------------
# BEAVER SEARCH
# --------------------------------------------------

async def search_beaver(search_queries):

    all_papers = {}

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            for query in search_queries:

                print(f"\nSearching Zotero for:")
                print(f"  {query}")

                result = await session.call_tool(
                    "search_by_topic",
                    {
                        "topic_query": query,
                        "limit": 10
                    }
                )

                for content in result.content:

                    data = json.loads(content.text)

                    for paper in data.get("results", []):

                        # Use the Zotero item ID as the unique identifier
                        paper_id = paper.get("item_id")

                        if paper_id:

                            # Keep track of which query found this paper
                            if paper_id not in all_papers:

                                paper["found_by"] = [query]

                                all_papers[paper_id] = paper

                            else:

                                all_papers[paper_id]["found_by"].append(
                                    query
                                )

    return all_papers


# --------------------------------------------------
# DISPLAY RESULTS
# --------------------------------------------------

def display_results(query_analysis, papers):

    print("\n")
    print("=" * 70)
    print("QUERY ANALYSIS")
    print("=" * 70)

    print("\nInterpretation:")
    print(query_analysis["interpretation"])

    print("\nKey concepts:")

    for concept in query_analysis["key_concepts"]:
        print(f"- {concept}")

    print("\nCritical issues:")

    for issue in query_analysis["critical_issues"]:
        print(f"- {issue}")

    print("\nSearch queries:")

    for query in query_analysis["search_queries"]:
        print(f"- {query}")

    print("\n")
    print("=" * 70)
    print("RELEVANT PAPERS")
    print("=" * 70)

    if not papers:

        print("\nNo papers were found.")

        return

    print(f"\nUnique papers found: {len(papers)}\n")

    for number, paper in enumerate(papers.values(), start=1):

        print(f"{number}. {paper.get('title', 'Unknown title')}")

        if "authors" in paper:
            print(f"   Authors: {paper['authors']}")

        if "year" in paper:
            print(f"   Year: {paper['year']}")

        print(
            f"   Found by: "
            f"{', '.join(paper.get('found_by', []))}"
        )

        attachments = paper.get("attachments", [])

        if attachments:

            print("   Attachments:")

            for attachment in attachments:

                attachment_id = attachment.get("attachment_id")
                status = attachment.get("status")

                print(
                    f"     - {attachment_id} "
                    f"[{status}]"
                )

        print()


# --------------------------------------------------
# MAIN PROGRAM
# --------------------------------------------------

async def main():

    print("\n")
    print("=" * 70)
    print("SCIENTIFIC RESEARCH AGENT")
    print("=" * 70)

    user_question = input(
        "\nEnter your scientific question:\n\n> "
    )

    # Step 1: Query analysis

    print("\nAnalysing your question...\n")

    query_analysis = analyze_query(user_question)

    # Step 2: Beaver searches

    print("\nStarting Zotero searches...")

    papers = await search_beaver(
        query_analysis["search_queries"]
    )

    # Step 3: Display results

    display_results(
        query_analysis,
        papers
    )


if __name__ == "__main__":

    asyncio.run(main())