from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import List, Optional, Any

from integrated_research_agent_pubmed import (
    main,
    reanalyze_existing_papers
)

""" from integrated_research_agent_zotero_pubmed import (
    main,
    reanalyze_existing_papers
) """


import os

print("\n================================")
print("RUNNING RESEARCH API FROM:")
print(os.path.abspath(__file__))
print("================================\n")


# --------------------------------------------------
# CREATE FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Scientific Review Agent API"
)


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------

class ResearchRequest(BaseModel):

    question: str

    """     search_source: str = Field(
            default="both",
            alias="searchSource"
        ) """

    pubmed_limit: int = Field(
        default=40,
        alias="pubmedLimit"
    )

    pubmed_max_total: int = Field(
        default=100,
        alias="pubmedMaxTotal"
    )

class Paper(BaseModel):

    title: Optional[str] = ""
    authors: Optional[List[str]] = []
    year: Optional[str] = ""
    journal: Optional[str] = ""
    volume: Optional[str] = ""
    issue: Optional[str] = ""
    pages: Optional[str] = ""
    doi: Optional[str] = ""
    pmid: Optional[str] = ""
    abstract: Optional[str] = ""
    found_by: Optional[List[str]] = []
    source: Optional[str] = ""


class ReanalyzeRequest(BaseModel):

    question: str

    zotero_papers: list[dict[str, Any]] = Field(
        default_factory=list,
        alias="zoteroPapers"
    )

    pubmed_papers: list[dict[str, Any]] = Field(
        default_factory=list,
        alias="pubmedPapers"
    )

    excluded_papers: list[str] = Field(
        default_factory=list,
        alias="excludedPapers"
    )


def get_paper_identifier(paper):

    # PubMed paper

    if paper.get("pmid"):

        return (
            f"pubmed-{paper['pmid']}"
        )

    # DOI fallback

    if paper.get("doi"):

        return (
            f"doi-{paper['doi'].lower().strip()}"
        )

    # Title fallback

    if paper.get("title"):

        normalized_title = (
            paper["title"]
            .lower()
            .strip()
        )

        return (
            f"title-{normalized_title}"
        )

    return None

# --------------------------------------------------
# API ENDPOINT
# --------------------------------------------------

@app.post("/analyze")
async def analyze_research(
    request: ResearchRequest
):

    print(
        f"Question: {request.question}",
        flush=True
    )

    print(
        f"PubMed limit received by FastAPI: "
        f"{request.pubmed_limit}",
        flush=True
    )

    results = await main(
    request.question,
    request.pubmed_limit,
    request.pubmed_max_total
    )

    """     results = await main(
            user_question=request.question,
            search_source=request.search_source,
            search_limit=request.pubmed_limit,
            max_total=request.pubmed_max_total
        ) """

    return results

@app.post("/reanalyze")
async def reanalyze_research(
    request: ReanalyzeRequest
):

    print("\n")
    print("==============================")
    print("REANALYSIS ENDPOINT CALLED")
    print("==============================")

    print(
        f"Question: {request.question}"
    )

    print(
        f"Zotero papers: "
        f"{len(request.zotero_papers)}"
    )

    print(
        f"PubMed papers: "
        f"{len(request.pubmed_papers)}"
    )

    print(
        f"Excluded papers: "
        f"{len(request.excluded_papers)}"
    )

    # ------------------------------------------
    # CREATE IDENTIFIERS FOR EXCLUDED PAPERS
    # ------------------------------------------

    excluded_identifiers = set(
    request.excluded_papers
    )

    # ------------------------------------------
    # COMBINE ALL PAPERS
    # ------------------------------------------

    all_papers = (
        request.zotero_papers
        + request.pubmed_papers
    )

    print(
        f"Total papers before exclusion: "
        f"{len(all_papers)}"
    )

    # ------------------------------------------
    # FILTER PAPERS
    # ------------------------------------------

    included_papers = []

    for paper in all_papers:

        identifier = get_paper_identifier(
            paper
        )

        if identifier not in excluded_identifiers:

            included_papers.append(
                paper
            )

    print(
        f"Papers remaining after exclusion: "
        f"{len(included_papers)}"
    )

    # ------------------------------------------
    # RUN RE-ANALYSIS
    # ------------------------------------------

    print("\nStarting scientific re-analysis...")

    results = await reanalyze_existing_papers(
        request.question,
        included_papers
    )

    print("\nRe-analysis complete.")

    return results