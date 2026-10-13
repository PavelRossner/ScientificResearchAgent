from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Any
from integrated_research_agent_zotero_pubmed import (
    main,
    reanalyze_existing_papers,
    generate_grant_proposal,
    extract_writing_papers,
    analyze_papers_for_writing,
    synthesize_research_summary,
    find_requested_papers_in_zotero
)
from pathlib import Path
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware

import asyncio
import uuid
import os
import sys
import requests

# --------------------------------------------------
# CONFIGURE UTF-8 OUTPUT
# --------------------------------------------------
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(
        encoding="utf-8"
    )

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(
        encoding="utf-8"
    )


print("\n================================")
print("RUNNING RESEARCH API FROM:")
print(os.path.abspath(__file__))
print("================================\n")


# --------------------------------------------------
# SETTINGS FILE
# --------------------------------------------------
APP_DATA_DIRECTORY = (
    Path(
        os.getenv(
            "LOCALAPPDATA",
            Path.home()
        )
    )
    / "Scientific Research Agent"
)

APP_DATA_DIRECTORY.mkdir(
    parents=True,
    exist_ok=True
)

ENV_FILE = (
    APP_DATA_DIRECTORY
    / "settings.env"
)

# --------------------------------------------------
# LOAD APPLICATION SETTINGS
# --------------------------------------------------
load_dotenv(
    ENV_FILE
)

# --------------------------------------------------
# CREATE FASTAPI APPLICATION
# --------------------------------------------------
app = FastAPI(
    title="Scientific Review Agent API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    
    allow_origin_regex=(
        r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
    ),

    allow_credentials=True,

    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "DELETE",
        "OPTIONS"
    ],

    allow_headers=["*"],
)

# --------------------------------------------------
# ANALYSIS JOB STORAGE
# --------------------------------------------------
analysis_progress = {}
analysis_results = {}
analysis_cancel_events = {}
research_summary_cancel_events = {}
research_summary_progress = {}
research_summary_results = {}
grant_proposal_progress = {}
grant_proposal_results = {}
grant_proposal_cancel_events = {}

# --------------------------------------------------
# PROGRESS HELPER
# --------------------------------------------------
def set_progress(
    job_id,
    stage,
    message,
    current=None,
    total=None,
    percent=None,
    completed=False,
    error=None,
    cancelled=False
):

    analysis_progress[job_id] = {

        "stage": stage,
        "message": message,
        "current": current,
        "total": total,
        "percent": percent,
        "completed": completed,
        "error": error,
        "cancelled": cancelled
    }

    print(
        f"[PROGRESS] "
        f"{job_id} | "
        f"{stage}: "
        f"{message}",
        flush=True
    )
    

# --------------------------------------------------
# RESEARCH SUMMARY PROGRESS
# --------------------------------------------------
def set_research_summary_progress(
    job_id,
    stage,
    message,
    current=None,
    total=None,
    percent=None,
    completed=False,
    error=None,
    cancelled=False
):

    research_summary_progress[job_id] = {

        "stage": stage,
        "message": message,
        "current": current,
        "total": total,
        "percent": percent,
        "completed": completed,
        "error": error,
        "cancelled": cancelled
    }

    print(
        f"[RESEARCH SUMMARY PROGRESS] "
        f"{job_id} | "
        f"{stage}: "
        f"{message}",
        flush=True
    )


# --------------------------------------------------
# GRANT PROPOSAL PROGRESS
# --------------------------------------------------    
def set_grant_proposal_progress(
    job_id,
    stage,
    message,
    percent=None,
    completed=False,
    error=None,
    cancelled=False
):
    grant_proposal_progress[job_id] = {
        "stage": stage,
        "message": message,
        "percent": percent,
        "completed": completed,
        "error": error,
        "cancelled": cancelled
    }

    print(
        f"[GRANT PROPOSAL PROGRESS] "
        f"{job_id} | "
        f"{stage}: "
        f"{message}",
        flush=True
    )


# --------------------------------------------------
# OPENAI SETTINGS MODEL
# --------------------------------------------------
class OpenAISettingsRequest(BaseModel):
    
    api_key: str


# --------------------------------------------------
# REQUEST MODEL
# --------------------------------------------------
class ResearchRequest(BaseModel):

    question: str

    search_source: str = Field(
        default="both",
        alias="searchSource"
    )
    
    analysis_mode: str = Field(
        default="evidence",
        alias="analysisMode"
    )

    query_limit: int = Field(
        default=5,
        alias="queryLimit"
    )

    papers_per_query: int = Field(
        default=20,
        alias="papersPerQuery"
    )

    max_total_papers: int = Field(
        default=100,
        alias="maxTotalPapers"
    )
    

# --------------------------------------------------
# RESEARCH SUMMARY REQUEST MODEL
# --------------------------------------------------
# --------------------------------------------------
# RESEARCH SUMMARY REQUEST MODEL
# --------------------------------------------------

class ResearchSummaryRequest(BaseModel):

    model_config = ConfigDict(
        populate_by_name=True
    )

    research_topic: str = Field(
        alias="researchTopic"
    )

    paper_request: str = Field(
        default="",
        alias="paperRequest"
    )

    purpose: str = ""

    target_words: Optional[int] = Field(
        default=None,
        alias="targetWords"
    )

    max_pages: Optional[int] = Field(
        default=None,
        alias="maxPages"
    )

    required_sections: str = Field(
        default="",
        alias="requiredSections"
    )


# --------------------------------------------------
# GRANT PROPOSAL MODEL
# --------------------------------------------------
class GrantProposalRequest(BaseModel):
    hypothesis: str
    source_text: str
    proposal_length: str = "concise"
    target_words: Optional[int] = None
    max_pages: Optional[int] = None
    required_sections: str = ""


# --------------------------------------------------
# PAPER MODEL
# --------------------------------------------------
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


# --------------------------------------------------
# REANALYSIS REQUEST MODEL
# --------------------------------------------------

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
    
    review_included_papers: list[str] = Field(
        default_factory=list,
        alias="reviewIncludedPapers"
    )

    review_excluded_papers: list[str] = Field(
        default_factory=list,
        alias="reviewExcludedPapers"
    )


# --------------------------------------------------
# PAPER IDENTIFIER
# --------------------------------------------------

def normalize_paper_title(title):

    if not title:
        return ""

    return " ".join(
        "".join(
            character
            for character in str(title).lower()
            if character.isalnum() or character.isspace()
        ).split()
    )


def get_paper_id(paper):

    if not paper:
        return ""

    source = (
        str(paper.get("source", ""))
        .lower()
        .strip()
    )

    # ------------------------------------------
    # ZOTERO
    # ------------------------------------------

    if source == "zotero":

        item_id = paper.get("item_id")

        if item_id:
            return f"zotero-{item_id}"

    # ------------------------------------------
    # PUBMED
    # ------------------------------------------

    if source == "pubmed":

        pmid = paper.get("pmid")

        if pmid:
            return f"pubmed-{str(pmid).strip()}"

    # ------------------------------------------
    # DOI FALLBACK
    # ------------------------------------------

    doi = paper.get("doi")

    if doi:

        normalized_doi = (
            str(doi)
            .strip()
            .lower()
        )

        normalized_doi = (
            normalized_doi
            .removeprefix("https://doi.org/")
            .removeprefix("http://doi.org/")
            .removeprefix("doi:")
            .strip()
        )

        return f"doi-{normalized_doi}"

    # ------------------------------------------
    # TITLE FALLBACK
    # ------------------------------------------

    title = paper.get("title")

    if title:
        return f"title-{normalize_paper_title(title)}"

    return ""


# --------------------------------------------------
# SAVE OPENAI API KEY
# --------------------------------------------------
@app.post(
    "/settings/openai-key"
)
def save_openai_api_key(
    settings: OpenAISettingsRequest
):

    api_key = (
        settings.api_key.strip()
    )

    if not api_key:

        raise HTTPException(
            status_code=400,
            detail="OpenAI API key cannot be empty."
        )

    try:

        with open(
            ENV_FILE,
            "w",
            encoding="utf-8"
        ) as file:

            file.write(
                f"OPENAI_API_KEY={api_key}\n"
            )

        # ------------------------------------------
        # UPDATE CURRENT PROCESS ENVIRONMENT
        # ------------------------------------------
        os.environ[
            "OPENAI_API_KEY"
        ] = api_key

        return {
            "success": True
        }

    except Exception as error:

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )
        

# --------------------------------------------------
# GET OPENAI SETTINGS STATUS
# --------------------------------------------------
@app.get(
    "/settings/openai-key"
)
def get_openai_api_key_status():

    api_key = os.getenv(
        "OPENAI_API_KEY",
        ""
    )

    return {
        "configured":
            bool(api_key.strip())
    }


# --------------------------------------------------
# EXTRACT REAL ERROR FROM EXCEPTION GROUP
# --------------------------------------------------
def get_real_exception_message(error):

    if isinstance(
        error,
        BaseExceptionGroup
    ):

        messages = []

        for exception in error.exceptions:

            messages.append(
                get_real_exception_message(
                    exception
                )
            )

        return "; ".join(
            message
            for message in messages
            if message
        )

    return str(error)


# --------------------------------------------------
# GENERATE GRANT PROPOSAL
# --------------------------------------------------
@app.post("/grant-proposal")
async def create_grant_proposal(
    request: GrantProposalRequest
):

    if not request.hypothesis.strip():

        raise HTTPException(
            status_code=400,
            detail="Central hypothesis cannot be empty."
        )

    if not request.source_text.strip():

        raise HTTPException(
            status_code=400,
            detail="Source text cannot be empty."
        )

    job_id = str(
        uuid.uuid4()
    )

    grant_proposal_cancel_events[job_id] = (
        asyncio.Event()
    )

    print(
        "\n================================"
    )
    print(
        "GRANT PROPOSAL ENDPOINT CALLED"
    )
    print(
        "================================"
    )
    print(
        f"Job ID: {job_id}"
    )
    print(
        f"Proposal length: {request.proposal_length}"
    )
    print(
        f"Maximum words: {request.target_words}"
    )
    print(
        f"Maximum pages: {request.max_pages}"
    )
    print(
        f"Required sections: "
        f"{request.required_sections}",
        flush=True
    )

    set_grant_proposal_progress(
        job_id,
        "starting",
        "Starting grant proposal generation...",
        percent=0
    )

    asyncio.create_task(
        run_grant_proposal_job(
            job_id,
            request
        )
    )

    return {
        "jobId": job_id,
        "status": "started"
    }
    

async def run_grant_proposal_job(
    job_id,
    request
):

    try:

        # ------------------------------------------
        # PREPARING
        # ------------------------------------------

        set_grant_proposal_progress(
            job_id,
            "preparing",
            "Preparing the grant proposal...",
            percent=10
        )

        if (
            grant_proposal_cancel_events
                .get(job_id)
                and grant_proposal_cancel_events[job_id].is_set()
        ):
            set_grant_proposal_progress(
                job_id,
                "cancelled",
                "Grant proposal generation cancelled.",
                percent=0,
                completed=True,
                cancelled=True
            )
            return

        # ------------------------------------------
        # GENERATING
        # ------------------------------------------

        set_grant_proposal_progress(
            job_id,
            "generating",
            "Generating the scientific grant proposal...",
            percent=20
        )

        proposal = await asyncio.to_thread(
            generate_grant_proposal,
            request.hypothesis,
            request.source_text,
            request.proposal_length,
            request.target_words,
            request.max_pages,
            request.required_sections
        )

        # ------------------------------------------
        # PROCESSING
        # ------------------------------------------

        set_grant_proposal_progress(
            job_id,
            "processing",
            "Processing the generated proposal...",
            percent=85
        )

        if (
            grant_proposal_cancel_events
                .get(job_id)
                and grant_proposal_cancel_events[job_id].is_set()
        ):
            set_grant_proposal_progress(
                job_id,
                "cancelled",
                "Grant proposal generation cancelled.",
                percent=0,
                completed=True,
                cancelled=True
            )
            return

        # ------------------------------------------
        # FINALIZING
        # ------------------------------------------

        set_grant_proposal_progress(
            job_id,
            "finalizing",
            "Finalizing grant proposal and references...",
            percent=95
        )

        grant_proposal_results[job_id] = {
            "success": True,
            "proposal": proposal
        }
        
        # ------------------------------------------
        # COMPLETED
        # ------------------------------------------

        set_grant_proposal_progress(
            job_id,
            "completed",
            "Grant proposal completed.",
            percent=100,
            completed=True
        )

    except Exception as error:

        print(
            f"[GRANT PROPOSAL ERROR] "
            f"{job_id}: {error}",
            flush=True
        )

        set_grant_proposal_progress(
            job_id,
            "error",
            "Grant proposal generation failed.",
            percent=0,
            completed=True,
            error=str(error)
        )
        
        

@app.get("/grant-proposal/progress/{job_id}")
async def get_grant_proposal_progress(
    job_id: str
):

    progress = grant_proposal_progress.get(
        job_id
    )

    if progress is None:

        raise HTTPException(
            status_code=404,
            detail="Grant proposal job not found."
        )

    response = dict(
        progress
    )

    if (
        progress.get("completed")
        and job_id in grant_proposal_results
    ):

        response["result"] = (
            grant_proposal_results[job_id]
        )

    return response


# --------------------------------------------------
# PUBMED SEARCH FOR MANUAL PAPER ADDITION
# --------------------------------------------------
@app.get("/search-pubmed")
async def search_pubmed_endpoint(
    query: str,
    limit: int = 10
):

    if not query.strip():
        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty."
        )

    # Keep the manual search reasonably small
    limit = max(1, min(limit, 20))

    try:

        # ------------------------------------------
        # ESEARCH
        # ------------------------------------------

        search_url = (
            "https://eutils.ncbi.nlm.nih.gov/"
            "entrez/eutils/esearch.fcgi"
        )

        search_params = {
            "db": "pubmed",
            "term": query,
            "retmode": "json",
            "retmax": limit,
            "sort": "relevance"
        }

        response = await asyncio.to_thread(
            requests.get,
            search_url,
            params=search_params,
            timeout=30
        )

        response.raise_for_status()

        search_data = response.json()

        pmids = (
            search_data
            .get("esearchresult", {})
            .get("idlist", [])
        )

        if not pmids:
            return {
                "query": query,
                "results": []
            }


        # ------------------------------------------
        # ESUMMARY
        # ------------------------------------------

        summary_url = (
            "https://eutils.ncbi.nlm.nih.gov/"
            "entrez/eutils/esummary.fcgi"
        )

        summary_params = {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "json"
        }

        response = await asyncio.to_thread(
            requests.get,
            summary_url,
            params=summary_params,
            timeout=30
        )

        response.raise_for_status()

        summary_data = response.json()

        result_data = summary_data.get(
            "result",
            {}
        )

        # ------------------------------------------
        # BUILD RESULTS
        # ------------------------------------------

        results = []

        for pmid in pmids:

            metadata = result_data.get(
                pmid,
                {}
            )

            if not metadata:
                continue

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

                if article_id.get(
                    "idtype"
                ) == "doi":

                    doi = article_id.get(
                        "value",
                        ""
                    )

                    break


            results.append({

                "source": "pubmed",

                "pmid": pmid,

                "title": metadata.get(
                    "title",
                    ""
                ),

                "authors": authors,

                "year": year,

                "journal": metadata.get(
                    "fulljournalname",
                    ""
                ),

                "volume": metadata.get(
                    "volume",
                    ""
                ),

                "issue": metadata.get(
                    "issue",
                    ""
                ),

                "pages": metadata.get(
                    "pages",
                    ""
                ),

                "doi": doi

            })


        return {
            "query": query,
            "results": results
        }


    except requests.RequestException as error:

        print(
            f"[PUBMED SEARCH ERROR] {error}",
            flush=True
        )

        raise HTTPException(
            status_code=502,
            detail="PubMed search failed."
        )


    except Exception as error:

        print(
            f"[PUBMED SEARCH ERROR] {error}",
            flush=True
        )

        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


# --------------------------------------------------
# GET JOB PROGRESS
# --------------------------------------------------

@app.get("/progress/{job_id}")
async def get_analysis_progress(
    job_id: str
):

    progress = analysis_progress.get(
        job_id
    )

    if progress is None:

        raise HTTPException(
            status_code=404,
            detail="Analysis job not found."
        )

    response = dict(
        progress
    )

    if (
        progress.get("completed")
        and job_id in analysis_results
    ):

        response["result"] = (
            analysis_results[job_id]
        )

    return response


# --------------------------------------------------
# RESEARCH SUMMARY PROGRESS
# --------------------------------------------------
@app.get("/research-summary/progress/{job_id}")
async def get_research_summary_progress(
    job_id: str
):

    progress = research_summary_progress.get(
        job_id
    )

    if progress is None:

        raise HTTPException(
            status_code=404,
            detail="Research summary job not found."
        )

    response = dict(
        progress
    )

    if (
        progress.get("completed")
        and job_id in research_summary_results
    ):

        response["result"] = (
            research_summary_results[job_id]
        )

    return response


# --------------------------------------------------
# RUN NORMAL ANALYSIS IN BACKGROUND
# --------------------------------------------------

async def run_analysis_job(
    job_id: str,
    request: ResearchRequest
):

    try:
        
        cancel_event = analysis_cancel_events.get(
            job_id
        )

        set_progress(
            job_id,
            "starting",
            "Starting scientific analysis",
            percent=0
        )

        # ------------------------------------------
        # PROGRESS CALLBACK
        # ------------------------------------------

        def progress_callback(
            stage,
            message,
            percent=None,
            current=None,
            total=None
        ):

            # ----------------------------------
            # CHECK FOR CANCELLATION
            # ----------------------------------

            if (
                cancel_event
                and cancel_event.is_set()
            ):

                raise asyncio.CancelledError()

            set_progress(
                job_id,
                stage,
                message,
                current=current,
                total=total,
                percent=percent
            )


        # ------------------------------------------
        # RUN ANALYSIS
        # ------------------------------------------

        results = await main(

            user_question=request.question,
            search_source=request.search_source,
            analysis_mode=request.analysis_mode,
            query_limit=request.query_limit,
            search_limit=request.papers_per_query,
            max_total=request.max_total_papers,
            job_id=job_id,
            progress_callback=progress_callback,
        )
        
        # ----------------------------------
        # CHECK IF CANCELLED
        # ----------------------------------

        if (
            cancel_event
            and cancel_event.is_set()
        ):

            raise asyncio.CancelledError()
        
        # ------------------------------------------
        # STORE RESULTS
        # ------------------------------------------

        analysis_results[job_id] = (
            results
        )

        # ------------------------------------------
        # MARK COMPLETE
        # ------------------------------------------

        set_progress(
            job_id,
            "complete",
            "Analysis complete",
            percent=100,
            completed=True
        )

    
    except asyncio.CancelledError:

        print(
            f"Analysis job {job_id} was cancelled.",
            flush=True
        )

        analysis_progress[job_id] = {

            "stage": "cancelled",
            "message": "Analysis cancelled by user",
            "current": None,
            "total": None,
            "percent": analysis_progress
                .get(job_id, {})
                .get("percent", 0),
            "completed": True,
            "error": None,
            "cancelled": True
        }


    except Exception as error:

        print(
            f"\nAnalysis job failed: {error}",
            flush=True
        )

        analysis_progress[job_id] = {

            "stage": "error",
            "message": str(error),
            "current": None,
            "total": None,
            "percent": 0,
            "completed": True,
            "error": str(error)
        }


    finally:

        analysis_cancel_events.pop(
            job_id,
            None
        )


# --------------------------------------------------
# RUN RESEARCH SUMMARY JOB
# --------------------------------------------------
async def run_research_summary_job(
    job_id: str,
    request: ResearchSummaryRequest
):

    try:

        cancel_event = research_summary_cancel_events.get(
            job_id
        )

        # ------------------------------------------
        # INITIAL PROGRESS
        # ------------------------------------------

        set_research_summary_progress(
            job_id,
            "starting",
            "Starting research summary",
            percent=0
        )

        # ------------------------------------------
        # PROGRESS CALLBACK
        # ------------------------------------------

        def progress_callback(
            stage,
            message,
            percent=None,
            current=None,
            total=None
        ):

            # ----------------------------------
            # CHECK FOR CANCELLATION
            # ----------------------------------

            if (
                cancel_event
                and cancel_event.is_set()
            ):

                raise asyncio.CancelledError()

            set_research_summary_progress(
                job_id,
                stage,
                message,
                current=current,
                total=total,
                percent=percent
            )

        # ------------------------------------------
        # SELECTED PAPERS
        # ------------------------------------------

        paper_request = request.paper_request

        if not paper_request.strip():
            raise ValueError(
                "No papers were specified for the research summary."
            )

        print("\n")
        print("=" * 70)
        print("RESEARCH SUMMARY")
        print("=" * 70)

        print(
            "\nRequested papers:",
            flush=True
        )

        print(
            paper_request,
            flush=True
        )

        # ------------------------------------------
        # STEP 1: READ COMPLETE PAPERS
        # ------------------------------------------

        progress_callback(
            "zotero_matching",
            "Searching Zotero for requested papers",
            percent=10
        )

        selected_papers = await find_requested_papers_in_zotero(
            paper_request,
            progress_callback=progress_callback
        )
        
        print(
            f"\nRequested papers found in Zotero: "
            f"{len(selected_papers)}",
            flush=True
        )

        if (
            cancel_event
            and cancel_event.is_set()
        ):
            raise asyncio.CancelledError()

        if not selected_papers:
            raise ValueError(
                "None of the requested papers were found "
                "in Zotero with an available full-text attachment."
            )

        progress_callback(
            "reading",
            "Reading complete Zotero papers",
            percent=25,
            current=0,
            total=len(selected_papers)
        )

        writing_papers = await extract_writing_papers(
            selected_papers
        )

        # ------------------------------------------
        # CHECK CANCELLATION
        # ------------------------------------------

        if (
            cancel_event
            and cancel_event.is_set()
        ):

            raise asyncio.CancelledError()

        if not writing_papers:

            raise ValueError(
                "No complete papers could be read."
            )

        print(
            f"\nComplete papers read: "
            f"{len(writing_papers)}",
            flush=True
        )

        # ------------------------------------------
        # STEP 2: ANALYZE EACH PAPER
        # ------------------------------------------

        progress_callback(
            "paper_analysis",
            "Analyzing scientific papers",
            percent=40,
            current=0,
            total=len(writing_papers)
        )

        paper_analyses = await asyncio.to_thread(
            analyze_papers_for_writing,
            writing_papers,
            request.research_topic
        )

        # ------------------------------------------
        # CHECK CANCELLATION
        # ------------------------------------------

        if (
            cancel_event
            and cancel_event.is_set()
        ):

            raise asyncio.CancelledError()

        if not paper_analyses:

            raise ValueError(
                "No paper analyses were produced."
            )

        print(
            f"\nPaper analyses completed: "
            f"{len(paper_analyses)}",
            flush=True
        )

        # ------------------------------------------
        # STEP 3: SYNTHESIZE RESEARCH SUMMARY
        # ------------------------------------------

        progress_callback(
            "synthesis",
            "Synthesizing research summary",
            percent=75
        )

        research_summary = await asyncio.to_thread(
            synthesize_research_summary,
            paper_analyses,
            request.research_topic,
            request.purpose,
            request.target_words,
            request.max_pages,
            request.required_sections
        )

        # ------------------------------------------
        # CHECK CANCELLATION
        # ------------------------------------------

        if (
            cancel_event
            and cancel_event.is_set()
        ):

            raise asyncio.CancelledError()

        # ------------------------------------------
        # STORE RESULTS
        # ------------------------------------------

        research_summary_results[job_id] = {

            "research_summary":
                research_summary,

            "paper_analyses":
                paper_analyses,

            "papers_read":
                writing_papers
        }

        # ------------------------------------------
        # MARK COMPLETE
        # ------------------------------------------

        set_research_summary_progress(
            job_id,
            "complete",
            "Research summary complete",
            percent=100,
            completed=True
        )

        print(
            "\nResearch summary completed successfully.",
            flush=True
        )

    # ------------------------------------------
    # CANCELLED
    # ------------------------------------------

    except asyncio.CancelledError:

        print(
            f"Research summary job {job_id} "
            f"was cancelled.",
            flush=True
        )

        research_summary_progress[job_id] = {

            "stage": "cancelled",

            "message":
                "Research summary cancelled by user",

            "current": None,

            "total": None,

            "percent":
                research_summary_progress
                .get(job_id, {})
                .get("percent", 0),

            "completed": True,

            "error": None,

            "cancelled": True
        }

    # ------------------------------------------
    # ERROR
    # ------------------------------------------

    except Exception as error:

        real_error = get_real_exception_message(
            error
        )

        print(
            f"\nResearch summary job failed: "
            f"{real_error}",
            flush=True
        )

        research_summary_progress[job_id] = {

            "stage": "error",
            "message": real_error,
            "current": None,
            "total": None,
            "percent": 0,
            "completed": True,
            "error": real_error
        }

    # ------------------------------------------
    # CLEANUP
    # ------------------------------------------

    finally:

        research_summary_cancel_events.pop(
            job_id,
            None
        )



# --------------------------------------------------
# RUN REANALYSIS IN BACKGROUND
# --------------------------------------------------
async def run_reanalysis_job(
    job_id: str,
    question: str,
    included_papers,
    review_included_papers,
    review_excluded_papers
):

    try:

        # ------------------------------------------
        # GET CANCEL EVENT
        # ------------------------------------------

        cancel_event = analysis_cancel_events.get(
            job_id
        )

        # ------------------------------------------
        # STARTING
        # ------------------------------------------

        set_progress(
            job_id,
            "starting",
            "Starting scientific re-analysis",
            percent=0
        )

        # ------------------------------------------
        # PROGRESS CALLBACK
        # ------------------------------------------

        def progress_callback(
            stage,
            message,
            percent=None,
            current=None,
            total=None
        ):

            # ----------------------------------
            # CHECK FOR CANCELLATION
            # ----------------------------------

            if (
                cancel_event
                and cancel_event.is_set()
            ):

                raise asyncio.CancelledError()

            set_progress(
                job_id,
                stage,
                message,
                current=current,
                total=total,
                percent=percent
            )

        # ------------------------------------------
        # RUN REANALYSIS
        # ------------------------------------------

        results = await reanalyze_existing_papers(

            question,
            included_papers,
            review_included_papers=review_included_papers,
            review_excluded_papers=review_excluded_papers,
            progress_callback=progress_callback
        )

        # ------------------------------------------
        # CHECK IF CANCELLED
        # ------------------------------------------

        if (
            cancel_event
            and cancel_event.is_set()
        ):

            raise asyncio.CancelledError()

        # ------------------------------------------
        # STORE RESULTS
        # ------------------------------------------

        analysis_results[job_id] = (
            results
        )

        # ------------------------------------------
        # COMPLETE
        # ------------------------------------------

        set_progress(
            job_id,
            "complete",
            "Re-analysis complete",
            percent=100,
            completed=True
        )

        print(
            "\nRe-analysis complete.",
            flush=True
        )

    # ----------------------------------------------
    # CANCELLED
    # ----------------------------------------------

    except asyncio.CancelledError:

        print(
            f"Re-analysis job {job_id} was cancelled.",
            flush=True
        )

        set_progress(
            job_id,
            "cancelled",
            "Re-analysis cancelled by user",
            percent=analysis_progress
                .get(job_id, {})
                .get("percent", 0),
            completed=True,
            cancelled=True
        )

    # ----------------------------------------------
    # ERROR
    # ----------------------------------------------

    except Exception as error:

        print(
            f"\nRe-analysis failed: {error}",
            flush=True
        )

        set_progress(
            job_id,
            "error",
            "Re-analysis failed",
            percent=0,
            completed=True,
            error=str(error)
        )

        print(
            f"[PROGRESS ERROR] {error}",
            flush=True
        )

    # ----------------------------------------------
    # CLEAN UP
    # ----------------------------------------------

    finally:

        analysis_cancel_events.pop(
            job_id,
            None
        )


# --------------------------------------------------
# START ANALYSIS
# --------------------------------------------------

@app.post("/analyze")
async def analyze_research(
    request: ResearchRequest
):

    job_id = str(
        uuid.uuid4()
    )

    analysis_cancel_events[job_id] = asyncio.Event()

    print(
        "\n================================"
    )

    print(
        "ANALYSIS ENDPOINT CALLED"
    )

    print(
        "================================"
    )

    print(
        f"Job ID: {job_id}"
    )

    print(
        f"Question: {request.question}",
        flush=True
    )

    print(
        f"Search source: "
        f"{request.search_source}",
        flush=True
    )

    print(
        f"Query limit: "
        f"{request.query_limit}",
        flush=True
    )

    print(
        f"Papers per query: "
        f"{request.papers_per_query}",
        flush=True
    )

    print(
        f"Maximum total papers: "
        f"{request.max_total_papers}",
        flush=True
    )


    # ------------------------------------------
    # INITIAL PROGRESS
    # ------------------------------------------

    set_progress(
        job_id,
        "starting",
        "Starting scientific analysis",
        percent=0
    )

    # ------------------------------------------
    # START BACKGROUND JOB
    # ------------------------------------------

    asyncio.create_task(

        run_analysis_job(
            job_id,
            request
        )
    )

    # ------------------------------------------
    # RETURN JOB ID
    # ------------------------------------------

    return {

        "jobId": job_id,

        "status": "started"
    }
    
    

# --------------------------------------------------
# RESEARCH SUMMARY ENDPOINT
# --------------------------------------------------
@app.post("/research-summary")
async def research_summary(
    request: ResearchSummaryRequest
):

    job_id = str(
        uuid.uuid4()
    )

    research_summary_cancel_events[job_id] = asyncio.Event()

    print(
        "\n================================"
    )

    print(
        "RESEARCH SUMMARY ENDPOINT CALLED"
    )

    print(
        "================================"
    )

    print(
        f"Job ID: {job_id}"
    )

    print(
        f"Research topic: "
        f"{request.research_topic}",
        flush=True
    )

    print(
        f"Purpose: "
        f"{request.purpose}",
        flush=True
    )

    print(
        f"Maximum words: "
        f"{request.target_words}",
        flush=True
    )

    print(
        f"Maximum pages: "
        f"{request.max_pages}",
        flush=True
    )

    print(
        f"Required sections: "
        f"{request.required_sections}",
        flush=True
    )

    # ------------------------------------------
    # INITIAL PROGRESS
    # ------------------------------------------

    set_research_summary_progress(
        job_id,
        "starting",
        "Starting research summary",
        percent=0
    )

    # ------------------------------------------
    # START BACKGROUND JOB
    # ------------------------------------------

    asyncio.create_task(

        run_research_summary_job(
            job_id,
            request
        )
    )

    # ------------------------------------------
    # RETURN JOB ID
    # ------------------------------------------

    return {

        "jobId": job_id,

        "status": "started"
    }


# --------------------------------------------------
# START REANALYSIS
# --------------------------------------------------

@app.post("/reanalyze")
async def reanalyze_research(
    request: ReanalyzeRequest
):

    print("\n")
    print("================================")
    print("REANALYSIS ENDPOINT CALLED")
    print("================================")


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

    print(
    f"Review included papers: "
    f"{len(request.review_included_papers)}"
    )

    print(
        f"Review excluded papers: "
        f"{len(request.review_excluded_papers)}"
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

        +

        request.pubmed_papers
    )


    print(
        f"Total papers before exclusion: "
        f"{len(all_papers)}"
    )

    # ------------------------------------------
    # FILTER EXCLUDED PAPERS
    # ------------------------------------------

    included_papers = []

    for paper in all_papers:

        identifier = get_paper_id(
            paper
        )

        print(
            f"[PAPER ID] "
            f"{paper.get('source')} | "
            f"{paper.get('title')} | "
            f"{identifier}",
            flush=True
        )

        if (
            identifier not in excluded_identifiers
        ):

            included_papers.append(
                paper
            )

    print(
        f"Papers remaining after exclusion: "
        f"{len(included_papers)}"
    )


    # ------------------------------------------
    # CREATE JOB ID
    # ------------------------------------------

    job_id = str(
        uuid.uuid4()
    )

    analysis_cancel_events[job_id] = (
        asyncio.Event()
    )

    print(
        f"Re-analysis Job ID: {job_id}"
    )


    # ------------------------------------------
    # INITIAL PROGRESS
    # ------------------------------------------

    set_progress(
        job_id,
        "starting",
        "Starting scientific re-analysis",
        percent=0
    )

    # ------------------------------------------
    # START BACKGROUND REANALYSIS
    # ------------------------------------------

    asyncio.create_task(

        run_reanalysis_job(
            job_id,
            request.question,
            included_papers,
            request.review_included_papers,
            request.review_excluded_papers
        )
    )

    # ------------------------------------------
    # RETURN JOB ID IMMEDIATELY
    # ------------------------------------------

    return {
        "jobId": job_id,
        "status": "started"
    }


# --------------------------------------------------
# CANCEL ANALYSIS OR REANALYSIS
# --------------------------------------------------

@app.post("/cancel/{job_id}")
async def cancel_analysis(job_id: str):

    if job_id not in analysis_progress:

        raise HTTPException(
            status_code=404,
            detail="Analysis job not found."
        )

    progress = analysis_progress[job_id]

    # ------------------------------------------
    # DO NOT CANCEL FINISHED JOB
    # ------------------------------------------

    if progress.get("completed"):

        return {
            "status": "already_completed"
        }

    # ------------------------------------------
    # GET CANCEL EVENT
    # ------------------------------------------

    cancel_event = analysis_cancel_events.get(
        job_id
    )

    if cancel_event:

        cancel_event.set()

        set_progress(
            job_id,
            "cancelling",
            "Cancelling analysis...",
            percent=progress.get(
                "percent",
                0
            )
        )

        return {
            "status": "cancelling"
        }

    return {
        "status": "cancelling"
    }