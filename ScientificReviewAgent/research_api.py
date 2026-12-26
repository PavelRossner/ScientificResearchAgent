from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Any
from integrated_research_agent_zotero_pubmed import (
    main,
    reanalyze_existing_papers,
    generate_grant_proposal,
    extract_writing_papers,
    analyze_papers_for_writing,
    synthesize_research_summary,
    find_requested_papers_in_zotero,
    APIConnectionError
)
from pathlib import Path
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from email.header import decode_header, make_header

import asyncio
import uuid
import os
import sys
import logging
import requests
import csv
import io
import re
import unicodedata


# --------------------------------------------------
# APPLICATION LOGGER
# --------------------------------------------------

logger = logging.getLogger("ScientificResearchAgent")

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
# DECODING HELPER
# --------------------------------------------------
def decode_upload_filename(filename: str) -> str:
    """Decode RFC 2047 encoded filenames received in multipart uploads."""
    if not filename:
        return "unnamed.pdf"

    try:
        decoded = str(make_header(decode_header(filename)))
        return decoded
    except Exception as exc:
        print(
            f"[PDF FILENAME WARNING] Could not decode "
            f"{filename!r}: {exc}",
            flush=True
        )
        return filename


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

        # ------------------------------------------
        # CREATE ERROR IDENTIFIER
        # ------------------------------------------

        error_id = str(uuid.uuid4())[:8]

        # ------------------------------------------
        # LOG FULL TECHNICAL ERROR
        # ------------------------------------------

        logger.exception(
            "Grant proposal generation failed | "
            "Job ID: %s | Error ID: %s",
            job_id,
            error_id
        )

        # ------------------------------------------
        # USER-FRIENDLY ERROR MESSAGE
        # ------------------------------------------

        user_message = (
            "The grant proposal could not be generated "
            "because an unexpected error occurred. "
            "Please try again. If the problem persists, "
            "contact the administrator and provide the "
            f"error reference: {error_id}."
        )

        # ------------------------------------------
        # UPDATE JOB STATUS
        # ------------------------------------------

        set_grant_proposal_progress(
            job_id,
            "error",
            user_message,
            percent=0,
            completed=True,
            error=user_message,
            error_id=error_id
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

        # ------------------------------------------
        # CREATE ERROR IDENTIFIER
        # ------------------------------------------

        error_id = str(uuid.uuid4())[:8]

        # ------------------------------------------
        # LOG FULL TECHNICAL ERROR
        # ------------------------------------------

        logger.exception(
            "Scientific analysis failed | "
            "Job ID: %s | Error ID: %s",
            job_id,
            error_id
        )

        # ------------------------------------------
        # IDENTIFY THE TYPE OF ERROR
        # ------------------------------------------

        error_details = []

        def collect_exception_details(current_error):

            if current_error is None:
                return

            error_details.append(str(current_error))

            # Handle nested ExceptionGroups
            if isinstance(current_error, BaseExceptionGroup):

                for nested_error in current_error.exceptions:
                    collect_exception_details(nested_error)

            # Handle normal exception chains
            if current_error.__cause__ is not None:
                collect_exception_details(
                    current_error.__cause__
                )

            elif current_error.__context__ is not None:
                collect_exception_details(
                    current_error.__context__
                )


        collect_exception_details(error)

        error_text = " ".join(error_details).lower()

        # ------------------------------------------
        # USER-FRIENDLY ERROR MESSAGE
        # ------------------------------------------

        if "beaver" in error_text:

            user_message = (
                "The Beaver integration for Zotero is unavailable. "
                "Please make sure Zotero is running and Beaver is enabled, "
                "then try again."
            )

        elif (
            isinstance(error, RuntimeError)
            and "zotero" in error_text
        ) or (
            "127.0.0.1:23119" in error_text
            or "localhost:23119" in error_text
        ):
            user_message = (
                "Zotero is not running or its local API is unavailable. "
                "Please start Zotero and make sure its local API is "
                "accessible, then try again."
            )
            
        elif (
            isinstance(error, RuntimeError)
            and "pubmed" in error_text
        ):

            user_message = str(error)
            
        elif isinstance(error, APIConnectionError):

            user_message = (
                "The application could not connect to the OpenAI API. "
                "Please check your internet connection and network settings, "
                "then try again."
            )

        elif isinstance(error, requests.exceptions.ConnectionError):

            user_message = (
                "The application could not connect to an external service. "
                "Please check your internet connection and try again."
            )

        else:

            user_message = (
                "The scientific analysis could not be completed "
                "because an unexpected error occurred. "
                "Please try again. If the problem persists, "
                "contact the administrator and provide the "
                f"error reference: {error_id}."
            )

        # ------------------------------------------
        # UPDATE JOB STATUS
        # ------------------------------------------

        analysis_progress[job_id] = {

            "stage": "error",

            "message": user_message,

            "current": None,

            "total": None,

            "percent": 0,

            "completed": True,

            "error": user_message,

            "error_id": error_id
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

        # --------------------------------------
        # CREATE ERROR IDENTIFIER
        # --------------------------------------

        error_id = str(uuid.uuid4())[:8]

        # --------------------------------------
        # LOG FULL TECHNICAL ERROR
        # --------------------------------------

        logger.exception(
            "Research summary failed | "
            "Job ID: %s | Error ID: %s",
            job_id,
            error_id
        )

        # --------------------------------------
        # USER-FRIENDLY ERROR MESSAGE
        # --------------------------------------

        if isinstance(error, RuntimeError) and "Zotero" in str(error):

            user_message = (
                "Zotero is not running or its local API is unavailable. "
                "Please start Zotero and try again."
            )

        elif isinstance(error, ValueError):

            user_message = str(error)

        else:

            user_message = (
                "The research summary could not be completed "
                "because an unexpected error occurred. "
                "Please try again. If the problem persists, "
                "contact the administrator and provide the "
                f"error reference: {error_id}."
            )

        # --------------------------------------
        # UPDATE JOB STATUS
        # --------------------------------------

        research_summary_progress[job_id] = {

            "stage": "error",

            "message": user_message,

            "current": None,

            "total": None,

            "percent": 0,

            "completed": True,

            "error": user_message,

            "error_id": error_id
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

        # ------------------------------------------
        # CREATE ERROR IDENTIFIER
        # ------------------------------------------

        error_id = str(uuid.uuid4())[:8]

        # ------------------------------------------
        # LOG FULL TECHNICAL ERROR
        # ------------------------------------------

        logger.exception(
            "Scientific re-analysis failed | "
            "Job ID: %s | Error ID: %s",
            job_id,
            error_id
        )

        # ------------------------------------------
        # USER-FRIENDLY ERROR MESSAGE
        # ------------------------------------------

        user_message = (
            "The scientific re-analysis could not be completed "
            "because an unexpected error occurred. "
            "Please try again. If the problem persists, "
            "contact the administrator and provide the "
            f"error reference: {error_id}."
        )

        # ------------------------------------------
        # UPDATE JOB STATUS
        # ------------------------------------------

        set_progress(
            job_id,
            "error",
            user_message,
            percent=0,
            completed=True,
            error=user_message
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


# --------------------------------------------------
# LOCAL PDF LITERATURE OVERVIEW
# --------------------------------------------------
@app.post("/pdf-literature-review")
async def pdf_literature_review(
    question: str = Form(...),
    files: List[UploadFile] = File(...)
):
    """Extract selected PDF articles and synthesize a source-grounded overview."""
    if not question.strip():
        raise HTTPException(status_code=400, detail="Please provide a research question.")
    if not files:
        raise HTTPException(status_code=400, detail="Select at least one PDF file.")
    if len(files) > 30:
        raise HTTPException(status_code=400, detail="A maximum of 30 PDF files can be processed at once.")

    try:
        from pypdf import PdfReader
    except ImportError:
        raise HTTPException(status_code=503, detail="PDF support is not installed. Install the pypdf package in the research-agent environment.")

    extracted = []
    total_bytes = 0
    for upload in files:
        raw_name = upload.filename or "unnamed.pdf"
        name = decode_upload_filename(raw_name)

        print(
            f"[PDF UPLOAD] Original: {raw_name!r}; "
            f"Decoded: {name!r}",
            flush=True
        )                      
        
        if not name.lower().endswith(".pdf"):
            continue
        content = await upload.read()
        total_bytes += len(content)
        if len(content) > 25 * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"{name} exceeds the 25 MB per-file limit.")
        if total_bytes > 100 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="The total upload exceeds the 100 MB limit.")


        try:
            reader = PdfReader(io.BytesIO(content))
            pages = []

            for page in reader.pages:
                pages.append(page.extract_text() or "")

            text_content = "\n".join(
                f"[Page {i + 1}]\n{page}"
                for i, page in enumerate(pages)
            ).strip()

            # IMPORTANT: Store successfully extracted PDFs.
            text_content = "\n".join(
                f"[Page {i + 1}]\n{page}"
                for i, page in enumerate(pages)
            ).strip()

            char_count = len(text_content)

            if text_content:
                warning = None
            else:
                warning = (
                    "No extractable text was found. "
                    "The PDF may be scanned or image-only and may require OCR."
                )

            extracted.append({
                "filename": name,
                "pages": len(pages),
                "text": text_content,
                "warning": warning
            })

            print(
                f"[PDF EXTRACTION] {name}: "
                f"{len(pages)} pages, "
                f"{char_count} extracted characters, "
                f"status={'OK' if text_content else 'NO TEXT'}",
                flush=True
            )

        except Exception as exc:
            extracted.append({
                "filename": name,
                "pages": 0,
                "text": "",
                "warning": f"Could not read PDF: {str(exc)[:250]}"
            })

            print(
                f"[PDF EXTRACTION ERROR] {name}: {exc}",
                flush=True
            )


        usable = [
            item for item in extracted
            if item["text"].strip()
        ]

        print(
            f"[PDF EXTRACTION SUMMARY] "
            f"Received: {len(files)}; "
            f"Extracted with text: {len(usable)}; "
            f"Without usable text: {len(extracted) - len(usable)}",
            flush=True
        )
           
    if not usable:
        return {"question": question, "overview": "No extractable PDF text was found. Scanned PDFs require OCR before they can be summarized.", "articles": [{"filename": x["filename"], "pages": x["pages"], "warning": x["warning"]} for x in extracted]}

    try:
        from integrated_research_agent_zotero_pubmed import get_openai_client
        client = get_openai_client()
        model = os.getenv("RESEARCH_OVERVIEW_MODEL", "gpt-5.6-luna")
        article_summaries = []
        for article in usable:
            response = await asyncio.to_thread(
                client.chat.completions.create,
                model=model,
                messages=[
                    {"role": "system", "content": "You are a careful scientific literature reviewer. Use only the supplied article text. Do not invent details. State when information is unavailable. Preserve author/title details only when explicitly present."},                    
                    {
                        "role": "user",
                        "content": (
                            f"Research question: {question}\n\n"
                            "Analyze this article using only its supplied text.\n\n"
                            "FIRST, provide a bibliographic block using exactly the following "
                            "labels, each on a separate line. Include only information explicitly "
                            "available in the article:\n"
                            "Authors:\n"
                            "Year:\n"
                            "Title:\n"
                            "Journal:\n"
                            "Volume:\n"
                            "Issue:\n"
                            "Pages:\n"
                            "DOI:\n\n"
                            "Do not include [Page N] markers in this bibliographic block. "
                            "Do not invent missing information. Leave unavailable fields empty.\n\n"
                            "THEN provide:\n"
                            "1. Aim\n"
                            "2. Model/population and methods\n"
                            "3. Principal findings relevant to the research question\n"
                            "4. Limitations\n"
                            "5. Relevance to the review\n\n"
                            "Use the supplied [Page N] markers when citing information in "
                            "the analytical sections.\n\n"
                            f"Source file: {article['filename']}\n\n"
                            f"ARTICLE TEXT:\n{article['text']}"
                        )
                    }
                ],
            )
            article_summaries.append({"filename": article["filename"], "pages": article["pages"], "summary": response.choices[0].message.content or "No summary returned."})
            
            print(
            f"[PDF ARTICLE SUMMARIES] "
            f"Successfully summarized: {len(article_summaries)} "
            f"of {len(usable)} usable PDFs",
            flush=True
        )

        for article in article_summaries:
            print(
                f"[PDF ARTICLE SUMMARY] {article['filename']}",
                flush=True
            )

        summary_payload = "\n\n".join(f"SOURCE: {a['filename']}\n{a['summary']}" for a in article_summaries)
        final_response = await asyncio.to_thread(
            client.chat.completions.create,
            model=model,
            messages=[
                {
                "role": "system",
                "content": (
                    "Write a rigorous scientific literature overview based exclusively "
                    "on the supplied article-level analyses. "

                    "CITATION REQUIREMENTS:\n"
                    "1. Cite study-specific findings using numbered in-text citations "
                    "in square brackets, e.g. [1], [2], or [1, 3].\n"
                    "2. Citation numbers must correspond exactly to the SOURCE NUMBER "
                    "assigned to each uploaded PDF.\n"
                    "3. Do not cite sources by PDF filename.\n"
                    "4. Do not invent citation numbers or references.\n"
                    "5. Use the same citation number consistently throughout the text.\n\n"

                    "Separate evidence reported by individual studies from "
                    "cross-study interpretation. Identify disagreements, "
                    "limitations, and research gaps."
                )
            },
                {
                "role": "user",
                "content": (
                    f"Research question: {question}\n\n"
                    "Prepare a structured preliminary literature overview of this batch. "
                    "Use appropriate scientific headings and synthesize the findings "
                    "from the supplied article analyses. "
                    "based exclusively on the supplied article analyses. "
                    "Synthesize findings across studies rather than simply "
                    "repeating the individual article summaries. "
                    "Compare consistent and conflicting findings, discuss "
                    "limitations and evidence gaps, and distinguish direct "
                    "experimental evidence from interpretation. "
                    "Add source filenames and page numbers in citations where available. "
                    "Do not invent results, references, or unsupported conclusions. "
                    "Explicitly state that this is a synthesis of uploaded PDFs, "
                    "not an exhaustive database search.\n\n"
                    f"ARTICLE ANALYSES:\n{summary_payload}"
                )
            }
            ],
        )
        return {
            "question": question,
            "overview": final_response.choices[0].message.content or "No overview returned.",
            "articles": [{"filename": a["filename"], "pages": a["pages"], "summary": a["summary"], "warning": None} for a in article_summaries] + [{"filename": x["filename"], "pages": x["pages"], "warning": x["warning"]} for x in extracted if x["warning"]],
            "sourceType": "full_text_pdf",
            "model": model
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PDF literature review failed: {str(exc)[:500]}")


@app.post("/pdf-literature-review/synthesize")
async def synthesize_pdf_literature_review(request: dict):
    """Combine the results of multiple PDF batches into one source-grounded review."""
    question = str(request.get("question") or "").strip()
    batches = request.get("batches") or []
    articles = request.get("articles") or []
    
    target_words = request.get("targetWords")
    max_pages = request.get("maxPages")
    required_sections = str(
        request.get("requiredSections") or ""
    ).strip()

    length_instruction = ""

    if target_words:
        target_words = int(target_words)
    elif max_pages:
        max_pages = int(max_pages)
        target_words = max_pages * 400

    if target_words:
        length_instruction = (
            f"Target approximately {target_words:,} words. "
            f"Treat {target_words:,} words as a strict maximum. "
            "Do not exceed this limit. Prioritize the most relevant "
            "scientific findings."
        )

    if required_sections:
        section_instruction = (
            "Use exactly the following main section headings, "
            "in the specified order. Do not add other main headings:\n"
            f"{required_sections}\n"
        )
    else:
        section_instruction = (
            "Use an appropriate scientific literature review structure."
        )

    if not question:
        raise HTTPException(status_code=400, detail="Please provide a research question.")
    if not isinstance(batches, list) or not batches:
        raise HTTPException(status_code=400, detail="No PDF batch results were supplied for synthesis.")


    # --------------------------------------------------
    # BUILD SYNTHESIS EVIDENCE
    # --------------------------------------------------

    # Individual article analyses are the authoritative
    # evidence. Batch overviews are used only as a fallback.

    source_articles = (
        articles if isinstance(articles, list) and articles
        else [
            article
            for batch in batches
            if isinstance(batch, dict)
            for article in (batch.get("articles") or [])
        ]
    )

    evidence_parts = []
    seen = set()
    article_count = 0

    for item in source_articles:

        if not isinstance(item, dict):
            continue

        summary = str(item.get("summary") or "").strip()
        filename = str(item.get("filename") or "Unknown PDF").strip()

        if not summary:
            print(
                f"[PDF SYNTHESIS WARNING] "
                f"No article summary: {filename}",
                flush=True
            )
            continue

        key = (filename.lower(), summary)

        if key in seen:
            continue

        seen.add(key)
        article_count += 1

        evidence_parts.append(
            f"SOURCE NUMBER: {article_count}\n"
            f"SOURCE FILE: {filename}\n"
            f"PAGES: {item.get('pages', 'not specified')}\n"
            f"ARTICLE ANALYSIS:\n{summary}"
        )

    # Use batch overviews only when individual article
    # analyses are not available.
    if article_count == 0:

        for index, batch in enumerate(batches, start=1):

            if not isinstance(batch, dict):
                continue

            overview = str(batch.get("overview") or "").strip()

            if overview:
                evidence_parts.append(
                    f"BATCH {batch.get('batch', index)} OVERVIEW:\n"
                    f"{overview}"
                )

    if not evidence_parts:
        raise HTTPException(
            status_code=400,
            detail="No usable PDF article analyses or batch overviews were supplied."
        )

    print(
        f"[PDF SYNTHESIS] "
        f"Article analyses included: {article_count}",
        flush=True
    )

    evidence = "\n\n---\n\n".join(evidence_parts)

    # Never silently truncate the evidence.
    if len(evidence) > 100000:
        raise HTTPException(
            status_code=413,
            detail=(
                f"The combined article analyses contain {len(evidence):,} "
                "characters, exceeding the current 100,000-character "
                "synthesis limit. Reduce the number of PDFs or process "
                "them in smaller batches."
            )
        )

    try:
        from integrated_research_agent_zotero_pubmed import get_openai_client
        client = get_openai_client()
        model = os.getenv("RESEARCH_OVERVIEW_MODEL", "gpt-5.6-luna")
        evidence = "\n\n---\n\n".join(evidence_parts)
        # Keep synthesis input bounded to avoid accidentally sending an oversized prompt.
        evidence = evidence[:100000]
        response = await asyncio.to_thread(
            client.chat.completions.create,
            model=model,
            max_completion_tokens=10000,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an expert scientific literature reviewer. "
                        "Prepare a comprehensive, detailed and critically balanced "
                        "narrative literature overview using exclusively the supplied "
                        "article analyses. "
                        "Follow the user's requested section structure STRICTLY. "
                        "Use exactly the requested main section headings, in the "
                        "specified order. Do not introduce additional main sections "
                        "or headings that were not requested. "
                        "Discuss limitations, disagreements, methodological differences "
                        "and research gaps within the requested sections rather than "
                        "creating separate sections for them. "
                        "Consider all supplied articles and integrate their findings "
                        "rather than producing a sequence of short individual summaries. "
                        "Distinguish direct experimental evidence from interpretation. "
                        "Do not invent findings, citations, authors or bibliographic details. "
                        "Cite every study-specific finding using numbered in-text "
                        "citations in square brackets, e.g. [1], [2], or [1, 3]. "
                        "Numbers must correspond exactly to the supplied SOURCE NUMBER. "
                        "Never invent citation numbers."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Research question: {question}\n\n"

                        f"{length_instruction}\n\n"
                        f"{section_instruction}\n\n"

                        "IMPORTANT REQUIREMENTS:\n"
                        "1. The specified word limit is a strict maximum. Do not exceed it.\n"
                        "2. Follow the requested section headings exactly and in the specified order. "
                        "Do not introduce additional main sections.\n"
                        "3. Allocate the available words across the requested sections, "
                        "giving appropriate space to the most important scientific findings.\n"
                        "4. Prepare a substantial, integrated scientific narrative, "
                        "not a brief executive summary.\n"
                        "5. Do not sacrifice scientific accuracy or invent findings "
                        "merely to reach the target length.\n\n"

                        f"ARTICLE ANALYSES:\n{evidence}"
                    )
                },
            ],
        )
        return {
            "question": question,
            "overview": response.choices[0].message.content or "No overview returned.",
            "articles": articles if isinstance(articles, list) else [],
            "sourceType": "full_text_pdf",
            "model": model,
            "batchesProcessed": len(batches),
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PDF literature synthesis failed: {str(exc)[:500]}")


# --------------------------------------------------
# WEB OF SCIENCE EXPORT IMPORT / ABSTRACT-BASED OVERVIEW
# --------------------------------------------------
def _parse_ris_records(text: str):
    records, current = [], {}
    for line in text.splitlines():
        match = re.match(r"^([A-Z0-9]{2})  -\s?(.*)$", line)
        if not match:
            continue
        tag, value = match.group(1), match.group(2).strip()
        if tag == "TY" and current:
            records.append(current)
            current = {}
        mapping = {"TI": "title", "T1": "title", "AU": "authors", "A1": "authors", "PY": "year", "Y1": "year", "JO": "journal", "JF": "journal", "DO": "doi", "AB": "abstract", "UR": "url", "DI": "doi", "TI": "title"}
        if tag in mapping and value:
            key = mapping[tag]
            if key == "authors":
                current.setdefault(key, []).append(value)
            elif key not in current or not current[key]:
                current[key] = value
        if tag == "ER":
            if current:
                records.append(current)
                current = {}
    if current:
        records.append(current)
    return records


def _parse_wos_tagged_records(text: str):
    """Parse native Web of Science tagged export files."""
        # Detect tab-delimited Web of Science exports.
    text = text.lstrip("\ufeff")
    first_line = text.splitlines()[0] if text.splitlines() else ""

    if "\t" in first_line and "PT" in first_line.split("\t"):
        import csv
        import io

        records = []

        reader = csv.DictReader(
            io.StringIO(text),
            delimiter="\t"
        )

        for row in reader:
            # Only process actual publication records.
            if row.get("PT", "").strip() not in ("J", "B", "S"):
                continue

            title = (row.get("TI") or "").strip()

            if not title:
                continue

            # Prefer full author names (AF), falling back to AU.
            authors = (
                row.get("AF")
                or row.get("AU")
                or ""
            ).strip()

            record = {
                "authors": authors,
                "title": title,
                "journal": (
                    row.get("SO")
                    or row.get("JI")
                    or ""
                ).strip(),
                "year": (row.get("PY") or "").strip(),
                "doi": (
                    row.get("DI")
                    or row.get("DO")
                    or ""
                ).strip(),
                "abstract": (row.get("AB") or "").strip(),
                "accession_number": (row.get("UT") or "").strip(),
                "volume": (row.get("VL") or "").strip(),
                "issue": (row.get("IS") or "").strip(),
                "start_page": (row.get("BP") or "").strip(),
                "end_page": (row.get("EP") or "").strip(),
                "keywords": (row.get("DE") or "").strip(),
                "keywords_plus": (row.get("ID") or "").strip(),
            }

            records.append(record)

        print(
            f"[WOS IMPORT] Tab-delimited format: "
            f"{len(records)} records recognized",
            flush=True
        )

        return records

    records = []
    current = {}
    current_tag = None

    # Tags mapped to the internal record fields.
    mapping = {
        "AU": "authors",
        "AF": "authors",
        "TI": "title",
        "SO": "journal",
        "JI": "journal",
        "PY": "year",
        "DI": "doi",
        "DO": "doi",
        "AB": "abstract",
        "UT": "accession_number",
        "VL": "volume",
        "IS": "issue",
        "BP": "start_page",
        "EP": "end_page",
        "DE": "keywords",
        "ID": "keywords_plus",
    }

    multi_value_tags = {"AU", "AF", "DE", "ID"}

    def finish_record():
        nonlocal current

        if current.get("title"):
            records.append(current)

        current = {}

    for line in text.splitlines():

        # Start of a new record.
        if line.startswith("PT "):
            if current:
                finish_record()

            current_tag = "PT"
            continue

        # End of a record.
        if line.startswith("ER"):
            finish_record()
            current_tag = None
            continue

        # End of the complete export.
        if line.startswith("EF"):
            break

        # Standard two-character WoS field.
        match = re.match(r"^([A-Z0-9]{2})\s+(.*)$", line)

        if match:
            tag, value = match.groups()
            current_tag = tag

            if tag not in mapping or not value.strip():
                continue

            field = mapping[tag]
            value = value.strip()

            if field in multi_value_tags:
                current.setdefault(field, []).append(value)
            else:
                current[field] = value

        # Continuation line: append to the preceding field.
        elif line[:1].isspace() and current_tag in mapping:
            field = mapping[current_tag]
            value = line.strip()

            if value:
                if field in multi_value_tags:
                    values = current.get(field, [])
                    if values:
                        values[-1] += " " + value
                elif current.get(field):
                    current[field] += " " + value

    if current:
        finish_record()

    # Combine multiple author entries into one string.
    for record in records:
        if isinstance(record.get("authors"), list):
            record["authors"] = "; ".join(record["authors"])

        if isinstance(record.get("keywords"), list):
            record["keywords"] = "; ".join(record["keywords"])

        if isinstance(record.get("keywords_plus"), list):
            record["keywords_plus"] = "; ".join(record["keywords_plus"])

    return records


def _parse_wos_export(filename: str, content: bytes):

    # Decode the uploaded file.
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = content.decode("utf-16", errors="replace")
    else:
        text = content.decode("utf-8-sig", errors="replace")

    # Native Web of Science tagged format.
    if (
        re.search(r"^FN\s+", text, re.M)
        or re.search(r"^VR\s+", text, re.M)
        or re.search(r"^PT\s+[A-Z]", text, re.M)
    ):
        records = _parse_wos_tagged_records(text)

        print(
            f"[WOS IMPORT] Tagged TXT format: "
            f"{len(records)} records recognized",
            flush=True
        )

        return records

    # RIS format.
    if (
        filename.lower().endswith(".ris")
        or re.search(r"^TY  -", text, re.M)
    ):
        records = _parse_ris_records(text)

        print(
            f"[WOS IMPORT] RIS format: "
            f"{len(records)} records recognized",
            flush=True
        )

        return records

    # CSV / TSV / other delimited exports.
    sample = text[:4096]

    try:
        dialect = csv.Sniffer().sniff(
            sample,
            delimiters=",\t;"
        )
    except csv.Error:
        dialect = csv.excel

    rows = list(
        csv.DictReader(
            io.StringIO(text),
            dialect=dialect
        )
    )

    records = []

    aliases = {
        "title": ["title", "article title", "ti"],
        "authors": ["authors", "author", "au"],
        "year": ["publication year", "year", "py"],
        "journal": ["source title", "journal", "so"],
        "doi": ["doi", "di"],
        "abstract": ["abstract", "ab"],
        "url": ["url", "link"]
    }

    for row in rows:

        normalized = {
            str(k or "").strip().lower():
            (v or "").strip()
            for k, v in row.items()
        }

        record = {}

        for target, names in aliases.items():
            for name in names:
                if normalized.get(name):
                    record[target] = normalized[name]
                    break

        if record.get("title"):
            records.append(record)

    print(
        f"[WOS IMPORT] Delimited format: "
        f"{len(records)} records recognized",
        flush=True
    )

    return records



@app.post("/wos-import-review")
async def wos_import_review(
    question: str = Form(...),
    file: UploadFile = File(...)
):
    if not question.strip():
        raise HTTPException(status_code=400, detail="Please provide a research question.")
    filename = file.filename or "wos-export.csv"
    if not filename.lower().endswith((".ris", ".csv", ".txt", ".tsv")):
        raise HTTPException(status_code=400, detail="Upload a Web of Science export in RIS, CSV, TXT, or TSV format.")
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="The export file exceeds the 20 MB limit.")
    records = _parse_wos_export(filename, content)
    if not records:
        print(
            f"[WOS IMPORT ERROR] No records recognized. "
            f"Filename: {filename}; "
            f"Size: {len(content)} bytes",
            flush=True
        )

        raise HTTPException(
            status_code=400,
            detail=(
                "No Web of Science records were recognized. "
                "Please export records using the Full Record option "
                "in Web of Science, preferably in tagged TXT or RIS format."
            )
        )
    records = records[:250]
    records_with_abstracts = [r for r in records if r.get("abstract")]
    try:
        from integrated_research_agent_zotero_pubmed import get_openai_client
        client = get_openai_client()
        model = os.getenv("RESEARCH_OVERVIEW_MODEL", "gpt-5.6-luna")
        evidence = []
        for i, record in enumerate(records, 1):
            authors = record.get("authors", "")
            if isinstance(authors, list):
                authors = "; ".join(authors)
            evidence.append(
                f"[{i}] Title: {record.get('title','Not supplied')}\nAuthors: {authors or 'Not supplied'}\nYear: {record.get('year','Not supplied')}\nJournal: {record.get('journal','Not supplied')}\nDOI: {record.get('doi','Not supplied')}\nAbstract: {record.get('abstract','No abstract supplied')}"
            )
        response = await asyncio.to_thread(
            client.chat.completions.create,
            model=model,
            messages=[
                {"role": "system", "content": "You are a careful scientific literature reviewer. Use only the supplied bibliographic records and abstracts. Do not infer full-text methods or results that are not present. Cite sources by record number and title. Clearly state when abstracts are unavailable."},
                {
                "role": "user",
                "content": (
                    f"Research question: {question}\n\n"

                    "Prepare a comprehensive, structured literature overview "
                    "based exclusively on the supplied Web of Science records "
                    "and abstracts.\n\n"

                    "Use the following sections and requirements:\n\n"

                    "PUBLICATION-YEAR DISTRIBUTION:\n"
                    "- Report the publication-year range.\n"
                    "- Present the number of records per year in a properly "
                    "formatted Markdown table.\n"
                    "- Use exactly three columns: Publication year, Number of records, "
                    "and Record numbers.\n"
                    "- The table must have a valid Markdown separator row.\n"
                    "- List record numbers as comma-separated numbered citations, "
                    "not as a continuous string.\n"
                    "- Keep the table compact and readable.\n"
                    "- Do not repeat the same year distribution in a second format.\n"
                    "- If a year is missing, report those records separately.\n\n"
                    "Use the following formatting example (with actual data "
                    "from the supplied records):\n\n"

                    "| Publication year | Number of records | Record numbers |\n"
                    "|:---:|:---:|:---|\n"
                    "| 2024 | 2 | [8], [17] |\n"
                    "| 2025 | 13 | [1], [2], [3], ... |\n"
                    "| 2026 | 8 | [6], [7], [13], ... |\n\n"
                    "- Report the total number of records and records with abstracts.\n"
                    "- Identify the publication-year range.\n"
                    "- Calculate the number of records published in each year.\n"
                    "- Present a chronological breakdown, for example:\n"
                    "  2024: 2 records [8, 17]\n"
                    "  2025: 13 records [1, 5, 9]\n"
                    "- Include numbered citations for the records in each year.\n"
                    "- Briefly describe the main research areas represented.\n\n"

                    "2. Relevance to the research question\n"
                    "- Evaluate how directly the retrieved records address "
                    "the research question.\n"
                    "- Identify the central biological or mechanistic concepts.\n"
                    "- Distinguish direct evidence from indirect supporting evidence.\n"
                    "- Identify records that are only peripherally related.\n"
                    "- Support the assessment with numbered citations.\n\n"

                    "3. Thematic synthesis of the available abstracts\n"
                    "- Group records into meaningful scientific themes.\n"
                    "- Summarize the principal findings within each theme.\n"
                    "- Identify the most relevant experimental and review studies.\n"
                    "- Support all study-specific statements with citations.\n\n"

                    "4. Areas of convergence and disagreement\n"
                    "- Identify findings that are consistent across studies.\n"
                    "- Discuss conflicting or complementary observations.\n"
                    "- Distinguish established observations from hypotheses.\n\n"

                    "5. Limitations of the retrieved literature\n"
                    "- Discuss limitations of the available abstracts and metadata.\n"
                    "- Identify limitations in the coverage of the retrieved records.\n"
                    "- Do not infer full-text methods or results.\n\n"

                    "6. Research gaps and future directions\n"
                    "- Identify questions that remain insufficiently investigated.\n"
                    "- Suggest relevant directions for future research.\n\n"

                    "7. Conclusions\n"
                    "- Summarize the overall evidence in relation to the "
                    "research question.\n"
                    "- Indicate the strength and limitations of the available evidence.\n\n"

                    "CITATION REQUIREMENTS:\n"
                    "- Use numbered citations in square brackets, e.g. [1], [2], [1, 3].\n"
                    "- Numbers must correspond exactly to the supplied record numbers.\n"
                    "- Never invent citation numbers or bibliographic information.\n"
                    "- Use citations consistently throughout all sections.\n\n"

                    "IMPORTANT:\n"
                    "- Calculate year distributions from the supplied records, "
                    "not by estimation.\n"
                    "- If a publication year is missing, report it separately.\n"
                    "- Do not claim that this is an exhaustive systematic review.\n"
                    "- The overview is based on bibliographic metadata and abstracts "
                    "only; full-text access is not assumed.\n\n"

                    "RECORDS:\n" + "\n\n".join(evidence)
                )
            }
            ],
        )
        return {"question": question, "overview": response.choices[0].message.content or "No overview returned.", "records": records, "recordCount": len(records), "abstractCount": len(records_with_abstracts), "sourceType": "wos_export_metadata_abstracts", "model": model, "note": "This overview is based only on fields present in the imported export. Full-text access is not assumed."}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Web of Science export review failed: {str(exc)[:500]}")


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