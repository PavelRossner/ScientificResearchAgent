import asyncio
import json
import requests
import xml.etree.ElementTree as ET

from dotenv import load_dotenv
from openai import OpenAI


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

client = OpenAI()

BEAVER_URL = "http://localhost:23119/beaver/mcp"

PUBMED_BASE_URL = (
    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
)

MAX_PAPERS_TO_READ = 100
PAGES_TO_READ = 2

# --------------------------------------------------
# QUERY ANALYST
# --------------------------------------------------

def analyze_query(user_question):

    prompt = f"""
You are a scientific Query Analyst.

Your task is to analyse a user's scientific question before
searching the PubMed database.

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
# PUBMED SEARCH
# --------------------------------------------------

def search_pubmed(search_queries, limit=40, max_total=100):

    all_papers = {}

    print("\n")
    print("=" * 70)
    print("SEARCHING PUBMED")
    print("=" * 70)

    for query in search_queries:

        print(f"\nSearching: {query}")

        # ------------------------------------------
        # ESEARCH
        # ------------------------------------------

        search_url = (
            f"{PUBMED_BASE_URL}/esearch.fcgi"
        )

        search_params = {
            "db": "pubmed",
            "term": query,
            "retmode": "json",
            "retmax": limit,
            "sort": "relevance"
        }

        response = requests.get(
            search_url,
            params=search_params
        )

        response.raise_for_status()

        search_data = response.json()

        pmids = search_data[
            "esearchresult"
        ]["idlist"]

        print(
            f"  Found {len(pmids)} results"
        )

        # ------------------------------------------
        # STORE UNIQUE PMIDS
        # ------------------------------------------

        for pmid in pmids:

            if pmid not in all_papers:

                all_papers[pmid] = {
                    "source": "pubmed",
                    "pmid": pmid,
                    "found_by": [query]
                }

            else:

                all_papers[pmid][
                    "found_by"
                ].append(query)

    # ------------------------------------------
    # LIMIT TOTAL UNIQUE PAPERS
    # ------------------------------------------

    if not all_papers:

        return []


    print(
        f"\nUnique PubMed papers before total limit: "
        f"{len(all_papers)}"
    )


    if max_total and len(all_papers) > max_total:

        print(
            f"Limiting PubMed papers to "
            f"{max_total}"
        )

        all_papers = dict(
            list(all_papers.items())[:max_total]
        )


    print(
        f"PubMed papers after total limit: "
        f"{len(all_papers)}"
    )


# ------------------------------------------
# ESUMMARY - GET PAPER METADATA
# ------------------------------------------

    print("\nRetrieving PubMed metadata...")

    summary_url = (
        f"{PUBMED_BASE_URL}/esummary.fcgi"
    )

    summary_params = {
        "db": "pubmed",
        "id": ",".join(all_papers.keys()),
        "retmode": "json"
    }

    response = requests.get(
        summary_url,
        params=summary_params
    )

    response.raise_for_status()

    summary_data = response.json()

    result_data = summary_data.get(
        "result",
        {}
    )

    # ------------------------------------------
    # ADD METADATA TO PAPERS
    # ------------------------------------------

    for pmid, paper in all_papers.items():

        metadata = result_data.get(
            pmid,
            {}
        )

        title = metadata.get(
            "title",
            ""
        )

        authors = [
            author.get("name")
            for author in metadata.get(
                "authors",
                []
            )
            if author.get("name")
        ]

        pubdate = metadata.get(
            "pubdate",
            ""
        )

        year = ""

        if pubdate:

            year = pubdate[:4]

            
        doi = ""

        for article_id in metadata.get(
            "articleids",
            []
        ):

            if article_id.get("idtype") == "doi":

                doi = article_id.get(
                    "value",
                    ""
                )

                break

        journal = metadata.get(
                "fulljournalname",
                ""
            )

        volume = metadata.get(
                "volume",
                ""
            )

        issue = metadata.get(
                "issue",
                ""
            )

        pages = metadata.get(
                "pages",
                ""
            )

        paper["title"] = title
        paper["authors"] = authors
        paper["year"] = year
        paper["doi"] = doi
        paper["journal"] = journal
        paper["volume"] = volume
        paper["issue"] = issue
        paper["pages"] = pages

    return list(all_papers.values())


# --------------------------------------------------
# GET PUBMED ABSTRACT
# --------------------------------------------------

def get_pubmed_abstract(pmid):

    fetch_url = (
        f"{PUBMED_BASE_URL}/efetch.fcgi"
    )

    fetch_params = {
        "db": "pubmed",
        "id": pmid,
        "retmode": "xml"
    }

    response = requests.get(
        fetch_url,
        params=fetch_params
    )

    response.raise_for_status()

    root = ET.fromstring(
        response.content
    )

    abstract_parts = []

    for abstract_text in root.findall(
        ".//Abstract/AbstractText"
    ):

        text = "".join(
            abstract_text.itertext()
        )

        if text:

            label = abstract_text.attrib.get(
                "Label"
            )

            if label:

                text = (
                    f"{label}: {text}"
                )

            abstract_parts.append(
                text
            )

    return "\n".join(
        abstract_parts
    )



# --------------------------------------------------
# SELECT BEST PAPERS
# --------------------------------------------------

def select_best_papers(papers):

    candidates = []

    # Normalize input
    if isinstance(papers, dict):
        papers_to_process = papers.values()
    else:
        papers_to_process = papers


    for paper in papers_to_process:

            # PubMed papers do not need attachments.
            # They will be read using their PMID.

            pmid = paper.get("pmid")

            if not pmid:
                continue

            candidates.append(
                {
                    "paper": paper,
                    "pmid": pmid,
                    "score": len(
                        paper.get(
                            "found_by",
                            []
                        )
                    )
                }
            )


    # ----------------------------------------------
    # PRIORITIZE PAPERS FOUND BY MULTIPLE QUERIES
    # ----------------------------------------------

    candidates.sort(
        key=lambda candidate: candidate["score"],
        reverse=True
    )

    return candidates[:MAX_PAPERS_TO_READ]

   


# --------------------------------------------------
# EXTRACT PUBMED EVIDENCE
# --------------------------------------------------

def extract_pubmed_evidence(selected_papers):

    evidence_package = []

    for number, candidate in enumerate(
        selected_papers,
        start=1
    ):

        paper = candidate["paper"]

        pmid = paper.get(
            "pmid"
        )

        title = paper.get("title")

        if not title:

            title = f"Unknown title, PMID {pmid}"

        print(
            f"\nReading PubMed paper "
            f"{number}/{len(selected_papers)}:"
        )

        print(
            f"  {title}"
        )

        if not pmid:

            print(
                "  ⚠ No PMID available"
            )

            continue

        try:

            abstract = get_pubmed_abstract(
                pmid
            )

            if not abstract:

                print(
                    "  ⚠ No abstract available"
                )

                continue

            evidence_package.append(
                {
                    "source": "pubmed",

                    "title": title,

                    "authors": paper.get(
                        "authors",
                        []
                    ),

                    "year": paper.get(
                        "year",
                        ""
                    ),

                    "journal": paper.get(
                        "journal",
                        ""
                    ),

                    "volume": paper.get(
                        "volume",
                        ""
                    ),

                    "issue": paper.get(
                        "issue",
                        ""
                    ),

                    "pages": paper.get(
                        "pages",
                        ""
                    ),

                    "doi": paper.get(
                        "doi",
                        ""
                    ),

                    "pmid": pmid,

                    "found_by": paper.get(
                        "found_by",
                        []
                    ),

                    "text": abstract
                }
            )

            print(
                f"  ✓ Abstract retrieved "
                f"({len(abstract)} characters)"
            )

        except Exception as error:

            print(
                f"  ✗ Could not retrieve "
                f"abstract: {error}"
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

        print(
            f"\n{number}. "
            f"{paper['title']}"
        )

        print(
            f"   Source: "
            f"{paper.get('source', 'unknown')}"
        )

        if paper.get("source") == "zotero":

            print(
                f"   Attachment: "
                f"{paper.get('attachment_id')}"
            )

        elif paper.get("source") == "pubmed":

            print(
                f"   PMID: "
                f"{paper.get('pmid')}"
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
# RE-ANALYZE EXISTING PAPERS
# --------------------------------------------------

async def reanalyze_existing_papers(
    user_question,
    pubmed_papers
):

    print("\n")
    print("=" * 70)
    print("RE-ANALYZING EXISTING PAPERS")
    print("=" * 70)

    print(
        f"\nResearch question:\n{user_question}"
    )

    print(
        f"\nPapers received for re-analysis: "
        f"{len(pubmed_papers)}"
    )


    # ----------------------------------------------
    # STEP 1: ANALYZE QUERY AGAIN
    # ----------------------------------------------

    print("\nAnalysing research question...\n")

    query_analysis = analyze_query(
        user_question
    )

    display_query_analysis(
        query_analysis
    )


    # ----------------------------------------------
    # STEP 2: PREPARE SELECTED PAPERS
    # ----------------------------------------------

    print("\n")
    print("=" * 70)
    print("PREPARING PAPERS FOR RE-ANALYSIS")
    print("=" * 70)

    selected_pubmed_papers = []

    for paper in pubmed_papers:

        selected_pubmed_papers.append(
            {
                "paper": paper,
                "score": len(
                    paper.get(
                        "found_by",
                        []
                    )
                )
            }
        )


    display_selected_papers(
        selected_pubmed_papers
    )


    # ----------------------------------------------
    # STEP 3: EXTRACT PUBMED EVIDENCE
    # ----------------------------------------------

    print("\n")
    print("=" * 70)
    print("EXTRACTING PUBMED ABSTRACTS")
    print("=" * 70)

    evidence_package = extract_pubmed_evidence(
        selected_pubmed_papers
    )


    # ----------------------------------------------
    # STEP 4: DISPLAY EVIDENCE SUMMARY
    # ----------------------------------------------

    display_evidence_summary(
        evidence_package
    )


    # ----------------------------------------------
    # STEP 5: CRITICAL REVIEW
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


    display_review(
        review
    )


    # ----------------------------------------------
    # RETURN UPDATED RESULTS
    # ----------------------------------------------

    return {
        "pubmed_papers": pubmed_papers,

        "selected_pubmed_papers":
            selected_pubmed_papers,

        "evidence_package":
            evidence_package,

        "review":
            review
    }


# --------------------------------------------------
# MAIN PROGRAM
# --------------------------------------------------

async def main(user_question, pubmed_limit=40, pubmed_max_total=100):

    print("\n")
    print("=" * 70)
    print("INTEGRATED SCIENTIFIC RESEARCH AGENT")
    print("=" * 70)

    print(
        f"\nResearch question:\n{user_question}"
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
    # STEP 2: SEARCH PUBMED
    # ----------------------------------------------

    pubmed_papers = search_pubmed(
        query_analysis["search_queries"], limit=pubmed_limit, max_total=pubmed_max_total
    )

    print(
        f"PubMed papers found: "
        f"{len(pubmed_papers)}"
    )

    # ----------------------------------------------
    # STEP 3: SELECT PAPERS
    # ----------------------------------------------


    selected_pubmed_papers = select_best_papers(
        pubmed_papers
    )

    display_selected_papers(
        selected_pubmed_papers
    )



    # ----------------------------------------------
    # STEP 4: EXTRACT PUBMED EVIDENCE
    # ----------------------------------------------

    print("\n")
    print("=" * 70)
    print("EXTRACTING PUBMED ABSTRACTS")
    print("=" * 70)

    evidence_package = extract_pubmed_evidence(
        selected_pubmed_papers
    )



    # ----------------------------------------------
    # STEP 5: DISPLAY EVIDENCE SUMMARY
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
    # RETURN RESULTS
    # ----------------------------------------------

    return {
        "pubmed_papers": pubmed_papers,
        "selected_pubmed_papers": selected_pubmed_papers,
        "evidence_package": evidence_package,
        "review": review
    }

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

    user_question = input(
        "\nEnter your scientific question:\n\n> "
    )

    asyncio.run(
        main(user_question)
    )