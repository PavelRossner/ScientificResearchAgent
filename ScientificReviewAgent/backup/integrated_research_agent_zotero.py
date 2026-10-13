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

MAX_PAPERS_TO_READ = 5
PAGES_TO_READ = 2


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

                        paper_id = paper.get("item_id")

                        if not paper_id:
                            continue

                        if paper_id not in all_papers:

                            paper["found_by"] = [query]

                            all_papers[paper_id] = paper

                        else:

                            all_papers[paper_id]["found_by"].append(
                                query
                            )

    return all_papers


# --------------------------------------------------
# SELECT PAPERS WITH READABLE ATTACHMENTS
# --------------------------------------------------

def select_best_papers(papers):

    candidates = []

    for paper in papers.values():

        attachments = paper.get("attachments", [])

        available_attachments = [
            attachment
            for attachment in attachments
            if attachment.get("status") == "available"
        ]

        if not available_attachments:
            continue

        candidates.append(
            {
                "paper": paper,
                "attachment": available_attachments[0],
                "score": len(paper.get("found_by", []))
            }
        )

    # Papers found by more search queries are prioritised
    candidates.sort(
        key=lambda candidate: candidate["score"],
        reverse=True
    )

    return candidates[:MAX_PAPERS_TO_READ]


# --------------------------------------------------
# READ SELECTED PAPERS
# --------------------------------------------------

async def extract_evidence(selected_papers):

    evidence_package = []

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            for number, candidate in enumerate(
                selected_papers,
                start=1
            ):

                paper = candidate["paper"]

                attachment = candidate["attachment"]

                attachment_id = attachment.get(
                    "attachment_id"
                )

                title = paper.get(
                    "title",
                    "Unknown title"
                )

                print(
                    f"\nReading paper {number}/"
                    f"{len(selected_papers)}:"
                )

                print(f"  {title}")

                try:

                    result = await session.call_tool(
                        "read_attachment",
                        {
                            "attachment_id": attachment_id,
                            "start_page": 1,
                            "end_page": PAGES_TO_READ
                        }
                    )

                    paper_text = ""

                    for content in result.content:

                        paper_text += content.text

                    evidence_package.append(
                        {
                            "item_id": paper.get(
                                "item_id"
                            ),
                            "title": title,
                            "authors": paper.get(
                                "authors"
                            ),
                            "year": paper.get(
                                "year"
                            ),
                            "found_by": paper.get(
                                "found_by",
                                []
                            ),
                            "attachment_id": attachment_id,
                            "text": paper_text
                        }
                    )

                    print("  ✓ Evidence extracted")

                except Exception as error:

                    print(
                        f"  ✗ Could not read paper: {error}"
                    )

    return evidence_package


# --------------------------------------------------
# DISPLAY QUERY ANALYSIS
# --------------------------------------------------

def display_query_analysis(query_analysis):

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


# --------------------------------------------------
# DISPLAY SELECTED PAPERS
# --------------------------------------------------

def display_selected_papers(selected_papers):

    print("\n")
    print("=" * 70)
    print("SELECTED PAPERS")
    print("=" * 70)

    if not selected_papers:

        print("\nNo papers with readable attachments found.")

        return

    for number, candidate in enumerate(
        selected_papers,
        start=1
    ):

        paper = candidate["paper"]

        print(f"\n{number}. {paper.get('title')}")

        print(
            f"   Matched queries: "
            f"{candidate['score']}"
        )

        print(
            f"   Found by: "
            f"{', '.join(paper.get('found_by', []))}"
        )


# --------------------------------------------------
# DISPLAY EVIDENCE PACKAGE
# --------------------------------------------------

def display_evidence_summary(evidence_package):

    print("\n")
    print("=" * 70)
    print("EVIDENCE PACKAGE")
    print("=" * 70)

    print(
        f"\nSuccessfully extracted evidence from "
        f"{len(evidence_package)} papers."
    )

    for number, paper in enumerate(
        evidence_package,
        start=1
    ):

        print(f"\n{number}. {paper['title']}")

        print(
            f"   Attachment: "
            f"{paper['attachment_id']}"
        )

        print(
            f"   Text extracted: "
            f"{len(paper['text'])} characters"
        )


# --------------------------------------------------
# CRITICAL REVIEWER
# --------------------------------------------------

def review_evidence(
    user_question,
    query_analysis,
    evidence_package
):

    prompt = f"""
You are a scientific Critical Reviewer.

Your task is to answer the user's original scientific question
using ONLY the evidence provided below.

You must critically evaluate the relevance and strength of the
retrieved evidence.

Important rules:

- Do not assume that a paper is relevant simply because it was retrieved.
- Distinguish between direct and indirect evidence.
- Do not claim that the evidence proves something unless the
  provided evidence clearly supports that conclusion.
- Consider alternative explanations for the observed findings.
- Identify important limitations in the available evidence.
- Identify evidence gaps.
- If the retrieved papers do not adequately answer the user's
  question, clearly say so.
- Do not invent findings that are not present in the provided evidence.
- Do not treat lower inflammation, altered biomarkers, or any
  other observed change as automatically beneficial unless the
  evidence supports that interpretation.
- A paper's relevance may be:
    "direct"
    "partial"
    "indirect"
    "not relevant"

Return ONLY valid JSON in exactly this format:

{{
    "answer_summary": "...",

    "overall_confidence": "high / moderate / low",

    "evidence_assessment": [
        {{
            "paper": "Paper title",
            "relevance": "direct / partial / indirect / not relevant",
            "supports": "...",
            "does_not_support": "...",
            "limitations": "..."
        }}
    ],

    "alternative_interpretations": [
        "..."
    ],

    "evidence_gaps": [
        "..."
    ],

    "conclusion": "..."
}}

--------------------------------------------------
USER QUESTION
--------------------------------------------------

{user_question}

--------------------------------------------------
QUERY ANALYSIS
--------------------------------------------------

{json.dumps(query_analysis, indent=2)}

--------------------------------------------------
EVIDENCE PACKAGE
--------------------------------------------------

{json.dumps(evidence_package, indent=2)}

"""

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    return json.loads(
        response.output_text
    )


# --------------------------------------------------
# DISPLAY REVIEW
# --------------------------------------------------

def display_review(review):

    print("\n")
    print("=" * 70)
    print("CRITICAL REVIEW")
    print("=" * 70)

    print("\nANSWER SUMMARY:\n")
    print(review["answer_summary"])

    print("\nOVERALL CONFIDENCE:\n")
    print(review["overall_confidence"])

    print("\n")
    print("=" * 70)
    print("PAPER-BY-PAPER ASSESSMENT")
    print("=" * 70)

    for number, assessment in enumerate(
        review["evidence_assessment"],
        start=1
    ):

        print(f"\n{number}. {assessment['paper']}")

        print(
            f"\nRelevance: "
            f"{assessment['relevance']}"
        )

        print("\nSupports:")
        print(assessment["supports"])

        print("\nDoes not support:")
        print(assessment["does_not_support"])

        print("\nLimitations:")
        print(assessment["limitations"])

    print("\n")
    print("=" * 70)
    print("ALTERNATIVE INTERPRETATIONS")
    print("=" * 70)

    for interpretation in review[
        "alternative_interpretations"
    ]:

        print(f"- {interpretation}")

    print("\n")
    print("=" * 70)
    print("EVIDENCE GAPS")
    print("=" * 70)

    for gap in review["evidence_gaps"]:

        print(f"- {gap}")

    print("\n")
    print("=" * 70)
    print("CONCLUSION")
    print("=" * 70)

    print(f"\n{review['conclusion']}")

# --------------------------------------------------
# MAIN PROGRAM
# --------------------------------------------------

async def main():

    print("\n")
    print("=" * 70)
    print("INTEGRATED SCIENTIFIC RESEARCH AGENT")
    print("=" * 70)

    user_question = input(
        "\nEnter your scientific question:\n\n> "
    )

    # ----------------------------------------------
    # STEP 1: QUERY ANALYSIS
    # ----------------------------------------------

    print("\nAnalysing your question...\n")

    query_analysis = analyze_query(
        user_question
    )

    display_query_analysis(
        query_analysis
    )

    # ----------------------------------------------
    # STEP 2: SEARCH ZOTERO
    # ----------------------------------------------

    print("\n")
    print("=" * 70)
    print("SEARCHING ZOTERO")
    print("=" * 70)

    papers = await search_beaver(
        query_analysis["search_queries"]
    )

    print(
        f"\nUnique papers found: {len(papers)}"
    )

    # ----------------------------------------------
    # STEP 3: SELECT PAPERS
    # ----------------------------------------------

    selected_papers = select_best_papers(
        papers
    )

    display_selected_papers(
        selected_papers
    )

    # ----------------------------------------------
    # STEP 4: EXTRACT EVIDENCE
    # ----------------------------------------------

    print("\n")
    print("=" * 70)
    print("EXTRACTING EVIDENCE")
    print("=" * 70)

    evidence_package = await extract_evidence(
        selected_papers
    )

    # ----------------------------------------------
    # STEP 5: EVIDENCE SUMMARY
    # ----------------------------------------------

    display_evidence_summary(
        evidence_package
    )


    # ----------------------------------------------
    # STEP 6: CRITICAL REVIEW
    # ----------------------------------------------

    print("\n")
    print("=" * 70)
    print("CRITICAL REVIEW IN PROGRESS")
    print("=" * 70)

    review = review_evidence(
        user_question,
        query_analysis,
        evidence_package
    )

    display_review(review)


# ----------------------------------------------
# PIPELINE COMPLETE
# ----------------------------------------------

print("\n")
print("=" * 70)
print("PIPELINE COMPLETE")
print("=" * 70)

print(
    "\nThe scientific evidence has been "
    "critically evaluated."
)


if __name__ == "__main__":

    asyncio.run(main())