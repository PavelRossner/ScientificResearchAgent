import asyncio
import json
import requests
import xml.etree.ElementTree as ET
import sys
import json
import re
import unicodedata
import requests
import os

from difflib import SequenceMatcher
from dotenv import load_dotenv
from openai import OpenAI, APIConnectionError
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")



# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------
""" load_dotenv() """

def get_openai_client():

    api_key = os.getenv(
        "OPENAI_API_KEY"
    )

    if not api_key:

        raise RuntimeError(
            "OpenAI API key is not configured. "
            "Please add it in OpenAI Settings."
        )

    return OpenAI(
        api_key=api_key
    )
    

BEAVER_URL = "http://localhost:23119/beaver/mcp"

PUBMED_BASE_URL = (
    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
)

MAX_PAPERS_TO_READ = 50

# Evidence Analysis
PAGES_TO_READ = 1000

# Scientific Writing
WRITING_PAGES_TO_READ = 1000

SEARCH_SOURCES = {
    "zotero",
    "pubmed",
    "both"
}    

# --------------------------------------------------
# QUERY ANALYST
# --------------------------------------------------
def analyze_query(
    user_question,
    query_limit=5
):

    prompt = f"""
You are a scientific Query Analyst.

Your task is to analyse a user's scientific question before
searching scientific literature.

The literature search system works best with concise academic
topic phrases containing approximately 2–8 words.

Analyse the question and return ONLY valid JSON.

Generate no more than {query_limit} search queries.

The search queries should be concise academic phrases.

Return exactly this JSON structure:

{{
    "interpretation": "...",

    "key_concepts": [
        "..."
    ],

    "critical_issues": [
        "..."
    ],

    "search_queries": [
        "..."
    ]
}}

Rules:

- Generate between 1 and {query_limit} search queries.
- Each search query should contain approximately 2–8 words.
- Use canonical scientific or academic terminology.
- Do not answer the scientific question.
- Do not evaluate evidence yet.
- Focus on preparing a literature search strategy.
- Return ONLY valid JSON.

User question:

{user_question}
"""
    client = get_openai_client()
    
    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    return json.loads(response.output_text)


# --------------------------------------------------
# PUBMED SEARCH
# --------------------------------------------------
def search_pubmed(
    search_queries,
    limit=10,
    max_total=100,
    progress_callback=None
):
    all_papers = {}

    print("\n")
    print("=" * 70)
    print("SEARCHING PUBMED")
    print("=" * 70)

    total_queries = len(search_queries)

    for query_number, query in enumerate(
        search_queries,
        start=1
    ):
        if progress_callback:

            progress_callback(
                stage="pubmed",
                message=(
                    f"Searching PubMed query "
                    f"{query_number}/{total_queries}: "
                    f"{query}"
                ),
                percent=None,
                current=query_number,
                total=total_queries
            )

        print(
            f"\nSearching: {query}"
        )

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

        try:

            response = requests.get(
                search_url,
                params=search_params,
                timeout=20
            )

            response.raise_for_status()

        except requests.exceptions.Timeout as error:

            raise RuntimeError(
                "PubMed did not respond within the allowed time. "
                "Please try again later."
            ) from error

        except requests.exceptions.ConnectionError as error:

            raise RuntimeError(
                "The application could not connect to PubMed. "
                "Please check your internet connection and try again."
            ) from error
        
        search_data = response.json()

        pmids = search_data[
            "esearchresult"
        ]["idlist"]

        print(
            f"  Found {len(pmids)} results"
        )

        if progress_callback:

            progress_callback(
                stage="pubmed",
                message=(
                    f"PubMed query "
                    f"{query_number}/{total_queries} complete "
                    f"({len(pmids)} results)"
                ),
                percent=None,
                current=query_number,
                total=total_queries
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
    # ESUMMARY - GET PAPER METADATA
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

    print("\nRetrieving PubMed metadata...")

    summary_url = (
        f"{PUBMED_BASE_URL}/esummary.fcgi"
    )

    summary_params = {
        "db": "pubmed",
        "id": ",".join(all_papers.keys()),
        "retmode": "json"
    }

    try:

        response = requests.get(
            summary_url,
            params=summary_params,
            timeout=20
        )

        response.raise_for_status()

    except requests.exceptions.Timeout as error:

        raise RuntimeError(
            "PubMed did not respond while retrieving publication metadata. "
            "Please try again later."
        ) from error

    except requests.exceptions.ConnectionError as error:

        raise RuntimeError(
            "The application lost its connection to PubMed "
            "while retrieving publication metadata. "
            "Please check your internet connection and try again."
        ) from error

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


# ------------------------------------------
# TEXT ENCODING FIX
# ------------------------------------------
def fix_text_encoding(value):

    if not isinstance(
        value,
        str
    ):
        return value

    original = value
    fixed = value

    # ------------------------------------------
    # FIX KNOWN MOJIBAKE SEQUENCES
    # ------------------------------------------
    replacements = {
        "ÔÇ£": "“",
        "ÔÇØ": "”",
        "ÔÇÖ": "’",
        "ÔÇô": "–",
        "ÔÇö": "—",
        "ÔÇª": "…"
    }

    for corrupted, correct in replacements.items():

        fixed = fixed.replace(
            corrupted,
            correct
        )

    # ------------------------------------------
    # REPEATED ENCODING REPAIR
    # ------------------------------------------
    for _ in range(3):

        suspicious_markers = [
            "Ã",
            "Â",
            "Ô",
            "├",
            "┬",
            "â"
        ]

        if not any(
            marker in fixed
            for marker in suspicious_markers
        ):
            break

        repaired = None

        try:

            repaired = (
                fixed
                .encode("cp1252")
                .decode("utf-8")
            )

        except (
            UnicodeEncodeError,
            UnicodeDecodeError
        ):
            pass

        if repaired is None:
            try:

                repaired = (
                    fixed
                    .encode("latin-1")
                    .decode("utf-8")
                )

            except (
                UnicodeEncodeError,
                UnicodeDecodeError
            ):

                pass

        if (
            repaired is None
            or repaired == fixed
        ):
            break

        fixed = repaired

    # ------------------------------------------
    # DEBUG
    # ------------------------------------------
    if fixed != original:

        print(
            "ENCODING REPAIRED:"
        )

        print(
            f"  BEFORE: {original!r}"
        )

        print(
            f"  AFTER:  {fixed!r}"
        )

    return fixed



# ------------------------------------------
# CHARACTER FIX IN COMPLEX STRUCTURES
# ------------------------------------------
def fix_encoding_recursive(data):
    if isinstance(
        data,
        dict
    ):
        return {
            key: fix_encoding_recursive(value)
            for key, value in data.items()
        }

    if isinstance(
        data,
        list
    ):
        return [
            fix_encoding_recursive(item)
            for item in data
        ]

    if isinstance(
        data,
        str
    ):
        return fix_text_encoding(
            data
        )

    return data


# ------------------------------------------
# OBTAINING BEAVER DETAILS
# ------------------------------------------
def get_available_pdf_attachments(paper):

    attachments = paper.get("attachments", [])
    if not isinstance(attachments, list):
        return []

    available_attachments = []
    unavailable_status_tokens = (
        "unavailable",
        "not available",
        "not_available",
        "missing",
        "not found",
        "not_found",
        "deleted",
        "error",
        "metadata_only",
    )

    for attachment in attachments:
        if not isinstance(attachment, dict):
            continue

        normalized_attachment = dict(attachment)
        attachment_id = (
            normalized_attachment.get("attachment_id")
            or normalized_attachment.get("attachmentId")
            or normalized_attachment.get("id")
            or normalized_attachment.get("attachment_key")
            or normalized_attachment.get("key")
        )
        if not attachment_id:
            continue

        normalized_attachment["attachment_id"] = attachment_id
        status = str(
            normalized_attachment.get("status", "")
            or normalized_attachment.get("availability", "")
            or normalized_attachment.get("availability_status", "")
        ).strip().casefold()

        if any(
            token in status
            for token in unavailable_status_tokens
        ):
            continue

        filename_values = (
            normalized_attachment.get("filename"),
            normalized_attachment.get("name"),
            normalized_attachment.get("title"),
            normalized_attachment.get("path"),
        )
        content_type_values = (
            normalized_attachment.get("content_type"),
            normalized_attachment.get("mime_type"),
            normalized_attachment.get("contentType"),
            normalized_attachment.get("mimeType"),
        )

        is_pdf = (
            "available" in status
            or "readable" in status
            or normalized_attachment.get("available") is True
            or normalized_attachment.get("is_available") is True
            or any(
                str(value).casefold().endswith(".pdf")
                for value in filename_values
                if value
            )
            or any(
                str(value).casefold() == "application/pdf"
                for value in content_type_values
                if value
            )
        )

        if is_pdf:
            available_attachments.append(
                normalized_attachment
            )

    return available_attachments


async def get_beaver_item_details(
    session,
    item_ids
):

    if not item_ids:
        return []

    try:

        result = await session.call_tool(
            "get_item_details",
            {
                "item_ids": item_ids,
                "include_attachments": True,
                "include_notes": False
            }
        )

        print()
        print("=" * 70)
        print("GET ITEM DETAILS RESULT")
        print("=" * 70)

        details = []

        for content in result.content:

            if not hasattr(
                content,
                "text"
            ):
                continue
            
            print()
            print("=" * 70)
            print("RAW GET_ITEM_DETAILS RESPONSE")
            print("=" * 70)

            print(
                content.text
            )

            try:

                data = json.loads(
                    content.text
                )
                
                data = fix_encoding_recursive(
                    data
                )

                details.append(
                    data
                )

            except json.JSONDecodeError:

                print(
                    "Could not parse "
                    "get_item_details response"
                )

                print(
                    content.text
                )

        return details

    except Exception as error:

        print()
        print(
            "⚠ Could not retrieve "
            "Zotero item details:"
        )

        print(
            repr(error)
        )

        return []


# --------------------------------------------------
# CHECKING IF ZOTERO RUNS
# --------------------------------------------------
def check_zotero_connection():
    try:

        response = requests.get(
            "http://127.0.0.1:23119/api/users/0/items",
            timeout=3
        )

        print(
            "Zotero connection check:"
        )

        print(
            f"Status code: {response.status_code}"
        )

        # ------------------------------------------
        # ANY RESPONSE MEANS ZOTERO IS REACHABLE
        # ------------------------------------------
        return {
            "available": True,
            "error": None
        }

    except requests.exceptions.RequestException as error:

        print(
            f"Zotero connection error: {error}"
        )

        return {
            "available": False,
            "error": (
                "Zotero is not running or cannot be reached. "
                "Please start Zotero and try again."
            )
        }
        
        
# --------------------------------------------------
# CHECKING IF BEAVER MCP IS AVAILABLE
# --------------------------------------------------
async def check_beaver_connection():

    try:

        async with streamable_http_client(BEAVER_URL) as (
            read_stream,
            write_stream
        ):

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

        print("Beaver MCP connection successful.")

        return {
            "available": True,
            "error": None
        }

    except Exception as error:

        print(
            f"Beaver MCP connection error: {error}"
        )

        return {
            "available": False,
            "error": (
                "The Beaver integration for Zotero is not available. "
                "Please make sure Zotero is running and the Beaver "
                "integration is enabled, then try again."
            )
        }


# --------------------------------------------------
# BEAVER SEARCH
# --------------------------------------------------
async def search_beaver(
    search_queries,
    limit=10,
    max_total=100,
    progress_callback=None
):

    all_papers = {}

    print("\n")
    print("=" * 70)
    print("SEARCHING ZOTERO")
    print("=" * 70)

    async with streamable_http_client(
        BEAVER_URL
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            total_queries = len(
                search_queries
            )

            # ------------------------------------------
            # SEARCH ZOTERO
            # ------------------------------------------
            for query_number, query in enumerate(
                search_queries,
                start=1
            ):

                if progress_callback:

                    progress_callback(
                        stage="zotero",
                        message=(
                            f"Searching Zotero query "
                            f"{query_number}/{total_queries}: "
                            f"{query}"
                        ),
                        percent=None,
                        current=query_number,
                        total=total_queries
                    )

                print()
                print(
                    "Searching Zotero for:"
                )

                print(
                    f"  {query}"
                )

                result = await session.call_tool(
                    "search_by_topic",
                    {
                        "topic_query": query,
                        "limit": limit
                    }
                )

                # --------------------------------------
                # PROCESS SEARCH RESULTS
                # --------------------------------------
                for content in result.content:

                    if not hasattr(
                        content,
                        "text"
                    ):
                        continue

                    try:

                        data = json.loads(
                            content.text
                        )
                        
                        data = fix_encoding_recursive(
                            data
                        )

                    except json.JSONDecodeError:

                        print(
                            "⚠ Could not parse "
                            "Zotero search response"
                        )

                        continue

                    for paper in data.get(
                        "results",
                        []
                    ):

                        paper_id = paper.get(
                            "item_id"
                        )

                        if not paper_id:
                            continue

                        # ----------------------------------
                        # MAKE SOURCE EXPLICIT
                        # ----------------------------------
                        paper["source"] = (
                            "zotero"
                        )

                        # ----------------------------------
                        # ADD NEW PAPER
                        # ----------------------------------
                        if paper_id not in all_papers:

                            paper["found_by"] = [
                                query
                            ]

                            all_papers[
                                paper_id
                            ] = paper

                        # ----------------------------------
                        # PAPER ALREADY EXISTS
                        # ----------------------------------
                        else:

                            all_papers[
                                paper_id
                            ][
                                "found_by"
                            ].append(
                                query
                            )

            # ------------------------------------------
            # APPLY LIMIT
            # ------------------------------------------
            if (
                max_total
                and len(all_papers) > max_total
            ):

                print()

                print(
                    f"Limiting Zotero papers to "
                    f"{max_total}"
                )

                all_papers = dict(
                    list(
                        all_papers.items()
                    )[:max_total]
                )

            # ------------------------------------------
            # RETRIEVE COMPLETE ZOTERO METADATA
            # ------------------------------------------
            paper_ids = list(
                all_papers.keys()
            )

            print()
            print("=" * 70)
            print(
                "RETRIEVING COMPLETE "
                "ZOTERO METADATA"
            )
            print("=" * 70)

            print(
                f"Number of papers: "
                f"{len(paper_ids)}"
            )

            # ------------------------------------------
            # PROCESS IN BATCHES OF 25
            # ------------------------------------------
            batch_size = 25

            for start in range(
                0,
                len(paper_ids),
                batch_size
            ):

                batch_ids = paper_ids[
                    start:start + batch_size
                ]

                print()

                print(
                    f"Retrieving metadata for "
                    f"{len(batch_ids)} papers"
                )

                # --------------------------------------
                # CALL GET ITEM DETAILS
                # --------------------------------------
                details_responses = (
                    await get_beaver_item_details(
                        session,
                        batch_ids
                    )
                )

                print(
                    f"Details responses received: "
                    f"{len(details_responses)}"
                )

                # --------------------------------------
                # PROCESS DETAILS RESPONSES
                # --------------------------------------
                for response_data in details_responses:

                    detailed_items = (
                        response_data.get(
                            "items",
                            []
                        )
                    )

                    for detailed_item in detailed_items:

                        item_id = detailed_item.get(
                            "item_id",
                            ""
                        )

                        if not item_id:

                            print(
                                "⚠ Detailed item "
                                "has no item_id"
                            )

                            continue

                        if item_id not in all_papers:

                            print(
                                f"⚠ Cannot merge "
                                f"metadata for: "
                                f"{item_id}"
                            )

                            continue

                        # ----------------------------------
                        # GET ORIGINAL PAPER
                        # ----------------------------------
                        paper = all_papers[
                            item_id
                        ]

                        detailed_attachments = detailed_item.get(
                            "attachments"
                        )
                        search_attachments = paper.get(
                            "attachments",
                            []
                        )

                        if not isinstance(search_attachments, list):
                            search_attachments = []

                        if isinstance(detailed_attachments, list):
                            paper["attachments"] = (
                                detailed_attachments
                                + search_attachments
                            )

                        # ------------------------------------------
                        # MERGE DOI
                        # ------------------------------------------

                        paper["doi"] = (
                            detailed_item.get("DOI")
                            or detailed_item.get("doi")
                            or paper.get("doi")
                            or ""
                        ).strip()


                        # ------------------------------------------
                        # MERGE PMID
                        # ------------------------------------------

                        paper["pmid"] = (
                            detailed_item.get("PMID")
                            or detailed_item.get("pmid")
                            or paper.get("pmid")
                            or ""
                        ).strip()


                        # ------------------------------------------
                        # MERGE PMCID
                        # ------------------------------------------

                        paper["pmcid"] = (
                            detailed_item.get("PMCID")
                            or detailed_item.get("pmcid")
                            or paper.get("pmcid")
                            or ""
                        ).strip()
                        
                        # ----------------------------------
                        # MERGE AUTHORS FROM ZOTERO
                        # ----------------------------------
                        zotero_authors = extract_zotero_authors(
                            detailed_item
                        )

                        if zotero_authors:

                            paper["authors"] = zotero_authors

                        # ----------------------------------
                        # MERGE JOURNAL
                        # ----------------------------------
                        if detailed_item.get(
                            "publicationTitle"
                        ):

                            paper["journal"] = (
                                detailed_item.get(
                                    "publicationTitle",
                                    ""
                                )
                            )

                        # ----------------------------------
                        # MERGE VOLUME
                        # ----------------------------------
                        if detailed_item.get(
                            "volume"
                        ):

                            paper["volume"] = (
                                detailed_item.get(
                                    "volume",
                                    ""
                                )
                            )

                        # ----------------------------------
                        # MERGE ISSUE
                        # ----------------------------------
                        if detailed_item.get(
                            "issue"
                        ):

                            paper["issue"] = (
                                detailed_item.get(
                                    "issue",
                                    ""
                                )
                            )

                        # ----------------------------------
                        # MERGE PAGES
                        # ----------------------------------
                        if detailed_item.get(
                            "pages"
                        ):

                            paper["pages"] = (
                                detailed_item.get(
                                    "pages",
                                    ""
                                )
                            )

                        # ----------------------------------
                        # MERGE ABSTRACT
                        # ----------------------------------
                        if detailed_item.get(
                            "abstractNote"
                        ):

                            paper["abstract"] = (
                                detailed_item.get(
                                    "abstractNote",
                                    ""
                                )
                            )                        
                            
                        # Preserve Zotero archiveLocation (may contain PMID)
                        paper["archiveLocation"] = (
                            detailed_item.get("archiveLocation")
                            or detailed_item.get("archive_location")
                            or paper.get("archiveLocation")
                            or ""
                        )

                        # ----------------------------------
                        # DEBUG OUTPUT
                        # ----------------------------------
                        print()

                        print(
                            "✓ ZOTERO METADATA MERGED"
                        )

                        print(
                            f"  Item ID: "
                            f"{item_id}"
                        )

                        print(
                            f"  Title: "
                            f"{paper.get('title', '')}"
                        )

                        print(
                            f"  DOI: "
                            f"{paper.get('doi', '')}"
                        )

                        print(
                            f"  PMID: "
                            f"{paper.get('pmid', '')}"
                        )

            # ------------------------------------------
            # REPORT COMPLETION
            # ------------------------------------------
            if progress_callback:

                progress_callback(
                    stage="zotero",
                    message=(
                        "Zotero search and "
                        "metadata retrieval complete"
                    ),
                    percent=None,
                    current=total_queries,
                    total=total_queries
                )

    # ------------------------------------------
    # FINAL SUMMARY
    # ------------------------------------------
    print()

    print("=" * 70)
    print(
        "ZOTERO SEARCH COMPLETE"
    )
    print("=" * 70)

    print(
        f"Total papers returned: "
        f"{len(all_papers)}"
    )

    return all_papers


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

        source = paper.get(
            "source",
            "zotero"
        )

        # ------------------------------------------
        # ZOTERO PAPERS
        # ------------------------------------------
        if source == "zotero":

            attachments = paper.get(
                "attachments",
                []
            )

            available_attachments = get_available_pdf_attachments(
                paper
            )

            # Skip Zotero papers without readable PDF
            if not available_attachments:
                continue

            candidates.append(
                {
                    "paper": paper,
                    "attachment": available_attachments[0],
                    "score": len(
                        paper.get(
                            "found_by",
                            []
                        )
                    )
                }
            )

        # ------------------------------------------
        # PUBMED PAPERS
        # ------------------------------------------
        elif source == "pubmed":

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


def get_zotero_pmid(paper):

    # Check fields that may contain a PMID
    for field in ("pmid", "PMID", "archiveLocation"):

        value = str(paper.get(field, "")).strip()

        match = re.search(r"\b(\d{7,9})\b", value)

        if match:
            return match.group(1)

    # Check PubMed URL
    url = str(paper.get("url", ""))

    match = re.search(
        r"(?:pubmed/|list_uids=)(\d{7,9})",
        url,
        re.IGNORECASE
    )

    if match:
        return match.group(1)

    # Check the Extra field, where Zotero may store
    # identifiers as text such as PMID: 11937046
    extra = str(paper.get("extra", ""))

    match = re.search(
        r"\bPMID\s*:\s*(\d{7,9})\b",
        extra,
        re.IGNORECASE
    )

    return match.group(1) if match else ""


# --------------------------------------------------
# MATCH REQUESTED PAPERS TO ZOTERO
# --------------------------------------------------
async def find_requested_papers_in_zotero(
    paper_request,
    progress_callback=None
):
    """
    Find the papers explicitly requested by the user
    in Zotero.

    The paper request contains one paper per line.
    Zotero is searched for each requested paper.
    Papers are matched primarily by DOI and secondarily
    by normalized title.
    """

    if not paper_request.strip():
        return []

    requested_lines = [
        line.strip()
        for line in paper_request.splitlines()
        if line.strip()
    ]
    
    if not requested_lines:
        return []
    
    # ------------------------------------------
    # CHECK IF ZOTERO IS RUNNING
    # ------------------------------------------

    zotero_status = check_zotero_connection()

    if not zotero_status["available"]:

        raise RuntimeError(
            zotero_status["error"]
        )
        
        
    beaver_status = await check_beaver_connection()

    if not beaver_status["available"]:
        raise RuntimeError(
            f"Beaver: {beaver_status['error']}"
        )
        

    matched_papers = []
    unmatched_requests = []

    for number, requested_paper in enumerate(
        requested_lines,
        start=1
    ):
        
        if progress_callback:

            progress_callback(
                stage="zotero_matching",
                message=(
                    f"Searching Zotero for requested "
                    f"paper {number}/{len(requested_lines)}"
                ),
                percent=None,
                current=number,
                total=len(requested_lines)
            )

        print()
        print("=" * 70)
        print(
            f"SEARCHING ZOTERO FOR REQUESTED PAPER "
            f"{number}/{len(requested_lines)}"
        )
        print("=" * 70)

        print(
            requested_paper
        )

        # ------------------------------------------
        # SEARCH ZOTERO
        # ------------------------------------------

        zotero_results = await search_beaver(
            [requested_paper],
            limit=10,
            max_total=10,
            progress_callback=None
        )      

        if not zotero_results:
            zotero_results = {}

            print(
                "⚠ No initial Zotero results. "
                "Will try identifier-based searches."
            )

        # Keep all results found during the different searches
        
        all_zotero_results = dict(zotero_results)

        # ------------------------------------------
        # NORMALIZE REQUEST
        # ------------------------------------------

        requested_doi = ""

        doi_match = re.search(
            r"(?:https?://doi\.org/|doi:\s*)?"
            r"(10\.\d{4,9}/[-._;()/:A-Z0-9]+)",
            requested_paper,
            re.IGNORECASE
        )

        if doi_match:

            requested_doi = (
                doi_match.group(1)
                .strip()
                .rstrip(".")
                .lower()
            )

        # ------------------------------------------
        # REQUESTED TITLE
        # ------------------------------------------

        requested_title = ""

        if requested_doi:

            text_without_doi = re.sub(
                r"(?:https?://doi\.org/|doi:\s*)?"
                r"10\.\d{4,9}/[-._;()/:A-Z0-9]+",
                "",
                requested_paper,
                flags=re.IGNORECASE
            )

            requested_title = (
                text_without_doi
            )

        else:

            requested_title = (
                requested_paper
            )

        requested_title = (
            requested_title
            .strip()
        )

        # ------------------------------------------
        # FIND EXACT DOI MATCH
        # ------------------------------------------

        best_match = None

        if requested_doi:

            for paper in zotero_results.values():

                zotero_doi = (
                    str(
                        paper.get(
                            "doi",
                            ""
                        )
                    )
                    .strip()
                    .lower()
                    .removeprefix(
                        "https://doi.org/"
                    )
                    .removeprefix(
                        "http://doi.org/"
                    )
                    .removeprefix(
                        "doi:"
                    )
                    .strip()
                    .rstrip(".")
                )

                if (
                    zotero_doi
                    and zotero_doi == requested_doi
                ):

                    best_match = paper
                    break



        # ------------------------------------------
        # EXTRACT REQUESTED PMID
        # ------------------------------------------

        pmid_match = re.search(
            r"\bPMID\s*:\s*(\d{7,9})\b",
            requested_paper,
            re.IGNORECASE
        )

        requested_pmid = (
            pmid_match.group(1)
            if pmid_match
            else ""
        )
        
        print(f"  DEBUG: Extracted PMID = {requested_pmid!r}")
        
        
        # ------------------------------------------
        # PMID MATCHING IN EXISTING RESULTS
        # ------------------------------------------

        if best_match is None and requested_pmid:

            print(
                f"  Searching existing results for "
                f"PMID: {requested_pmid}"
            )

            for paper in all_zotero_results.values():

                zotero_pmid = get_zotero_pmid(paper)

                if zotero_pmid == requested_pmid:

                    best_match = paper

                    print(
                        "  ✓ Matched by PMID in existing results"
                    )

                    break

        # ------------------------------------------
        # DEDICATED ZOTERO PMID SEARCH
        # ------------------------------------------

        if best_match is None and requested_pmid:

            print(
                f"  Performing dedicated Zotero search "
                f"for PMID: {requested_pmid}"
            )

            try:

                pmid_results = await search_beaver(
                    [
                        requested_pmid,
                        f"PMID {requested_pmid}"
                    ],
                    limit=10,
                    max_total=20,
                    progress_callback=None
                )          
                
                if pmid_results:

                    # Add new results without discarding
                    # candidates from the original search
                    all_zotero_results.update(pmid_results)

                    for paper in pmid_results.values():

                        zotero_pmid = get_zotero_pmid(paper)

                        if zotero_pmid == requested_pmid:

                            best_match = paper

                            print(
                                "  ✓ Matched by dedicated PMID search"
                            )

                            break

            except Exception as e:

                print(
                    f"  ⚠ PMID search failed: {e}"
                )

        # ------------------------------------------
        # TITLE FALLBACK
        # ------------------------------------------

        if best_match is None:

            normalized_reference = normalize_paper_title(
                requested_paper
            )

            for paper in all_zotero_results.values():

                zotero_title = normalize_paper_title(
                    paper.get("title", "")
                )

                if (
                    normalized_reference
                    and zotero_title
                    and len(zotero_title.split()) >= 3
                    and zotero_title in normalized_reference
                ):
                    best_match = paper
                    print(
                        "  ✓ Matched by article title "
                        "within bibliographic reference"
                    )
                    break

        # ------------------------------------------
        # MATCH RESULT
        # ------------------------------------------

        if best_match:
            
            # ------------------------------------------
            # ENRICH MISSING IDENTIFIERS FROM PUBMED
            # ------------------------------------------

            print()
            print(
                "ENRICHING ZOTERO PAPER FROM PUBMED"
            )

            print(
                f"  DOI before enrichment: "
                f"{best_match.get('doi', '')}"
            )

            print(
                f"  PMID before enrichment: "
                f"{best_match.get('pmid', '')}"
            )

            try:

                best_match = await asyncio.to_thread(
                    enrich_zotero_paper_from_pubmed,
                    best_match
                )

                print(
                    f"  DOI after enrichment: "
                    f"{best_match.get('doi', '')}"
                )

                print(
                    f"  PMID after enrichment: "
                    f"{best_match.get('pmid', '')}"
                )

            except Exception as error:

                print(
                    f"  ⚠ PubMed enrichment failed: "
                    f"{error}"
                )

            print()
            print(
                "✓ REQUESTED PAPER FOUND IN ZOTERO"
            )

            print(
                f"  Title: "
                f"{best_match.get('title', '')}"
            )

            print(
                f"  DOI: "
                f"{best_match.get('doi', '')}"
            )

            print(
                f"  Item ID: "
                f"{best_match.get('item_id', '')}"
            )

            attachments = get_available_pdf_attachments(
                best_match
            )

            if attachments:

                matched_papers.append(
                    {
                        "paper": best_match,
                        "attachment": attachments[0]
                    }
                )

                print(
                    f"  ✓ PDF attachment available"
                )

            else:
                unmatched_requests.append(
                    f"{requested_paper} (no available PDF attachment)"
                )

                print(
                    "  ⚠ Paper found, but no "
                    "available PDF attachment."
                )

        else:
            unmatched_requests.append(
                f"{requested_paper} (no exact DOI or title match)"
            )

            print()
            print(
                "⚠ Requested paper was not "
                "matched in Zotero."
            )

    if unmatched_requests:
        raise ValueError(
            f"Only {len(matched_papers)} of "
            f"{len(requested_lines)} requested papers were matched "
            "to Zotero papers with available full-text attachments. "
            "No partial research summary was created. Papers not "
            "included: "
            + "; ".join(unmatched_requests)
        )

    return matched_papers


# --------------------------------------------------
# READ SELECTED PAPERS
# --------------------------------------------------

async def extract_evidence(selected_papers):

    evidence_package = []
    failed_papers = []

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

                    if not attachment_id:
                        raise ValueError(
                            "Missing PDF attachment ID."
                        )

                    result = await session.call_tool(
                        "read_attachment",
                        {
                            "attachment_id": attachment_id,
                            "start_page": 1,
                            "end_page": PAGES_TO_READ
                        }
                    )

                    # Collect all returned text
                    result_text = "\n".join(
                        content.text
                        for content in result.content
                        if hasattr(content, "text")
                    ).strip()

                    # Check for Zotero / Beaver errors
                    if getattr(result, "isError", False):
                        raise RuntimeError(
                            result_text
                            or "Zotero returned an error while reading the PDF."
                        )

                    if not result_text:
                        raise RuntimeError(
                            "No text was extracted from the PDF."
                        )

                    if result_text.casefold() == "internal server error":
                        raise RuntimeError(
                            "Zotero returned an internal server error."
                        )

                    paper_text = result_text

                    evidence_package.append(
                        {
                            "source": "zotero",

                            "item_id": paper.get(
                                "item_id"
                            ),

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

                            "pmid": paper.get(
                                "pmid",
                                ""
                            ),

                            "found_by": paper.get(
                                "found_by",
                                []
                            ),

                            "attachment_id": attachment_id,

                            "text": paper_text
                        }
                    )

                    print(
                        "  ✓ PDF text extracted successfully"
                    )

                    print(
                        f"  Extracted characters: "
                        f"{len(paper_text):,}"
                    )

                except Exception as error:

                    failed_papers.append(
                        f"{title}: {error}"
                    )

                    print(
                        f"  ✗ Could not read paper: {error}"
                    )

    # Do not continue with an incomplete evidence package
    if failed_papers:

        raise ValueError(
            "Could not read every selected paper. "
            "No research analysis was created. "
            "Failures: "
            + "; ".join(failed_papers)
        )

    print(
        f"\nSuccessfully extracted "
        f"{len(evidence_package)} papers."
    )

    return evidence_package



# --------------------------------------------------
# READ COMPLETE PAPERS FOR SCIENTIFIC WRITING
# --------------------------------------------------
async def extract_writing_papers(selected_papers):

    writing_papers = []
    failed_papers = []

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
                    f"\nReading complete paper {number}/"
                    f"{len(selected_papers)}:"
                )

                print(f"  {title}")

                try:

                    result = await session.call_tool(
                        "read_attachment",
                        {
                            "attachment_id": attachment_id,
                            "start_page": 1,
                            "end_page": WRITING_PAGES_TO_READ
                        }
                    )

                    result_text = "\n".join(
                        content.text
                        for content in result.content
                        if hasattr(content, "text")
                    ).strip()

                    if getattr(result, "isError", False):
                        raise RuntimeError(
                            result_text
                            or "Zotero returned an error while reading the attachment."
                        )

                    if not result_text:
                        raise RuntimeError(
                            "Zotero returned no text for the attachment."
                        )

                    if result_text.casefold() == "internal server error":
                        raise RuntimeError(
                            "Zotero returned an internal server error while reading the attachment."
                        )

                    paper_text = result_text

                    writing_papers.append(
                        {
                            "source": "zotero",

                            "item_id": paper.get(
                                "item_id"
                            ),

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

                            "pmid": paper.get(
                                "pmid",
                                ""
                            ),

                            "found_by": paper.get(
                                "found_by",
                                []
                            ),

                            "attachment_id": attachment_id,

                            "text": paper_text
                        }
                    )

                    print(
                        "  ✓ Complete paper extracted"
                    )

                except Exception as error:

                    failed_papers.append(
                        f"{title}: {error}"
                    )

                    print(
                        f"  ✗ Could not read paper: "
                        f"{error}"
                    )

    if failed_papers:
        raise ValueError(
            "Could not read every selected paper. "
            "No research summary was created. Failures: "
            + "; ".join(failed_papers)
        )

    return writing_papers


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
# ANALYZE ONE PAPER FOR SCIENTIFIC WRITING
# --------------------------------------------------
def analyze_paper_for_writing(
    paper,
    research_topic=""
):

    paper_text = paper.get(
        "text",
        ""
    )

    title = paper.get(
        "title",
        "Unknown title"
    )

    authors = paper.get(
        "authors",
        []
    )

    year = paper.get(
        "year",
        ""
    )

    journal = paper.get(
        "journal",
        ""
    )

    if not paper_text.strip():

        raise ValueError(
            f"No full text available for paper: {title}"
        )

    prompt = f"""
You are a scientific literature analyst.

Your task is to analyze ONE complete scientific paper
for use in a scientific research summary.

The supplied paper text is the primary and authoritative
source for this analysis.

Do NOT invent information that is not supported by the paper.

Do NOT infer results that are not reported.

Distinguish clearly between:

- what the authors actually did;
- what the authors actually found;
- the authors' interpretation;
- limitations of the study.

If information is not available in the supplied paper,
write "Not reported" rather than guessing.

Be scientifically precise and concise.

--------------------------------------------------
RESEARCH TOPIC
--------------------------------------------------

{research_topic or "Not specified"}

--------------------------------------------------
PAPER METADATA
--------------------------------------------------

Title:
{title}

Authors:
{json.dumps(authors)}

Year:
{year}

Journal:
{journal}

--------------------------------------------------
REQUIRED ANALYSIS
--------------------------------------------------

Extract the following information:

1. Study type

Identify the general type of study, for example:
experimental, observational, clinical, epidemiological,
animal study, cell culture study, molecular study,
omics study, systematic review, etc.

2. Research question

What scientific question or hypothesis does the study
address?

3. Model or population

Describe the experimental model, biological system,
study population, samples, or subjects.

4. Experimental design

Describe the overall experimental design and the main
comparisons, exposures, interventions, or conditions.

5. Methods

Summarize the principal methods relevant to the
scientific conclusions.

6. Main findings

List the major scientifically relevant findings.

7. Limitations

List important limitations explicitly reported by the
authors and any limitations that are directly evident
from the study design.

Do not invent limitations.

8. Scientific significance

Explain the scientific significance of the findings
based on the paper.

9. Relevance to the research topic

Explain how the findings relate to the specified
research topic.

If the connection to the research topic is not clear
from the paper, say so.

--------------------------------------------------
RETURN FORMAT
--------------------------------------------------

Return ONLY valid JSON.

Use exactly this structure:

{{
    "title": "...",
    "study_type": "...",
    "research_question": "...",
    "model_or_population": "...",
    "experimental_design": "...",
    "methods": "...",
    "main_findings": [
        "...",
        "..."
    ],
    "limitations": [
        "...",
        "..."
    ],
    "scientific_significance": "...",
    "relevance_to_research_topic": "..."
}}

--------------------------------------------------
FULL PAPER TEXT
--------------------------------------------------

{paper_text}
"""

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    return json.loads(
        response.output_text
    )
    

# --------------------------------------------------
# ANALYZE ALL PAPERS FOR SCIENTIFIC WRITING
# --------------------------------------------------
def analyze_papers_for_writing(
    writing_papers,
    research_topic=""
):

    paper_analyses = []
    failed_papers = []

    for number, paper in enumerate(
        writing_papers,
        start=1
    ):

        title = paper.get(
            "title",
            "Unknown title"
        )

        print(
            f"\nAnalyzing paper {number}/"
            f"{len(writing_papers)}:"
        )

        print(
            f"  {title}"
        )

        try:

            analysis = analyze_paper_for_writing(
                paper,
                research_topic
            )

            # --------------------------------------------------
            # STABLE REFERENCE NUMBER
            # --------------------------------------------------

            analysis["reference_number"] = number

            # --------------------------------------------------
            # PRESERVE BIBLIOGRAPHIC INFORMATION
            # FROM ZOTERO
            # --------------------------------------------------

            analysis["item_id"] = paper.get(
                "item_id"
            )

            analysis["authors"] = paper.get(
                "authors",
                []
            )

            analysis["year"] = paper.get(
                "year",
                ""
            )

            analysis["journal"] = paper.get(
                "journal",
                ""
            )

            analysis["volume"] = paper.get(
                "volume",
                ""
            )

            analysis["issue"] = paper.get(
                "issue",
                ""
            )

            analysis["pages"] = paper.get(
                "pages",
                ""
            )

            analysis["doi"] = paper.get(
                "doi",
                ""
            )

            analysis["pmid"] = paper.get(
                "pmid",
                ""
            )

            analysis["attachment_id"] = paper.get(
                "attachment_id"
            )

            paper_analyses.append(
                analysis
            )

            print(
                "  ✓ Scientific analysis completed"
            )

        except Exception as error:

            failed_papers.append(
                f"{title}: {error}"
            )

            print(
                f"  ✗ Could not analyze paper: "
                f"{error}"
            )
            
    if failed_papers:
        raise ValueError(
            "Could not analyze every selected paper. "
            "No research summary was created. Failures: "
            + "; ".join(failed_papers)
        )

    return paper_analyses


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
# PAPER ID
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
# EXTRACT AUTHORS FROM ZOTERO ITEM
# --------------------------------------------------
def extract_zotero_authors(item):

    authors = []

    for creator in item.get("creators", []):

        if creator.get("creatorType") != "author":
            continue

        first_name = (
            creator.get("firstName") or ""
        ).strip()

        last_name = (
            creator.get("lastName") or ""
        ).strip()

        name = (
            creator.get("name") or ""
        ).strip()

        if first_name and last_name:
            authors.append(
                f"{last_name}, {first_name}"
            )

        elif last_name:
            authors.append(last_name)

        elif name:
            authors.append(name)

    return authors




# --------------------------------------------------
# NORMALIZE ZOTERO PAPER
# --------------------------------------------------
def normalize_zotero_paper(paper):

    if not isinstance(paper, dict):

        return paper

    normalized_paper = paper.copy()

    # ----------------------------------------------
    # TITLE
    # ----------------------------------------------
    normalized_paper["title"] = (
        paper.get("title")
        or ""
    )

    # ----------------------------------------------
    # JOURNAL / PUBLICATION
    # ----------------------------------------------
    normalized_paper["journal"] = (
        paper.get("journal")
        or paper.get("publication")
        or ""
    )

    # ----------------------------------------------
    # AUTHORS
    # ----------------------------------------------
    authors = (
        paper.get("authors")
        or ""
    )

    if isinstance(authors, list):

        authors = ", ".join(
            str(author)
            for author in authors
        )

    normalized_paper["authors"] = authors

    # ----------------------------------------------
    # YEAR
    # ----------------------------------------------
    normalized_paper["year"] = (
        paper.get("year")
        or ""
    )

    # ----------------------------------------------
    # VOLUME
    # ----------------------------------------------
    normalized_paper["volume"] = (
        paper.get("volume")
        or ""
    )

    # ----------------------------------------------
    # ISSUE
    # ----------------------------------------------
    normalized_paper["issue"] = (
        paper.get("issue")
        or ""
    )

    # ----------------------------------------------
    # PAGES
    # ----------------------------------------------
    normalized_paper["pages"] = (
        paper.get("pages")
        or ""
    )

    # ----------------------------------------------
    # DOI
    # ----------------------------------------------
    normalized_paper["doi"] = (
        paper.get("doi")
        or paper.get("DOI")
        or ""
    )

    # ----------------------------------------------
    # PMID
    # ----------------------------------------------
    normalized_paper["pmid"] = (
        paper.get("pmid")
        or paper.get("PMID")
        or ""
    )

    # ----------------------------------------------
    # PUBMED MATCH
    # ----------------------------------------------
    normalized_paper["pubmed_match"] = bool(
        paper.get(
            "pubmed_match",
            False
        )
    )

    # ----------------------------------------------
    # SOURCE
    # ----------------------------------------------
    normalized_paper["source"] = "zotero"

    return normalized_paper


# --------------------------------------------------
# PUBMED METADATA FOR PMID
# --------------------------------------------------
def get_pubmed_metadata_for_pmids(pmids):

    if not pmids:
        return {}

    summary_url = (
        f"{PUBMED_BASE_URL}/esummary.fcgi"
    )

    summary_params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "json"
    }

    response = requests.get(
        summary_url,
        params=summary_params
    )

    response.raise_for_status()

    data = response.json().get(
        "result",
        {}
    )

    metadata_by_pmid = {}

    for pmid in pmids:

        metadata = data.get(
            pmid,
            {}
        )

        if not metadata:
            continue

        # ------------------------------------------
        # AUTHORS
        # ------------------------------------------
        authors = [
            author.get("name")
            for author in metadata.get(
                "authors",
                []
            )
            if author.get("name")
        ]

        # ------------------------------------------
        # YEAR
        # ------------------------------------------
        pubdate = metadata.get(
            "pubdate",
            ""
        )

        year = (
            pubdate[:4]
            if pubdate
            else ""
        )

        # ------------------------------------------
        # DOI
        # ------------------------------------------
        doi = ""

        for article_id in metadata.get(
            "articleids",
            []
        ):

            if (
                article_id.get("idtype")
                == "doi"
            ):

                doi = article_id.get(
                    "value",
                    ""
                )

                break

        metadata_by_pmid[pmid] = {

            "pmid": pmid,

            "title":
                metadata.get(
                    "title",
                    ""
                ),

            "authors":
                authors,

            "year":
                year,

            "journal":
                metadata.get(
                    "fulljournalname",
                    ""
                ),

            "volume":
                metadata.get(
                    "volume",
                    ""
                ),

            "issue":
                metadata.get(
                    "issue",
                    ""
                ),

            "pages":
                metadata.get(
                    "pages",
                    ""
                ),

            "doi":
                doi
        }

    return metadata_by_pmid


# --------------------------------------------------
# PUBMED-ZOTERO TITLE MATCH
# --------------------------------------------------
def titles_match(
    zotero_title,
    pubmed_title
):

    zotero_normalized = (
        normalize_paper_title(
            zotero_title
        )
    )

    pubmed_normalized = (
        normalize_paper_title(
            pubmed_title
        )
    )

    if not zotero_normalized:
        return False

    if not pubmed_normalized:
        return False

    # Exact normalized match
    if (
        zotero_normalized
        == pubmed_normalized
    ):
        return True

    # Very conservative fallback
    similarity = (
        SequenceMatcher(
            None,
            zotero_normalized,
            pubmed_normalized
        )
        .ratio()
    )

    return similarity >= 0.97



# --------------------------------------------------
# NORMALIZED PUBMED TEXT
# --------------------------------------------------
def normalize_pubmed_text(text):
    if not text:
        return ""

    text = str(text)

    # Normalize Unicode characters
    text = unicodedata.normalize(
        "NFKC",
        text
    )

    # Attempt to repair common UTF-8 mojibake
    try:

        if any(
            marker in text
            for marker in [
                "Ã",
                "Â",
                "Ô",
                "Ç"
            ]
        ):

            text = (
                text
                .encode("latin1")
                .decode("utf-8")
            )

    except (
        UnicodeEncodeError,
        UnicodeDecodeError
    ):

        pass

    # Normalize whitespace
    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    return text


# --------------------------------------------------
# FIRST AUTHOR
# --------------------------------------------------
def get_first_author(authors):
    if not authors:
        return ""

    if isinstance(authors, list):

        if not authors:
            return ""

        first_author = str(
            authors[0]
        ).strip()

        # PubMed may return: "Cebula M", we only want: "Cebula"

        return first_author.split()[0]

    authors = str(
        authors
    ).strip()

    # Handle: # "Gluckman, Hanson & Spencer"

    if "," in authors:

        return authors.split(
            ","
        )[0].strip()


    # Handle: # "Gluckman & Hanson"

    if "&" in authors:

        return authors.split(
            "&"
        )[0].strip()

    return authors.split()[0]


# --------------------------------------------------
# FIRST AUTHOR SURNAME
# --------------------------------------------------
def get_first_author_surname(authors):
    if not authors:
        return ""

    authors = str(authors).strip()

    if not authors:
        return ""

    # Zotero format:
    # "Sangsuwan & Haghdoost"
    # "Rossnerova, Izzotti, Pulliero, Bast, Rattan & Rossner"
    # "Cebula, Schmidt & Arnér"

    first_author = authors.split("&")[0]

    first_author = first_author.split(",")[0]

    first_author = first_author.strip()

    # If there is a space-separated author name, keep the first component as the surname.
    first_author = first_author.split()[0]

    return first_author


# --------------------------------------------------
# PUBMED SEARCH QUERY
# --------------------------------------------------
def search_pubmed_query(query, limit=5):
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
        "retmax": limit
    }

    response = requests.get(
        search_url,
        params=search_params,
        timeout=20
    )

    response.raise_for_status()

    search_data = response.json()

    pmids = (
        search_data
        .get("esearchresult", {})
        .get("idlist", [])
    )

    if not pmids:
        return []

    # ------------------------------------------
    # ESUMMARY
    # ------------------------------------------
    summary_url = (
        f"{PUBMED_BASE_URL}/esummary.fcgi"
    )

    summary_params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "json"
    }

    response = requests.get(
        summary_url,
        params=summary_params,
        timeout=20
    )

    response.raise_for_status()

    summary_data = response.json()

    result_data = summary_data.get(
        "result",
        {}
    )

    papers = []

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

        year = pubdate[:4] if pubdate else ""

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

        papers.append(
            {
                "pmid": pmid,
                "title": metadata.get(
                    "title",
                    ""
                ),
                "authors": authors,
                "year": year,
                "doi": doi,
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
                )
            }
        )

    return papers


# --------------------------------------------------
# PUBMED METADATA
# --------------------------------------------------
def get_pubmed_metadata(pmid):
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
        params=fetch_params,
        timeout=20
    )

    response.raise_for_status()

    root = ET.fromstring(
        response.content
    )

    metadata = {
        "pmid": str(pmid),
        "doi": "",
        "pmcid": "",
        "abstract": ""
    }

    # ------------------------------------------
    # DOI
    # ------------------------------------------
    for article_id in root.findall(
        ".//ArticleId"
    ):

        id_type = article_id.attrib.get(
            "IdType",
            ""
        ).lower()

        value = (
            article_id.text or ""
        ).strip()

        if id_type == "doi":

            metadata["doi"] = value

        elif id_type == "pmc":

            metadata["pmcid"] = value

    # ------------------------------------------
    # ABSTRACT
    # ------------------------------------------
    abstract_parts = []

    for abstract_text in root.findall(
        ".//Abstract/AbstractText"
    ):

        text = "".join(
            abstract_text.itertext()
        ).strip()

        if not text:
            continue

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

    metadata["abstract"] = "\n".join(
        abstract_parts
    )

    return metadata


# ------------------------------------------
# IDENTIFIERS ENRICHMENT
# ------------------------------------------
def enrich_identifiers_from_pubmed(paper):
    pmid = str(
        paper.get(
            "pmid",
            ""
        )
    ).strip()

    # ------------------------------------------
    # NOTHING TO LOOK UP
    # ------------------------------------------

    if not pmid:

        return paper

    # ------------------------------------------
    # ALREADY COMPLETE
    # ------------------------------------------

    existing_doi = str(
        paper.get(
            "doi",
            ""
        )
    ).strip()

    existing_pmcid = str(
        paper.get(
            "pmcid",
            ""
        )
    ).strip()

    if (
        existing_doi
        and existing_pmcid
    ):

        return paper

    print()

    print("=" * 70)
    print("ENRICHING IDENTIFIERS FROM PUBMED")
    print("=" * 70)

    print(
        f"Title: "
        f"{paper.get('title', '')}"
    )

    print(
        f"PMID: {pmid}"
    )

    try:

        pubmed_metadata = (
            get_pubmed_metadata(
                pmid
            )
        )

    except Exception as error:

        print(
            "⚠ PubMed metadata lookup failed:"
        )

        print(
            repr(error)
        )

        return paper

    # ------------------------------------------
    # DOI
    # ------------------------------------------
    if (
        not existing_doi
        and pubmed_metadata.get("doi")
    ):

        paper["doi"] = (
            pubmed_metadata["doi"]
        )

        print(
            f"✓ DOI retrieved from PubMed: "
            f"{paper['doi']}"
        )

    # ------------------------------------------
    # PMCID
    # ------------------------------------------
    if (
        not existing_pmcid
        and pubmed_metadata.get("pmcid")
    ):

        paper["pmcid"] = (
            pubmed_metadata["pmcid"]
        )

        print(
            f"✓ PMCID retrieved from PubMed: "
            f"{paper['pmcid']}"
        )

    # ------------------------------------------
    # ABSTRACT
    # ------------------------------------------
    if (
        not paper.get("abstract")
        and pubmed_metadata.get("abstract")
    ):

        paper["abstract"] = (
            pubmed_metadata["abstract"]
        )

        print(
            "✓ Abstract retrieved from PubMed"
        )

    return paper


# ------------------------------------------
# TITLE NORMALIZATION
# ------------------------------------------
def normalize_title(title):
    if not title:
        return ""

    title = str(title)

    # Normalize Unicode characters
    title = unicodedata.normalize(
        "NFKD",
        title
    )

    # Convert to lowercase
    title = title.lower()

    # Normalize common scientific symbols
    title = title.replace(
        "γ",
        "gamma"
    )

    # Replace different dash characters
    title = title.replace("–", "-")
    title = title.replace("—", "-")
    title = title.replace("-", "-")

    # Remove punctuation
    title = re.sub(
        r"[^\w\s]",
        " ",
        title
    )

    # Collapse multiple spaces
    title = re.sub(
        r"\s+",
        " ",
        title
    )

    return title.strip()


# ------------------------------------------
# ZOTERO PAPERS ENRICHMENT
# ------------------------------------------
def enrich_zotero_paper_from_pubmed(paper):
        
    # ------------------------------------------
    # EXTRACT IDENTIFIERS FROM ZOTERO
    # ------------------------------------------

    doi = str(
        paper.get(
            "doi",
            ""
        )
    ).strip()
    
    print(f"Zotero DOI: {doi}")


    pmid = str(
        paper.get(
            "pmid",
            ""
        )
    ).strip()
    
    print(f"Zotero PMID: {pmid}")

    # ------------------------------------------
    # USE EXISTING PMID DIRECTLY
    # ------------------------------------------
    if pmid:

        print()

        print(
            f"✓ EXISTING ZOTERO PMID FOUND: "
            f"{pmid}"
        )

        paper["pubmed_match"] = True

        return enrich_identifiers_from_pubmed(
            paper
        )

    # --------------------------------------
    # CHECK DOI RESULTS
    # --------------------------------------
    if doi:

        print()
        print(
            f"Searching PubMed by DOI: "
            f"{doi}"
        )

        try:

            doi_candidates = (
               search_pubmed_query(
                    f'"{doi}"[AID]',
                    limit=5
                )
           )

        except Exception as error:

            print(
                f"⚠ DOI search failed: "
                f"{error}"
            )

            doi_candidates = []

        # --------------------------------------
        # VALIDATE DOI MATCH
        # --------------------------------------
        zotero_title = normalize_title(
            paper.get(
                "title",
                ""
            )
        )

        for candidate in doi_candidates:

            pubmed_title = normalize_title(
                candidate.get(
                    "title",
                    ""
                )
            )

            print()

            print(
                "DOI SEARCH RESULT:"
            )

            print(
                f"  Zotero title: "
                f"{paper.get('title', '')}"
            )

            print(
                f"  PubMed title: "
                f"{candidate.get('title', '')}"
            )

            print(
                f"  Zotero year: "
                f"{paper.get('year', '')}"
            )

            print(
                f"  PubMed year: "
                f"{candidate.get('year', '')}"
            )

            # ----------------------------------
            # EXACT TITLE MATCH
            # ----------------------------------

            if pubmed_title == zotero_title:

                print(
                    "✓ VERIFIED DOI MATCH"
                )

                best_match = candidate

                break

        else:

            best_match = None

            if doi_candidates:

                print()

                print(
                    "⚠ DOI RESULT DOES NOT "
                    "MATCH ZOTERO TITLE"
                )

                print(
                    "Ignoring DOI and continuing "
                    "with title searches."
                )
    
    # ------------------------------------------
    # EXTRACT AUTHOR AND YEAR FROM ZOTERO
    # ------------------------------------------
    authors = paper.get(
        "authors",
        ""
    )

    year = str(
        paper.get(
            "year",
            ""
        )
    ).strip()


    first_author = ""

    if isinstance(authors, list):

        if authors:

            first_author = str(
                authors[0]
            ).strip()

    else:

        authors = str(
            authors
        ).strip()

        if authors:
            # Examples:
            #
            # "Gluckman, Hanson & Spencer"
            # -> "Gluckman"
            #
            # "Sangsuwan & Haghdoost"
            # -> "Sangsuwan"
            #
            # "Calabrese"
            # -> "Calabrese"

            author_parts = re.split(
                r"\s*(?:,|&|\band\b|;)\s*",
                authors,
                flags=re.IGNORECASE
            )

            if author_parts:

                first_author = (
                    author_parts[0]
                    .strip()
                )
                
        
    title = str(
    paper.get("title", "")
    ).strip()

    if not title:

        paper["pubmed_match"] = False

        return paper
    
    # ------------------------------------------
    # PREPARE PUBMED-SAFE TITLE
    # ------------------------------------------
    pubmed_title = re.sub(
        r"[,:;]",
        " ",
        title
    )

    pubmed_title = re.sub(
        r"\s+",
        " ",
        pubmed_title
    ).strip()    
    
    print()
    print("=" * 70)
    print("PUBMED ENRICHMENT")
    print("=" * 70)

    print(f"Title: {title}")

    # ------------------------------------------
    # SEARCH PUBMED USING MULTIPLE STRATEGIES
    # ------------------------------------------    
    search_queries = []

    # Strategy 1:
    # Exact title + first author + year; most precise strategy.
    if first_author and year:
        search_queries.append(
            (
                "TITLE + AUTHOR + YEAR",
                f'"{title}" AND '
                f'{first_author}[Author] AND '
                f'{year}[DP]'
            )
        )

    # Strategy 2:
    # Exact title + first author
    if first_author:
        search_queries.append(
            (
                "TITLE + AUTHOR",
                f'"{title}" AND '
                f'{first_author}[Author]'
            )
        )

    # Strategy 3:
    # Exact title + year
    if year:
        search_queries.append(
            (
                "TITLE + YEAR",
                f'"{title}" AND '
                f'{year}[DP]'
            )
        )

    # Strategy 4:
    # Exact title only
    search_queries.append(
        (
            "EXACT TITLE",
            f'"{title}"'
        )
    )

    # Strategy 5:
    # Relaxed title search + author + year.
    # No quotation marks around the title. This allows PubMed to process individual title terms instead of requiring an exact phrase.
    if first_author and year:

        search_queries.append(
            (
                "RELAXED TITLE + AUTHOR + YEAR",
                f'{title} AND '
                f'{first_author}[Author] AND '
                f'{year}[DP]'
            )
        )

    # Strategy 6:
    # Relaxed title + author.
    if first_author:

        search_queries.append(
            (
                "RELAXED TITLE + AUTHOR",
                f'{title} AND '
                f'{first_author}[Author]'
            )
        )
        
    # Strategy 7:
    # Plain unquoted title search.
    # This reproduces entering only the title directly into the PubMed search box, without quotation marks,
    # AND operators, or field restrictions.
    #
    # Useful for older articles and titles containing
    # punctuation, chemical names, or special characters.

    search_queries.append(
        (
            "PLAIN TITLE SEARCH",
            title
        )
    )

    # Strategy 8:
    # Manual-style search.
    # This mimics what you successfully type directly into the PubMed search box:
    #
    # title + first author + year
    #
    # No quotation marks and no restrictive field tags.
    manual_query_parts = [title]

    if first_author:

        manual_query_parts.append(
            first_author
        )

    if year:

        manual_query_parts.append(
            year
        )


    search_queries.append(
        (
            "MANUAL-STYLE SEARCH",
            " ".join(manual_query_parts)
        )
    )
 
    # ------------------------------------------
    # SELECT BEST MATCH
    # ------------------------------------------
    zotero_title = normalize_title(
        title
    )

    best_match = None

    print()

    print("ZOTERO TITLE:")
    print(repr(paper.get("title", "")))

    print("NORMALIZED ZOTERO TITLE:")
    print(repr(zotero_title))

    print()

    # ------------------------------------------
    # RUN SEARCH STRATEGIES ONE BY ONE
    # ------------------------------------------

    for strategy_name, query in search_queries:

        print()

        print(
            "Searching PubMed:"
        )

        print(
            f"  Strategy: {strategy_name}"
        )

        print(
            f"  Query: {query}"
        )

        try:
            query_candidates = (
                search_pubmed_query(
                    query,
                    limit=10
                )
            )

        except Exception as error:

            print(
                f"⚠ PubMed search failed: "
                f"{error}"
            )

            continue


        print(
            f"PubMed candidates: "
            f"{len(query_candidates)}"
        )


        # ------------------------------------------
        # CHECK CANDIDATES IMMEDIATELY
        # ------------------------------------------
        for candidate in query_candidates:

            original_pubmed_title = (
                candidate.get(
                    "title",
                    ""
                )
            )

            pubmed_title = normalize_title(
                original_pubmed_title
            )

            print()

            print("PUBMED TITLE:")
            print(repr(original_pubmed_title))

            print("NORMALIZED PUBMED TITLE:")
            print(repr(pubmed_title))

            print(
                f"TITLE MATCH: "
                f"{pubmed_title == zotero_title}"
            )

            print()

            # ------------------------------------------
            # VERIFIED TITLE MATCH
            # ------------------------------------------
            if pubmed_title == zotero_title:

                best_match = candidate

                print(
                    "✓ VERIFIED PUBMED MATCH FOUND"
                )

                print(
                    f"  Strategy: {strategy_name}"
                )

                break

        # ------------------------------------------
        # STOP AFTER VERIFIED MATCH
        # ------------------------------------------
        if best_match:

            break


    # ------------------------------------------
    # NO MATCH FOUND
    # ------------------------------------------
    if not best_match:

        paper["pubmed_match"] = False

        return paper


    # ------------------------------------------
    # PUBMED MATCH FOUND
    # ------------------------------------------
    paper["pmid"] = best_match.get(
        "pmid",
        ""
    )

    paper["pubmed_match"] = True


    # ------------------------------------------
    # UPDATE BASIC METADATA
    # ------------------------------------------
    paper["authors"] = best_match.get(
        "authors",
        paper.get("authors", "")
    )

    paper["year"] = best_match.get(
        "year",
        paper.get("year", "")
    )

    paper["journal"] = best_match.get(
        "journal",
        paper.get("journal", "")
    )

    paper["volume"] = best_match.get(
        "volume",
        paper.get("volume", "")
    )

    paper["issue"] = best_match.get(
        "issue",
        paper.get("issue", "")
    )

    paper["pages"] = best_match.get(
        "pages",
        paper.get("pages", "")
    )


    # ------------------------------------------
    # RETRIEVE MISSING IDENTIFIERS FROM PUBMED
    # ------------------------------------------
       
    return enrich_identifiers_from_pubmed(
        paper
    )

# --------------------------------------------------
# CRITICAL REVIEWER
# --------------------------------------------------
def review_evidence(
    user_question,
    query_analysis,
    evidence_package
):

    evidence_json = json.dumps(
        evidence_package,
        ensure_ascii=False,
        indent=2
    )

    query_json = json.dumps(
        query_analysis,
        ensure_ascii=False,
        indent=2
    )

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

Evidence assessment rules:

- Each entry in "evidence_assessment" MUST correspond to exactly one
  individual paper from the provided evidence.

- The value of "paper" MUST be the exact title of that paper as provided
  in the retrieved evidence.

- The value of "reference_number" MUST be the reference number
  assigned to that paper in the evidence package.

- Do not combine multiple papers into one evidence_assessment entry.

- Do not create synthesized evidence groups, categories, collective
  descriptions, or summary labels as entries in "evidence_assessment".

- Only individual, identifiable retrieved papers may be included
  in "evidence_assessment".

- Every paper listed in "evidence_assessment" must be traceable to
  one specific paper title and reference number in the provided evidence.

- If several papers collectively support a conclusion, assess each
  relevant paper separately rather than creating a combined evidence entry.

Confidence assessment rules:

- "high": Multiple directly relevant studies provide consistent and
  convincing evidence.
- "moderate": Evidence is relevant but has limitations, inconsistencies,
  or incomplete coverage.
- "low": Evidence is sparse, indirect, inconsistent, or insufficient
  to answer the question reliably.

- Confidence must reflect the quality, relevance, and consistency
  of the supplied evidence, not merely the number of papers.

Return ONLY valid JSON in exactly this format:

{{
    "answer_summary": "...",

    "overall_confidence": "high / moderate / low",

    "confidence_explanation": "...",

    "evidence_assessment": [
        {{
            "reference_number": 1,
            "paper": "Exact title of one retrieved paper",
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
{query_json}

--------------------------------------------------
EVIDENCE PACKAGE
--------------------------------------------------
{evidence_json}
"""

    print("\nPreparing critical evidence review...")

    print(
        f"Number of papers: {len(evidence_package)}"
    )

    print(
        f"Evidence text size: {len(evidence_json):,} characters"
    )

    print(
        f"Complete prompt size: {len(prompt):,} characters"
    )

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    try:

        return json.loads(
            response.output_text
        )

    except json.JSONDecodeError as error:

        raise ValueError(
            "The AI returned invalid JSON during critical evidence review. "
            f"Error: {error}. "
            f"Response excerpt: {response.output_text[:2000]}"
        ) from error




def summarize_papers(
    user_question,
    query_analysis,
    evidence_package
):

    evidence_json = json.dumps(
        evidence_package,
        ensure_ascii=False,
        indent=2
    )

    query_json = json.dumps(
        query_analysis,
        ensure_ascii=False,
        indent=2
    )

    prompt = f"""
You are a scientific literature reviewer.

Your task is to produce a structured literature overview based
ONLY on the retrieved scientific papers provided below.

The overview should resemble the introduction or background
section of a scientific review article.

Do not simply summarize each paper individually.

Instead, synthesize the literature into a coherent scientific
narrative.

--------------------------------------------------
REFERENCE CITATION RULES
--------------------------------------------------

Each paper in the evidence package has a unique
"reference_number".

You MUST use these reference numbers as citations in the text.

Use square brackets:

[1]

[2, 4]

[1–3]

Citations must be placed close to the scientific statements they
support.

Do not invent reference numbers.

Do not cite papers that do not support the relevant statement.

Use only reference numbers corresponding to papers in the
provided evidence package.

Do not place all citations at the end of the section.
Integrate them naturally throughout the text.

--------------------------------------------------
WRITING STYLE
--------------------------------------------------

Write in the style of a scientific review article.

The literature overview should:

- introduce the scientific topic;
- explain its importance;
- describe the major findings in the literature;
- synthesize findings across multiple studies;
- identify important research themes;
- describe areas of agreement and disagreement;
- identify important uncertainties;
- distinguish observational findings from experimental or
  mechanistic evidence where relevant.

Do not simply list individual papers.

--------------------------------------------------
RETURN FORMAT
--------------------------------------------------

Return ONLY valid JSON in this format:

{{
    "literature_overview": "...",

    "background": "...",

    "current_state_of_knowledge": "...",

    "major_research_themes": [
        {{
            "theme": "...",
            "summary": "..."
        }}
    ],

    "knowledge_gaps": [
        "..."
    ],

    "overall_literature_perspective": "..."
}}

--------------------------------------------------
USER QUESTION
--------------------------------------------------

{user_question}

--------------------------------------------------
QUERY ANALYSIS
--------------------------------------------------

{query_json}

--------------------------------------------------
NUMBERED EVIDENCE PACKAGE
--------------------------------------------------

{evidence_json}
"""

    print("\nPreparing literature overview...")

    print(
        f"Number of papers: {len(evidence_package)}"
    )

    print(
        f"Evidence text size: {len(evidence_json):,} characters"
    )

    print(
        f"Complete prompt size: {len(prompt):,} characters"
    )

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    try:

        return json.loads(
            response.output_text
        )

    except json.JSONDecodeError as error:

        raise ValueError(
            "The AI returned an invalid JSON response "
            "when generating the literature overview. "
            f"Error: {error}. "
            f"Response excerpt: {response.output_text[:2000]}"
        ) from error



def normalize_grant_references(
    proposal
):
    """
    Rebuild the grant proposal reference numbering so that
    the in-text citations and reference list use one consistent
    sequential numbering system.

    The AI may internally use the source reference numbers,
    but the final proposal will use [1], [2], [3], etc.
    """

    references = proposal.get(
        "references",
        []
    )

    if not isinstance(
        references,
        list
    ):
        proposal["references"] = []
        return proposal

    # --------------------------------------------------
    # BUILD REFERENCE MAP
    #
    # Original source number -> new proposal number
    # --------------------------------------------------

    reference_map = {}

    normalized_references = []

    new_number = 1

    for reference in references:

        if isinstance(
            reference,
            dict
        ):

            reference_text = reference.get(
                "reference",
                ""
            )

            original_number = reference.get(
                "number"
            )

        elif isinstance(
            reference,
            str
        ):

            reference_text = reference

            original_number = None

        else:

            continue

        # ----------------------------------------------
        # Extract original source reference number
        # ----------------------------------------------

        if original_number is None:

            match = re.match(
                r"^\s*(?:\[(\d+)\]|(\d+)[\.\)])\s*",
                reference_text
            )

            if match:

                original_number = (
                    match.group(1)
                    or
                    match.group(2)
                )

        try:

            original_number = int(
                original_number
            )

        except (
            TypeError,
            ValueError
        ):

            continue

        reference_map[
            original_number
        ] = new_number

        # ----------------------------------------------
        # Remove old reference number from text
        # ----------------------------------------------

        cleaned_reference = re.sub(
            r"^\s*(?:\[\d+\]|\d+[\.\)])\s*",
            "",
            reference_text
        ).strip()

        normalized_references.append(
            {
                "number": new_number,
                "reference": cleaned_reference
            }
        )

        new_number += 1

    # --------------------------------------------------
    # REPLACE CITATIONS IN ALL PROPOSAL TEXT
    # --------------------------------------------------

    citation_pattern = re.compile(
        r"\[([0-9,\s\-–—]+)\]"
    )

    def replace_citation(
        match
    ):

        content = match.group(1)

        parts = re.split(
            r"\s*,\s*",
            content
        )

        new_numbers = []

        for part in parts:

            part = part.strip()

            # ------------------------------------------
            # RANGE
            # ------------------------------------------

            if re.search(
                r"[-–—]",
                part
            ):

                range_parts = re.split(
                    r"\s*[-–—]\s*",
                    part
                )

                if len(range_parts) == 2:

                    try:

                        start = int(
                            range_parts[0]
                        )

                        end = int(
                            range_parts[1]
                        )

                        mapped_numbers = []

                        for number in range(
                            start,
                            end + 1
                        ):

                            if number in reference_map:

                                mapped_numbers.append(
                                    reference_map[number]
                                )

                        new_numbers.extend(
                            mapped_numbers
                        )

                    except ValueError:

                        pass

            # ------------------------------------------
            # SINGLE REFERENCE
            # ------------------------------------------

            else:

                try:

                    number = int(part)

                    if number in reference_map:

                        new_numbers.append(
                            reference_map[number]
                        )

                except ValueError:

                    pass

        if not new_numbers:

            return match.group(0)

        # Remove duplicates while preserving order

        unique_numbers = []

        for number in new_numbers:

            if number not in unique_numbers:

                unique_numbers.append(
                    number
                )

        return (
            "["
            +
            ",".join(
                str(number)
                for number in unique_numbers
            )
            +
            "]"
        )

    # --------------------------------------------------
    # RECURSIVELY REPLACE CITATIONS
    # --------------------------------------------------

    def normalize_value(
        value
    ):

        if isinstance(
            value,
            str
        ):

            return citation_pattern.sub(
                replace_citation,
                value
            )

        if isinstance(
            value,
            list
        ):

            return [
                normalize_value(item)
                for item in value
            ]

        if isinstance(
            value,
            dict
        ):

            return {
                key:
                    normalize_value(item)
                for key, item in value.items()
            }

        return value

    # Don't normalize the references themselves yet
    proposal_without_references = {
        key: value
        for key, value in proposal.items()
        if key != "references"
    }

    normalized_proposal = normalize_value(
        proposal_without_references
    )

    normalized_proposal[
        "references"
    ] = normalized_references

    return normalized_proposal



# --------------------------------------------------
# SYNTHESIZE RESEARCH SUMMARY
# --------------------------------------------------
def synthesize_research_summary(
    paper_analyses,
    research_topic="",
    purpose="",
    target_words=None,
    max_pages=None,
    required_sections=""
):

    if not paper_analyses:

        raise ValueError(
            "No paper analyses are available for synthesis."
        )

    # --------------------------------------------------
    # DETERMINE TARGET WORD COUNT
    # --------------------------------------------------

    effective_target_words = None

    if target_words:
        effective_target_words = target_words

    elif max_pages:
        effective_target_words = max_pages * 500

    # --------------------------------------------------
    # PREPARE PAPER ANALYSES
    # --------------------------------------------------

    numbered_papers = []

    for paper in paper_analyses:

        numbered_papers.append(
            {
                "reference_number": paper.get(
                    "reference_number"
                ),

                "title": paper.get(
                    "title",
                    ""
                ),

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

                "pmid": paper.get(
                    "pmid",
                    ""
                ),

                "study_type": paper.get(
                    "study_type",
                    ""
                ),

                "research_question": paper.get(
                    "research_question",
                    ""
                ),

                "model_or_population": paper.get(
                    "model_or_population",
                    ""
                ),

                "experimental_design": paper.get(
                    "experimental_design",
                    ""
                ),

                "methods": paper.get(
                    "methods",
                    ""
                ),

                "main_findings": paper.get(
                    "main_findings",
                    []
                ),

                "limitations": paper.get(
                    "limitations",
                    []
                ),

                "scientific_significance": paper.get(
                    "scientific_significance",
                    ""
                ),

                "relevance_to_research_topic": paper.get(
                    "relevance_to_research_topic",
                    ""
                )
            }
        )

    # --------------------------------------------------
    # WRITING CONSTRAINTS
    # --------------------------------------------------

    constraints = f"""
Target words:
{target_words if target_words else "Not specified"}

Target pages:
{max_pages if max_pages else "Not specified"}

Approximate target words:
{effective_target_words if effective_target_words else "Not specified"}

Required sections:
{required_sections or "Not specified"}
"""

    # --------------------------------------------------
    # PROMPT
    # --------------------------------------------------

    prompt = f"""
You are a scientific writer preparing a detailed research
summary based ONLY on the scientific papers analyzed below.

The requested summary length is a substantive requirement.

When a target word count is specified, generate sufficient
scientific detail to approach that target rather than
producing a short summary.

When only a target page count is specified, use approximately
600 words per page as the working conversion and generate
sufficient scientific detail to approach the corresponding
word target.

The papers were selected by the user from their Zotero
library. The paper analyses were prepared from the complete
available paper texts.

Every paper analysis supplied below represents a paper the
user selected for inclusion. Use every supplied paper in the
research summary: cite each paper at least once where its
findings are relevant, and include every supplied paper in
the references array. Do not silently omit a paper because
its findings are less prominent or overlap with another study.

Your task is to synthesize the papers into a coherent
scientific research summary.

Do NOT simply summarize the papers one by one.

Instead, integrate the findings across studies and explain
how they collectively contribute to understanding the
research topic.

--------------------------------------------------
RESEARCH TOPIC
--------------------------------------------------

{research_topic or "Not specified"}

--------------------------------------------------
PURPOSE OF THE SUMMARY
--------------------------------------------------

{purpose or "Not specified"}

--------------------------------------------------
WRITING CONSTRAINTS
--------------------------------------------------

{constraints}

--------------------------------------------------
TARGET LENGTH
--------------------------------------------------

If a target page count is specified and no maximum word
count is specified, use approximately 500 words per
requested page as a planning target.

For example:

5 pages  ≈ 2,500 words
10 pages ≈ 5,000 words
15 pages ≈ 7,500 words
20 pages ≈ 10,000 words

For the current request, the approximate target is:

{effective_target_words if effective_target_words else "Not specified"} words.

Do not stop after producing a short summary simply because
the papers can be summarized briefly.

When a longer summary is requested, develop the synthesis
in greater scientific depth.

Expand, where supported by the supplied paper analyses:

- scientific background;
- current state of knowledge;
- major research questions;
- research themes;
- similarities between studies;
- differences between studies;
- methodological differences;
- study populations and experimental models;
- experimental approaches;
- important findings;
- relationships between findings;
- conflicting or inconsistent findings;
- limitations;
- uncertainties;
- scientific significance;
- remaining research questions;
- future research directions.

The additional content must remain grounded ONLY in the
supplied paper analyses.

Do not add generic scientific background that is not
supported by the supplied material.

Do not repeat the same findings merely to increase length.

Do not invent information to reach the requested length.

--------------------------------------------------
REFERENCE CITATION RULES
--------------------------------------------------

Each paper has been assigned a stable reference number.

You MUST use these numbers when citing information from
the papers.

Use square-bracket citations such as:

[1]

[2, 4]

[1–3]

Important:

- Use ONLY reference numbers that exist in the supplied
  paper analyses.
- Do NOT invent reference numbers.
- Do NOT renumber the papers.
- Use the same reference number consistently throughout
  the document.
- Place citations close to the scientific statements
  they support.
- Do not put all citations at the end of a large paragraph.
- Cite a statement only when the corresponding paper
  actually supports it.
- If several papers independently support the same
  conclusion, multiple citations may be used.
- Distinguish findings directly demonstrated by the papers
  from interpretations proposed by the authors.
- Do not turn associations into causal conclusions.
- Do not claim that findings from animal or cellular
  studies demonstrate effects in humans unless the
  supplied papers explicitly establish this.

--------------------------------------------------
SCIENTIFIC INTEGRITY
--------------------------------------------------

Use ONLY information contained in the supplied paper
analyses.

Do not invent:

- experimental results;
- numerical data;
- study populations;
- mechanisms;
- methods;
- publications;
- references;
- clinical implications;
- causal relationships.

If the supplied papers do not provide enough evidence for
a particular statement, do not make the statement.

Where studies disagree, describe the disagreement rather
than resolving it without evidence.

Where evidence is limited, explicitly acknowledge the
limitation.

--------------------------------------------------
SYNTHESIS REQUIREMENTS
--------------------------------------------------

The summary should:

1. Introduce the research area and its scientific context.

2. Explain the major research questions addressed by the
   selected papers.

3. Identify major research themes emerging across the
   studies.

4. Integrate findings across papers rather than discussing
   each paper independently.

5. Identify areas where findings are consistent.

6. Identify important differences or disagreements.

7. Consider methodological differences where they affect
   interpretation.

8. Identify important limitations and uncertainties.

9. Explain the scientific significance of the combined
   findings.

10. Identify remaining questions and potential future
    research directions when these are supported by the
    supplied papers.

The result should read like a coherent scientific research
summary, not a collection of paper abstracts.

--------------------------------------------------
RETURN FORMAT
--------------------------------------------------

Return ONLY valid JSON.

Use exactly this structure:

{{
    "title": "...",

    "research_background": "...",

    "research_programme": "...",

    "major_findings": "...",

    "research_themes": [
        {{
            "theme": "...",
            "summary": "..."
        }}
    ],

    "integration_of_findings": "...",

    "scientific_significance": "...",

    "remaining_questions": "...",

    "future_directions": "...",

    "references": [
        {{
            "reference_number": 1,
            "reference": "..."
        }}
    ]
}}

--------------------------------------------------
REFERENCE LIST RULES
--------------------------------------------------

The "references" array must contain every paper in the
supplied paper analyses, and every such paper must be cited
at least once in the generated summary.

Use the original reference_number assigned to each paper.

Do NOT create new reference numbers.

Ensure every paper in the reference list is cited in the summary.

The reference text should be constructed only from the
bibliographic information supplied for that paper.

--------------------------------------------------
PAPER ANALYSES
--------------------------------------------------

{json.dumps(
    numbered_papers,
    indent=2,
    ensure_ascii=False
)}
"""

    # --------------------------------------------------
    # OPENAI
    # --------------------------------------------------

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    summary = json.loads(
        response.output_text
    )

    # --------------------------------------------------
    # DIAGNOSTIC
    # --------------------------------------------------

    initial_parts = [
        summary.get(
            "research_background",
            ""
        ),

        summary.get(
            "research_programme",
            ""
        ),

        summary.get(
            "major_findings",
            ""
        ),

        summary.get(
            "integration_of_findings",
            ""
        ),

        summary.get(
            "scientific_significance",
            ""
        ),

        summary.get(
            "remaining_questions",
            ""
        ),

        summary.get(
            "future_directions",
            ""
        )
    ]

    initial_text = "\n\n".join(
        part
        for part in initial_parts
        if isinstance(
            part,
            str
        ) and part.strip()
    )

    print(
        "GENERATED SUMMARY WORD COUNT:",
        len(
            initial_text.split()
        )
    )

    # --------------------------------------------------
    # EXPAND TO TARGET LENGTH
    # --------------------------------------------------

    if effective_target_words:

        for expansion_pass in range(2):

            current_parts = [
                summary.get(
                    "research_background",
                    ""
                ),

                summary.get(
                    "research_programme",
                    ""
                ),

                summary.get(
                    "major_findings",
                    ""
                ),

                summary.get(
                    "integration_of_findings",
                    ""
                ),

                summary.get(
                    "scientific_significance",
                    ""
                ),

                summary.get(
                    "remaining_questions",
                    ""
                ),

                summary.get(
                    "future_directions",
                    ""
                )
            ]

            current_text = "\n\n".join(
                part
                for part in current_parts
                if isinstance(
                    part,
                    str
                ) and part.strip()
            )

            current_words = len(
                current_text.split()
            )

            print(
                f"SUMMARY EXPANSION PASS "
                f"{expansion_pass + 1} "
                f"WORD COUNT:",
                current_words
            )

            if current_words >= effective_target_words * 0.95:
                break

            summary = expand_research_summary(
                summary,
                effective_target_words
            )


    # --------------------------------------------------
    # CUSTOM REQUIRED SECTIONS
    # --------------------------------------------------

    if required_sections and required_sections.strip():

        summary = restructure_research_summary(
            summary,
            required_sections,
            effective_target_words
        )

    summary = enforce_research_summary_paper_coverage(
        summary,
        numbered_papers
    )

    return summary


def get_summary_cited_reference_numbers(summary):

    summary_text = "\n".join(
        str(value)
        for key, value in summary.items()
        if key != "references"
    )

    cited_numbers = set()

    for citation in re.findall(
        r"\[([0-9]+(?:\s*[,;\u2013\u2014-]\s*[0-9]+)*)\]",
        summary_text
    ):
        for item in re.split(r"\s*[,;]\s*", citation):
            range_match = re.fullmatch(
                r"([0-9]+)\s*[\u2013\u2014-]\s*([0-9]+)",
                item
            )

            if range_match:
                start, end = map(int, range_match.groups())
                cited_numbers.update(range(start, end + 1))
            elif item.isdigit():
                cited_numbers.add(int(item))

    return cited_numbers


def enforce_research_summary_paper_coverage(
    summary,
    numbered_papers
):

    if not isinstance(summary, dict):
        raise ValueError(
            "The research summary was not returned as a JSON object."
        )

    expected_numbers = {
        paper["reference_number"]
        for paper in numbered_papers
    }

    client = get_openai_client()

    for revision in range(3):
        cited_numbers = get_summary_cited_reference_numbers(
            summary
        )
        missing_numbers = expected_numbers - cited_numbers

        print(
            "RESEARCH SUMMARY PAPER COVERAGE:",
            f"{len(expected_numbers) - len(missing_numbers)}"
            f"/{len(expected_numbers)} papers cited",
            flush=True
        )

        if not missing_numbers:
            break

        missing_papers = [
            paper
            for paper in numbered_papers
            if paper["reference_number"] in missing_numbers
        ]

        prompt = f"""
Revise the scientific research summary below so that every
currently missing selected paper contributes to its scientific
synthesis. The missing reference numbers are:
{sorted(missing_numbers)}

Use the supplied analyses for those papers to add accurate,
relevant findings to the appropriate summary sections. Cite
each missing paper at least once using its existing number in
square brackets. Preserve all supported content and citations
already in the summary. Include every selected paper in the
references array, with its original number and supplied
bibliographic details. Do not invent findings or references.

Return only valid JSON with the same keys and structure as the
current summary.

CURRENT SUMMARY:
{json.dumps(summary, ensure_ascii=False, indent=2)}

ANALYSES FOR PAPERS THAT MUST BE ADDED:
{json.dumps(missing_papers, ensure_ascii=False, indent=2)}
"""

        response = client.responses.create(
            model="gpt-5.6-luna",
            input=prompt
        )

        summary = json.loads(
            response.output_text
        )

        if not isinstance(summary, dict):
            raise ValueError(
                "The revised research summary was not returned "
                "as a JSON object."
            )

    remaining_numbers = expected_numbers - get_summary_cited_reference_numbers(
        summary
    )

    if remaining_numbers:
        raise ValueError(
            "The generated research summary did not cite every "
            "selected paper after three coverage revisions. "
            "Missing reference numbers: "
            + ", ".join(map(str, sorted(remaining_numbers)))
        )

    supplied_references = summary.get("references", [])
    if not isinstance(supplied_references, list):
        supplied_references = []

    existing_references = {
        reference.get("reference_number"): reference
        for reference in supplied_references
        if isinstance(reference, dict)
    }

    complete_references = []

    for paper in numbered_papers:
        reference_number = paper["reference_number"]
        existing_reference = existing_references.get(
            reference_number,
            {}
        )

        reference_text = existing_reference.get(
            "reference",
            ""
        )

        if not reference_text:
            authors = paper.get("authors", [])
            if isinstance(authors, list):
                authors = "; ".join(
                    str(author)
                    for author in authors
                    if author
                )

            details = [
                str(authors).strip(),
                f"({paper.get('year')})" if paper.get("year") else "",
                str(paper.get("title", "")).strip(),
                str(paper.get("journal", "")).strip(),
            ]
            reference_text = ". ".join(
                detail.rstrip(".")
                for detail in details
                if detail
            )

            volume_issue = paper.get("volume", "")
            if paper.get("issue"):
                volume_issue = (
                    f"{volume_issue}({paper['issue']})"
                    if volume_issue
                    else str(paper["issue"])
                )

            if volume_issue:
                reference_text += f". {volume_issue}"
            if paper.get("pages"):
                reference_text += f", {paper['pages']}"
            if paper.get("doi"):
                reference_text += f". DOI: {paper['doi']}"
            if paper.get("pmid"):
                reference_text += f". PMID: {paper['pmid']}"
        
        # --------------------------------------------------
        # RESTORE DOI AND PMID FROM ORIGINAL PAPER METADATA
        # --------------------------------------------------

        doi = str(paper.get("doi") or "").strip()
        pmid = str(paper.get("pmid") or "").strip()

        # Add DOI if it is available in the original metadata
        # but missing from the generated reference.
        if doi and doi.lower() not in reference_text.lower():

            reference_text = (
                reference_text.rstrip(" .;")
                + f". DOI: {doi}"
            )

        # Add PMID if it is available in the original metadata
        # but missing from the generated reference.
        if pmid and pmid.lower() not in reference_text.lower():

            reference_text = (
                reference_text.rstrip(" .;")
                + f". PMID: {pmid}"
            )

        complete_references.append(
            {
                "reference_number": reference_number,
                "reference": reference_text or paper.get("title", "")
            }
        )

    summary["references"] = complete_references

    return summary

# --------------------------------------------------
# EXPAND RESEARCH SUMMARY TO TARGET LENGTH
# --------------------------------------------------
def expand_research_summary(
    summary,
    target_words
):

    if not target_words:
        return summary

    # --------------------------------------------------
    # BUILD TEXT TO EXPAND
    # --------------------------------------------------

    content_parts = [
        summary.get(
            "research_background",
            ""
        ),

        summary.get(
            "research_programme",
            ""
        ),

        summary.get(
            "major_findings",
            ""
        ),

        summary.get(
            "integration_of_findings",
            ""
        ),

        summary.get(
            "scientific_significance",
            ""
        ),

        summary.get(
            "remaining_questions",
            ""
        ),

        summary.get(
            "future_directions",
            ""
        )
    ]

    current_text = "\n\n".join(
        part
        for part in content_parts
        if isinstance(
            part,
            str
        ) and part.strip()
    )

    current_words = len(
        current_text.split()
    )

    print(
        "SUMMARY EXPANSION INPUT WORD COUNT:",
        current_words
    )

    # --------------------------------------------------
    # ALREADY LONG ENOUGH
    # --------------------------------------------------

    if current_words >= target_words * 0.95:
        return summary

    # --------------------------------------------------
    # EXPANSION PROMPT
    # --------------------------------------------------

    prompt = f"""
You are an experienced scientific writer.

You are revising an existing scientific research summary.

The current summary contains approximately
{current_words} words.

The requested target is approximately
{target_words} words.

Your task is to EXPAND the existing summary while
preserving its scientific meaning and factual basis.

==================================================
IMPORTANT
==================================================

Do NOT summarize the existing summary.

Do NOT substantially shorten it.

Develop the scientific synthesis in greater depth.

Aim for approximately 95–105% of the requested target.

Preferred range:

{int(target_words * 0.95)}
–
{int(target_words * 1.05)}
words.

==================================================
SOURCE RESTRICTION
==================================================

The original paper analyses are the ONLY scientific source
for this summary.

Do NOT introduce information from outside knowledge.

Do NOT invent:

- findings;
- numerical data;
- study populations;
- mechanisms;
- methods;
- publications;
- references;
- clinical implications;
- causal relationships.

Do not turn associations into causal conclusions.

Where evidence is limited or conflicting, preserve that
uncertainty.

==================================================
HOW TO EXPAND THE SUMMARY
==================================================

Where supported by the existing summary and paper analyses,
provide greater depth regarding:

- scientific background;
- research questions;
- major research themes;
- relationships between studies;
- similarities between findings;
- differences between findings;
- methodological differences;
- study populations and models;
- experimental approaches;
- important findings;
- interpretation of findings;
- conflicting evidence;
- limitations;
- uncertainties;
- scientific significance;
- remaining questions;
- future research directions.

Do not add repetition or generic filler.

Every additional paragraph should contribute meaningful
scientific information or synthesis.

==================================================
REFERENCE HANDLING
==================================================

Preserve all existing in-text citation numbers exactly.

Do NOT renumber citations.

Do NOT create new references.

Do NOT remove references.

The existing reference list is already correct.

Do NOT return a references field.

==================================================
OUTPUT
==================================================

Return ONLY valid JSON in exactly this structure:

{{
    "research_background": "...",
    "research_programme": "...",
    "major_findings": "...",
    "research_themes": [
        {{
            "theme": "...",
            "summary": "..."
        }}
    ],
    "integration_of_findings": "...",
    "scientific_significance": "...",
    "remaining_questions": "...",
    "future_directions": "..."
}}

Do not return any other fields.

==================================================
EXISTING SUMMARY
==================================================

{current_text}
"""

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    expanded = json.loads(
        response.output_text
    )

    # --------------------------------------------------
    # WORD COUNT
    # --------------------------------------------------

    expanded_parts = [
        expanded.get(
            "research_background",
            ""
        ),

        expanded.get(
            "research_programme",
            ""
        ),

        expanded.get(
            "major_findings",
            ""
        ),

        expanded.get(
            "integration_of_findings",
            ""
        ),

        expanded.get(
            "scientific_significance",
            ""
        ),

        expanded.get(
            "remaining_questions",
            ""
        ),

        expanded.get(
            "future_directions",
            ""
        )
    ]

    expanded_text = "\n\n".join(
        part
        for part in expanded_parts
        if isinstance(
            part,
            str
        ) and part.strip()
    )

    print(
        "SUMMARY EXPANSION OUTPUT WORD COUNT:",
        len(
            expanded_text.split()
        )
    )

    # --------------------------------------------------
    # UPDATE ONLY CONTENT FIELDS
    # --------------------------------------------------

    for key in [
        "research_background",
        "research_programme",
        "major_findings",
        "research_themes",
        "integration_of_findings",
        "scientific_significance",
        "remaining_questions",
        "future_directions"
    ]:

        if key in expanded:
            summary[key] = expanded[key]

    return summary


# --------------------------------------------------
# RESTRUCTURE RESEARCH SUMMARY
# --------------------------------------------------
def restructure_research_summary(
    summary,
    required_sections,
    target_words=None
):

    if not required_sections or not required_sections.strip():
        return summary

    section_lines = [
        line.strip()
        for line in required_sections.splitlines()
        if line.strip()
    ]

    if not section_lines:
        return summary

    formatted_sections = "\n".join(
        f"{index + 1}. {section}"
        for index, section in enumerate(
            section_lines
        )
    )

    # --------------------------------------------------
    # BUILD EXISTING SUMMARY TEXT
    # --------------------------------------------------

    content_parts = [
        summary.get(
            "research_background",
            ""
        ),

        summary.get(
            "research_programme",
            ""
        ),

        summary.get(
            "major_findings",
            ""
        ),

        summary.get(
            "research_themes",
            ""
        ),

        summary.get(
            "integration_of_findings",
            ""
        ),

        summary.get(
            "scientific_significance",
            ""
        ),

        summary.get(
            "remaining_questions",
            ""
        ),

        summary.get(
            "future_directions",
            ""
        )
    ]

    summary_text = "\n\n".join(
        str(part)
        for part in content_parts
        if part
    )

    print(
        "SUMMARY RESTRUCTURE INPUT WORD COUNT:",
        len(
            summary_text.split()
        )
    )

    # --------------------------------------------------
    # RESTRUCTURING PROMPT
    # --------------------------------------------------

    prompt = f"""
You are an experienced scientific editor.

Your task is to reorganize an existing scientific research
summary into the EXACT section structure requested by the
user.

The existing summary has already been generated and expanded
to satisfy the requested target length.

Your task is REORGANIZATION, NOT SUMMARIZATION.

==================================================
REQUIRED SECTIONS
==================================================

The user requires exactly these sections, in exactly
this order:

{formatted_sections}

==================================================
STRICT STRUCTURAL RULES
==================================================

1. Create exactly one output section for every requested
   section.

2. Use the section names EXACTLY as provided by the user.

3. Preserve the exact order.

4. Do NOT create any additional sections.

5. Do NOT omit any requested section.

6. Move the existing scientific content into the most
   appropriate requested section.

7. Preserve the scientific meaning of the existing summary.

8. Do NOT substantially shorten the existing summary.

9. Do NOT summarize the existing summary.

10. Preserve as much scientific detail as possible.

11. Preserve important findings, comparisons, methodological
    differences, limitations, uncertainties, interpretations,
    and scientific significance.

12. Preserve the important substantive content of the
    existing summary, but remove unnecessary repetition
    and overlapping statements when necessary to stay
    within the target word limit.

13. Keep the final output within approximately 95–105%
    of the requested target word count whenever possible.

14. Do not add generic filler merely to maintain length.

15. Do not invent scientific information.

16. Do not introduce information from outside the supplied
    paper analyses.

17. Preserve all existing in-text citation numbers exactly.

18. Do NOT renumber citations.

19. Do NOT create new references.

20. Do NOT remove citations.

21. The reference list must remain unchanged.

==================================================
TARGET LENGTH
==================================================

The existing summary has already been generated and expanded
to approximately the requested target length.

Target word count:
{target_words if target_words else "Not specified"}

The final reorganized summary MUST remain close to this
target.

Target word count:
{target_words if target_words else "Not specified"}

Maximum acceptable word count:
{int(target_words * 1.05) if target_words else "Not specified"}

The final output MUST NOT exceed the maximum acceptable word
count.

If the target is 4000 words, for example, the final output
must not exceed 4200 words.

If necessary, remove repetition and combine overlapping
content while preserving the important scientific information.

Do NOT add new scientific information.

Do NOT repeat the same finding or interpretation in multiple
sections merely because it could fit there.

Do NOT substantially expand the existing summary during
restructuring.

The purpose of this step is to reorganize and redistribute
the existing scientific content into the requested sections,
while preserving approximately the same total amount of
substantive content.

If the existing summary is already close to the target,
preserve its length rather than generating additional
content.

==================================================
OUTPUT FORMAT
==================================================

Return ONLY valid JSON.

Return exactly:

{{
    "sections": [
        {{
            "title": "First requested section",
            "content": "Complete substantive content."
        }},
        {{
            "title": "Second requested section",
            "content": "Complete substantive content."
        }}
    ]
}}

The "sections" array MUST contain exactly
{len(section_lines)} items.

The title of every item MUST exactly match the
corresponding requested section name.

The order MUST exactly match the requested order.

Do NOT put the section title inside the content.

Do NOT use Markdown headings.

Do NOT repeat the section title inside the content.

==================================================
EXISTING RESEARCH SUMMARY
==================================================

{summary_text}

==================================================
REQUESTED SECTION ORDER
==================================================

{formatted_sections}
"""

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    result = json.loads(
        response.output_text
    )

    custom_sections = result.get(
        "sections",
        []
    )

    # --------------------------------------------------
    # DIAGNOSTIC
    # --------------------------------------------------

    custom_word_count = sum(
        len(
            section.get(
                "content",
                ""
            ).split()
        )
        for section in custom_sections
        if isinstance(
            section,
            dict
        )
    )

    print(
        "SUMMARY RESTRUCTURE OUTPUT WORD COUNT:",
        custom_word_count
    )

    summary["custom_sections"] = (
        custom_sections
    )

    return summary

# --------------------------------------------------
# GRANT PROPOSAL GENERATION
# --------------------------------------------------
def generate_grant_proposal(
    hypothesis,
    source_text,
    proposal_length="concise",
    target_words=None,
    max_pages=None,
    required_sections=""
):
    
    # --------------------------------------------------
    # DERIVE APPROXIMATE WORD TARGET FROM PAGE TARGET
    # --------------------------------------------------

    target_words_from_pages = None

    if max_pages:
        target_words_from_pages = max_pages * 500
    
    prompt = f"""
    
You are an experienced scientific grant writer.

Your task is to transform the scientific text provided by
the user into a coherent, detailed, hypothesis-driven grant
proposal.

The proposal must respect the requested target length.
When a long proposal is requested, provide sufficient
scientific depth rather than producing a concise summary.

The requested length must be taken seriously. When the
user requests a long proposal, provide sufficient
scientific detail to approach the requested length rather
than producing a concise summary.

The user has explicitly provided the CENTRAL HYPOTHESIS.
The hypothesis is the conceptual foundation of the proposal.

==================================================
CENTRAL HYPOTHESIS
==================================================

{hypothesis}

==================================================
SOURCE TEXT
==================================================

{source_text}

==================================================
PROPOSAL LENGTH
==================================================

{proposal_length}

==================================================
GRANT CONTEXT
==================================================

Target words:
{target_words if target_words else "Not specified"}

Target pages:
{max_pages if max_pages else "Not specified"}

Approximate word target derived from page target:
{
    target_words_from_pages
    if target_words_from_pages
    else "Not specified"
}

Required sections:
{required_sections or "Not specified"}

==================================================
GRANT-SPECIFIC REQUIREMENTS
==================================================

If a maximum word count is specified, treat it as the
primary quantitative length target.

If a target page count is specified and no maximum word
count is specified, use approximately 500 words per
requested page as a planning target.

For example:

5 pages  ≈ 2,500 words
10 pages ≈ 5,000 words
15 pages ≈ 7,500 words
20 pages ≈ 10,000 words

Therefore, when the target is 10 pages, the main proposal
text should contain approximately 5,000 words.

The target page count refers to the main proposal text
and excludes the reference list.

The requested proposal length is a substantive requirement,
not merely a formatting suggestion.

Do NOT stop after producing a short summary of the source
material when a substantially longer proposal has been
requested.

If a target word count is available, generate a proposal
that is reasonably close to that target.

If a target page count is available, generate approximately
500 words per requested page unless a maximum word count
specifies a different target.

A proposal that is substantially shorter than the requested
target should be considered incomplete.

==================================================
HOW TO DEVELOP A LONGER PROPOSAL
==================================================

When a longer proposal is requested, use the scientific
information available in the SOURCE TEXT to develop the
proposal in greater scientific depth.

Where supported by the source material, expand:

- scientific background and current knowledge;
- the specific knowledge gap;
- rationale for the central hypothesis;
- rationale for each specific aim;
- experimental design;
- methodological approaches;
- study groups and comparisons;
- controls;
- measurements and endpoints;
- expected outcomes;
- alternative outcomes and their interpretation;
- potential limitations;
- alternative experimental approaches;
- integration between the specific aims;
- scientific significance;
- expected scientific contribution.

Use the available scientific information fully rather than
compressing it unnecessarily.

Do not simply summarize the SOURCE TEXT.

Develop the scientific reasoning and proposed research plan
in sufficient detail to approach the requested length.

Expansion must add scientifically meaningful detail.

Do NOT add repetition, generic filler, or unsupported
scientific claims merely to increase the word count.

==================================================
PROPOSED RESEARCH
==================================================

You may propose logical experiments, analyses, controls,
alternative approaches, or research questions when they
are necessary to develop a complete hypothesis-driven
research plan.

Such elements must be clearly presented as proposed work.

Proposed experiments must NOT be described as experiments
that have already been performed.

Expected results must NOT be presented as established
findings.

Do not invent:

- experimental results;
- numerical data;
- preliminary findings;
- publications;
- citations;
- unsupported biological mechanisms;
- observations.

If information is missing from the SOURCE TEXT, formulate
the corresponding element as a proposed research question,
experiment, analysis, or expected outcome rather than
presenting it as established knowledge.

==================================================
REQUIRED SECTIONS
==================================================

If required sections are specified, include all of them
in the proposal and preserve their requested order when
possible.

If no required sections are specified, use the standard
scientific grant structure requested below.

==================================================
SCIENTIFIC DETAIL
==================================================

Do not omit scientifically important information merely
to satisfy a length constraint.

When a longer proposal is requested, do NOT unnecessarily
condense scientifically relevant material.

The goal is to produce a scientifically substantive
proposal whose length is appropriate for the requested
target.

==================================================
SCIENTIFIC INTEGRITY RULES
==================================================

Use the SOURCE TEXT as the primary factual basis of the
proposal.

Do NOT invent:

- experimental results;
- numerical data;
- preliminary findings;
- publications;
- citations;
- biological mechanisms;
- observations;
- methods that are not supported by the source text.

You may reorganize, condense, clarify and improve the
scientific language.

You may propose logical experiments or approaches when
needed to formulate a hypothesis-driven research plan.

However, proposed experiments must be clearly presented
as proposed work and must NOT be described as experiments
that have already been performed.

Similarly, expected results must NOT be presented as
established findings.

Preserve uncertainty where the source text indicates
uncertainty.

Do not introduce scientific claims simply because they
sound plausible.

==================================================
HYPOTHESIS-DRIVEN STRUCTURE
==================================================

The proposal should establish a clear logical chain:

Scientific problem
        ↓
Current knowledge
        ↓
Knowledge gap
        ↓
Central hypothesis
        ↓
Specific aims
        ↓
Research strategy
        ↓
Expected outcomes
        ↓
Alternative outcomes
        ↓
Scientific significance

Every Specific Aim must contribute directly to testing
the central hypothesis.

The aims should be complementary rather than simply
repeating the same experiment.

==================================================
WRITING STYLE
==================================================

Write in professional scientific grant language.

The text should be:

- appropriately detailed for the requested length;
- precise;
- logically structured;
- hypothesis-driven;
- scientifically cautious;
- suitable as a basis for a competitive research proposal.

Avoid unnecessary general background.

Do not simply reproduce the source text.

Synthesize and reorganize it into a coherent proposal.

==================================================
RETURN FORMAT
==================================================

Return ONLY valid JSON in exactly this structure:

{{
    "title": "...",
    "background": "...",
    "knowledge_gap": "...",
    "central_hypothesis": "...",
    "specific_aims": [
        {{
            "aim": "Aim 1",
            "title": "...",
            "description": "..."
        }},
        {{
            "aim": "Aim 2",
            "title": "...",
            "description": "..."
        }},
        {{
            "aim": "Aim 3",
            "title": "...",
            "description": "..."
        }}
    ],
    "research_strategy": "...",
    "expected_outcomes": "...",
    "alternative_outcomes": "...",
    "significance": "...",
    "proposal_text": "...",
    "references": [
        "..."
    ]
}}

==================================================
IMPORTANT
==================================================

The number of Specific Aims does not have to be exactly
three if the source material supports fewer or more aims.

Each aim must have a clear relationship to the central
hypothesis.

The "proposal_text" should be a coherent continuous
proposal suitable for further editing by the researcher.

==================================================
REFERENCE HANDLING
==================================================

The supplied source text may contain references with
original numbering such as [29], [39], [40], [48], etc.

Use those references as the factual source material.

However, the generated proposal must use a NEW sequential
reference numbering system.

The final proposal references must be numbered:

[1]
[2]
[3]
[4]

etc.

The numbering must correspond exactly between the
in-text citations and the final reference list.

For example, if the proposal uses three sources:

Source reference:
[29] Author A...

Source reference:
[39] Author B...

Source reference:
[48] Author C...

the generated proposal should cite them as:

[1]
[2]
[3]

and the final References section should contain:

[1] Author A...
[2] Author B...
[3] Author C...

REFERENCE COVERAGE AND HANDLING
==================================================

The supplied source material may contain a substantial
bibliography. Use it as a broad evidence base for the
proposal.

REFERENCE SELECTION:

1. Carefully evaluate all supplied references before
   drafting the proposal.

2. Identify all publications that are scientifically
   relevant to the research question, hypothesis,
   rationale, mechanisms, experimental approaches,
   and proposed research aims.

3. Do not restrict the proposal to only a small number
   of references when additional relevant publications
   provide important supporting evidence.

4. Aim for broad and balanced coverage of the relevant
   literature.

5. Include both foundational studies and recent
   publications where appropriate.

6. Prefer primary experimental studies when supporting
   specific experimental findings, while using reviews
   for broader scientific context.

7. Distribute references throughout the proposal.
   Avoid relying repeatedly on the same few publications
   when other relevant sources are available.

8. Do not cite irrelevant publications merely to increase
   the reference count.

CITATION NUMBERING:

- Use a new sequential numbering system starting with [1].
- The numbering must correspond exactly between
  in-text citations and the final reference list.
- Use the same number whenever the same publication
  is cited again.
- Do not expose the original source reference numbers.
- Do not invent references or bibliographic information.

FINAL REFERENCE LIST:

Include every publication actually cited in the proposal.
Do not omit relevant publications that have been used
to support statements in the proposal.
Do not include publications that are never cited.

Before returning the proposal, verify that:
- every in-text citation has a corresponding reference;
- every listed reference is cited in the text;
- the reference numbering is sequential;
- the reference selection provides balanced coverage
  of the supplied relevant literature.

==================================================
SOURCE-BASED REASONING
==================================================

If the source text does not contain enough information
to support a particular statement, do not present that
statement as established knowledge.

When information is missing, formulate the corresponding
element as a proposed research question, experiment, or
expected outcome rather than inventing factual information.
"""

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    proposal = json.loads(
        response.output_text
    )
    
    print(
    "GENERATED PROPOSAL WORD COUNT:",
    len(
        proposal.get(
            "proposal_text",
            ""
        ).split()
    )
    )   

    proposal = normalize_grant_references(
        proposal
    )

    # --------------------------------------------------
    # DETERMINE EFFECTIVE TARGET WORD COUNT
    # --------------------------------------------------

    effective_target_words = None

    if target_words:
        effective_target_words = target_words

    elif max_pages:
        effective_target_words = max_pages * 600

    print(
        "EFFECTIVE GRANT PROPOSAL TARGET WORDS:",
        effective_target_words
    )

    # --------------------------------------------------
    # EXPAND TO REQUESTED LENGTH
    # --------------------------------------------------

    if effective_target_words:

        for expansion_pass in range(2):

            current_text = proposal.get(
                "proposal_text",
                ""
            )

            current_words = len(
                current_text.split()
            )

            print(
                f"GRANT PROPOSAL EXPANSION PASS "
                f"{expansion_pass + 1} "
                f"WORD COUNT:",
                current_words
            )

            if current_words >= effective_target_words * 0.95:
                break

            proposal = expand_grant_proposal(
                proposal,
                effective_target_words
            )

        # --------------------------------------------------
        # RESTRUCTURE CUSTOM SECTIONS
        # --------------------------------------------------

        if required_sections and required_sections.strip():

            proposal = restructure_grant_proposal(
                proposal,
                required_sections,
                effective_target_words
            )

        return proposal

# --------------------------------------------------
# EXPAND GRANT PROPOSAL TO TARGET LENGTH
# --------------------------------------------------
def expand_grant_proposal(
    proposal,
    target_words
):

    if not target_words:
        return proposal

    proposal_text = proposal.get(
        "proposal_text",
        ""
    )

    if not proposal_text.strip():
        return proposal

    current_words = len(
        proposal_text.split()
    )

    print(
        "EXPANSION INPUT WORD COUNT:",
        current_words
    )

    # Already sufficiently long
    if current_words >= target_words * 0.95:
        return proposal

    prompt = f"""
You are an experienced scientific grant writer.

You are revising an existing scientific grant proposal.

The proposal is currently approximately
{current_words} words long.

The requested target length is approximately
{target_words} words.

Your task is to EXPAND the existing proposal substantially
while preserving its scientific meaning and factual basis.

==================================================
IMPORTANT
==================================================

Do NOT summarize the proposal.

Do NOT shorten it.

Do NOT remove scientifically relevant information.

Expand the scientific reasoning and research plan in depth.

The goal is to produce approximately {target_words} words.

Aim for approximately 95–105% of the requested target.

Preferred range:

{int(target_words * 0.95)}
–
{int(target_words * 1.05)}
words.

The expanded proposal should remain coherent, logically
structured and hypothesis-driven.

==================================================
AREAS FOR SCIENTIFIC EXPANSION
==================================================

Where supported by the existing proposal and source material,
expand:

- scientific background;
- current knowledge;
- the knowledge gap;
- rationale for the central hypothesis;
- rationale for each specific aim;
- experimental design;
- methodological approaches;
- study groups and comparisons;
- controls;
- measurements and endpoints;
- expected outcomes;
- alternative outcomes;
- interpretation of alternative outcomes;
- potential limitations;
- alternative experimental approaches;
- integration between specific aims;
- scientific significance;
- expected scientific contribution.

Add scientific explanation and experimental detail rather
than generic background or repetition.

==================================================
SCIENTIFIC INTEGRITY
==================================================

Do NOT invent:

- experimental results;
- numerical results;
- preliminary findings;
- publications;
- citations;
- unsupported observations;
- established biological mechanisms not supported by
  the existing material.

Proposed experiments and analyses may be expanded where
they are logically necessary to test the hypothesis.

Clearly describe such elements as proposed work.

Do not present proposed work as completed experiments.

Do not introduce unsupported factual claims simply to
increase the word count.

==================================================
REFERENCE HANDLING
==================================================

The proposal has already undergone reference normalization
before this expansion step.

Therefore, the existing in-text citation numbering is final.

Preserve every existing in-text citation exactly as written.

For example, if the existing proposal contains:

[1]
[2]
[3]
[1,2]
[4-6]

keep those citation markers unchanged.

Do NOT renumber citations.

Do NOT create new citations.

Do NOT remove citations.

Do NOT create or modify the reference list.

The reference list from the original proposal must be
preserved unchanged outside this expansion step.

==================================================
OUTPUT
==================================================

Return ONLY valid JSON:

{{
    "proposal_text": "..."
}}

The proposal_text must contain the complete expanded
proposal.

Do not return any other JSON fields.

Do not return a reference list.

Do not modify citation numbering.

==================================================
EXISTING PROPOSAL
==================================================

{proposal_text}
"""

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    expanded = json.loads(
        response.output_text
    )

    expanded_text = expanded.get(
        "proposal_text",
        ""
    )

    print(
        "EXPANSION OUTPUT WORD COUNT:",
        len(
            expanded_text.split()
        )
    )

    if expanded_text.strip():

        proposal["proposal_text"] = (
            expanded_text
        )

    return proposal

# --------------------------------------------------
# RESTRUCTURE GRANT PROPOSAL
# --------------------------------------------------
def restructure_grant_proposal(
    proposal,
    required_sections,
    target_words=None
):

    if not required_sections or not required_sections.strip():
        return proposal

    section_lines = [
        line.strip()
        for line in required_sections.splitlines()
        if line.strip()
    ]

    if not section_lines:
        return proposal

    formatted_sections = "\n".join(
        f"{index + 1}. {section}"
        for index, section in enumerate(
            section_lines
        )
    )

    # ------------------------------------------
    # EXISTING PROPOSAL CONTENT
    # ------------------------------------------

    proposal_text = proposal.get(
        "proposal_text",
        ""
    )
    
    print(
        "RESTRUCTURE INPUT WORD COUNT:",
        len(proposal_text.split())
    )


    if not proposal_text.strip():

        specific_aims = proposal.get(
            "specific_aims",
            []
        )

        aims_text = ""

        if isinstance(
            specific_aims,
            list
        ):

            aim_parts = []

            for index, aim in enumerate(
                specific_aims
            ):

                if isinstance(
                    aim,
                    str
                ):
                    aim_parts.append(
                        f"Aim {index + 1}\n{aim}"
                    )

                elif isinstance(
                    aim,
                    dict
                ):

                    title = (
                        aim.get("title")
                        or aim.get("aim")
                        or f"Aim {index + 1}"
                    )

                    description = (
                        aim.get("description")
                        or aim.get("rationale")
                        or aim.get("text")
                        or ""
                    )

                    aim_parts.append(
                        f"{title}\n{description}"
                    )

            aims_text = "\n\n".join(
                aim_parts
            )

        proposal_text = "\n\n".join(
            part
            for part in [
                proposal.get(
                    "background",
                    ""
                ),
                proposal.get(
                    "knowledge_gap",
                    ""
                ),
                proposal.get(
                    "central_hypothesis",
                    ""
                ),
                aims_text,
                proposal.get(
                    "research_strategy",
                    ""
                ),
                proposal.get(
                    "expected_outcomes",
                    ""
                ),
                proposal.get(
                    "alternative_outcomes",
                    ""
                ),
                proposal.get(
                    "significance",
                    ""
                )
            ]
            if part
        )

    # ------------------------------------------
    # RESTRUCTURING PROMPT
    # ------------------------------------------

    prompt = f"""
You are a scientific grant editor.

Your task is to reorganize an existing grant proposal
into the EXACT section structure requested by the user.

==================================================
REQUIRED SECTIONS
==================================================

The user requires exactly these sections, in exactly
this order:

{formatted_sections}

==================================================
STRICT STRUCTURAL RULES
==================================================

1. Create exactly one output section for every requested
   section.

2. Use the section names EXACTLY as provided by the user.

3. Preserve the exact order.

4. Do NOT create any additional sections.

5. Do NOT omit any requested section.

6. Move the existing scientific content into the most
   appropriate requested section.

7. Preserve the central hypothesis and the scientific
   meaning of the original proposal.

8. Do not invent scientific information.

9. Do not duplicate substantive content unnecessarily.

10. IMPORTANT: The existing proposal has already been
    generated to satisfy the requested proposal length.

    Your task is REORGANIZATION, NOT SUMMARIZATION.

11. Preserve as much of the existing proposal's scientific
    detail, explanations, methodological information,
    rationale, expected outcomes, alternative interpretations,
    limitations, and significance as possible.

12. Do NOT substantially shorten the existing proposal.

13. Do NOT convert detailed scientific paragraphs into brief
    summaries merely to fit the requested section structure.

14. All substantive information from the existing proposal
    should be retained unless it is genuinely redundant.

15. If information could reasonably belong to more than one
    requested section, place it in the single most appropriate
    section rather than deleting it.

16. Preserve the important substantive content of the existing
    proposal, but remove unnecessary repetition and overlapping
    statements when necessary to remain within the requested
    target word count.

17. Do not add generic filler merely to increase length.

18. Return ONLY valid JSON.

==================================================
EXISTING GRANT PROPOSAL
==================================================

{proposal_text}

==================================================
TARGET LENGTH
==================================================

The existing proposal has already been generated and
expanded toward the requested target length.

Target word count:
{target_words if target_words else "Not specified"}

Maximum acceptable word count:
{int(target_words * 1.05) if target_words else "Not specified"}

The final reorganized proposal MUST remain close to the
requested target.

If a target word count is specified, the final output
should normally remain within approximately 95–105% of
that target.

For example, if the target is 4,000 words, the final
proposal should normally contain approximately
3,800–4,200 words.

Do NOT substantially expand the proposal during
restructuring.

Do NOT add new scientific information.

Do NOT repeat substantive information merely because it
could fit into more than one requested section.

If necessary, remove genuine repetition and combine
overlapping material while preserving the important
scientific content.

==================================================
CONTENT PRESERVATION
==================================================

The proposal has been generated toward the requested target
length specified by the user.

The target length is:

{target_words if target_words else "Not specified"} words.

That target has already been established by the previous
generation and expansion steps.

Therefore:

- preserve the full level of scientific detail;
- preserve detailed experimental descriptions;
- preserve methodological rationale;
- preserve controls and comparisons;
- preserve expected outcomes;
- preserve alternative outcomes and interpretation;
- preserve limitations and alternative approaches;
- preserve the scientific significance;
- preserve relevant explanations and transitions.

Do not summarize the proposal.

Do not substantially reduce its word count.

The purpose of this step is solely to reorganize the
existing content into the requested section structure.

==================================================
OUTPUT FORMAT
==================================================

Return exactly this JSON structure:

{{
    "sections": [
        {{
            "title": "First requested section",
            "content": "Substantive content for this section."
        }},
        {{
            "title": "Second requested section",
            "content": "Substantive content for this section."
        }}
    ]
}}

The "sections" array MUST contain exactly
{len(section_lines)} items.

The title of each item MUST exactly match one of
the requested section names.

The order MUST exactly match the user's requested order.

Do NOT put the section title inside the content.

Do NOT use Markdown headings.

Do NOT repeat the section title in the content.

==================================================
REQUESTED SECTION ORDER
==================================================

{formatted_sections}
"""

    client = get_openai_client()

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    result = json.loads(
        response.output_text
    )

    custom_sections = result.get(
        "sections",
        []
    )

    # --------------------------------------------------
    # DIAGNOSTIC: RESTRUCTURED WORD COUNT
    # --------------------------------------------------

    custom_word_count = sum(
        len(
            section.get(
                "content",
                ""
            ).split()
        )
        for section in custom_sections
        if isinstance(
            section,
            dict
        )
    )

    print(
        "RESTRUCTURE OUTPUT WORD COUNT:",
        custom_word_count
    )

    proposal["custom_sections"] = (
        custom_sections
    )

    return proposal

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
    papers,
    review_included_papers=None,
    review_excluded_papers=None,
    progress_callback=None
):

    review_included_papers = (
        review_included_papers or []
    )

    review_excluded_papers = (
        review_excluded_papers or []
    )

    def report_progress(
        stage,
        message,
        percent=None,
        current=None,
        total=None
    ):

        if progress_callback:

            progress_callback(
                stage=stage,
                message=message,
                percent=percent,
                current=current,
                total=total
            )

    print("\n")
    print("=" * 70)
    print("RE-ANALYZING EXISTING PAPERS")
    print("=" * 70)

    print(
        f"\nResearch question:\n{user_question}"
    )

    print(
        f"\nPapers received for re-analysis: "
        f"{len(papers)}"
    )

    # ----------------------------------------------
    # STEP 1: ANALYZE QUERY AGAIN
    # ----------------------------------------------
    report_progress(
    "query",
    "Analyzing research question for re-analysis",
    percent=5
)
    
    print("\nAnalysing research question...\n")

    query_analysis = analyze_query(
        user_question
    )

    display_query_analysis(
        query_analysis
    )

    # ----------------------------------------------
    # STEP 2: SEPARATE PAPERS BY SOURCE
    # ----------------------------------------------
    zotero_papers = []
    pubmed_papers = []

    for paper in papers:

        source = (
            paper.get(
                "source",
                ""
            )
            .lower()
            .strip()
        )

        if source == "zotero":

            zotero_papers.append(
                paper
            )

        elif source == "pubmed":

            pubmed_papers.append(
                paper
            )

        else:

            print(
                f"\n⚠ Unknown paper source: "
                f"{paper.get('source')}"
            )

            print(
                f"  Paper: "
                f"{paper.get('title')}"
            )


    report_progress(
    "preparation",
    "Preparing papers for re-analysis",
    percent=20
)

    print("\n")
    print("=" * 70)
    print("PAPER SOURCES")
    print("=" * 70)

    print(
        f"\nZotero papers: "
        f"{len(zotero_papers)}"
    )

    print(
        f"PubMed papers: "
        f"{len(pubmed_papers)}"
    )

    # ----------------------------------------------
    # STEP 3: PREPARE ZOTERO PAPERS
    # ----------------------------------------------
    prepared_zotero_papers = []

    report_progress(
    "preparation",
    "Preparing Zotero papers",
    percent=25
)

    if zotero_papers:

        print("\n")
        print("=" * 70)
        print("PREPARING ZOTERO PAPERS")
        print("=" * 70)

        for paper in zotero_papers:

            attachments = paper.get(
                "attachments",
                []
            )

            available_attachments = get_available_pdf_attachments(
                paper
            )

            if not available_attachments:

                print(
                    f"\n⚠ No readable attachment: "
                    f"{paper.get('title')}"
                )

                continue

            prepared_zotero_papers.append(
                {
                    "paper": paper,

                    "attachment":
                        available_attachments[0],

                    "score": len(
                        paper.get(
                            "found_by",
                            []
                        )
                    )
                }
            )

        prepared_zotero_papers.sort(
            key=lambda candidate:
                candidate["score"],
            reverse=True
        )

        print(
            f"\nSelected Zotero papers: "
            f"{len(prepared_zotero_papers)}"
        )

        display_selected_papers(
            prepared_zotero_papers
        )

    # ----------------------------------------------
    # STEP 4: PREPARE PUBMED PAPERS
    # ----------------------------------------------
    prepared_pubmed_papers = []

    report_progress(
    "preparation",
    "Preparing PubMed papers",
    percent=30
    )

    if pubmed_papers:

        print("\n")
        print("=" * 70)
        print("PREPARING PUBMED PAPERS")
        print("=" * 70)

        for paper in pubmed_papers:

            pmid = paper.get(
                "pmid"
            )

            if not pmid:

                print(
                    f"\n⚠ No PMID available: "
                    f"{paper.get('title')}"
                )

                continue

            prepared_pubmed_papers.append(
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

        prepared_pubmed_papers.sort(
            key=lambda candidate:
                candidate["score"],
            reverse=True
        )

        print(
            f"\nSelected PubMed papers: "
            f"{len(prepared_pubmed_papers)}"
        )

        display_selected_papers(
            prepared_pubmed_papers
        )

    # ----------------------------------------------
    # STEP 5A: EXTRACT ZOTERO EVIDENCE
    # ----------------------------------------------
    zotero_evidence = []

    report_progress(
    "evidence",
    "Extracting Zotero evidence",
    percent=45
)

    if prepared_zotero_papers:

        print("\n")
        print("=" * 70)
        print("EXTRACTING ZOTERO EVIDENCE")
        print("=" * 70)

        zotero_evidence = await extract_evidence(
            prepared_zotero_papers
        )
   
        
    # ----------------------------------------------
    # STEP 5B: EXTRACT PUBMED EVIDENCE
    # ----------------------------------------------
    pubmed_evidence = []

    report_progress(
    "evidence",
    "Extracting PubMed evidence",
    percent=60
)

    if prepared_pubmed_papers:

        print("\n")
        print("=" * 70)
        print("EXTRACTING PUBMED ABSTRACTS")
        print("=" * 70)

        pubmed_evidence = await asyncio.to_thread(
            extract_pubmed_evidence,
            prepared_pubmed_papers
        )

    # ----------------------------------------------
    # STEP 6: MERGE EVIDENCE
    # ----------------------------------------------
    evidence_package = (
        zotero_evidence
        +
        pubmed_evidence
    )

    print("\n")
    print("=" * 70)
    print("COMBINED EVIDENCE PACKAGE")
    print("=" * 70)

    print(
        f"\nZotero evidence: "
        f"{len(zotero_evidence)}"
    )

    print(
        f"PubMed evidence: "
        f"{len(pubmed_evidence)}"
    )

    print(
        f"Total evidence items: "
        f"{len(evidence_package)}"
    )

    # ----------------------------------------------
    # STEP 7: DISPLAY EVIDENCE SUMMARY
    # ----------------------------------------------
    display_evidence_summary(
        evidence_package
    )

    # ----------------------------------------------
    # SAFETY CHECK
    # ----------------------------------------------
    if not evidence_package:

        raise ValueError(
            "No evidence could be extracted "
            "from the selected papers."
        )

    # ----------------------------------------------
    # STEP 8: APPLY REVIEW SELECTION
    # ----------------------------------------------
    print("\n")
    print("=" * 70)
    print("APPLYING REVIEW SELECTION")
    print("=" * 70)

    # Papers with successfully extracted evidence are
    # automatically eligible for critical review.
    automatically_review_ids = {
        get_paper_id(evidence)
        for evidence in evidence_package
    }

    # Explicit manual selections
    manually_included_ids = set(
        review_included_papers
    )

    # Explicit manual exclusions
    manually_excluded_ids = set(
        review_excluded_papers
    )

    # ----------------------------------------------
    # EFFECTIVE REVIEW SET
    # ----------------------------------------------
    available_evidence_ids = {
        get_paper_id(evidence)
        for evidence in evidence_package
    }

    requested_review_ids = (
        automatically_review_ids
        | manually_included_ids
    ) - manually_excluded_ids


    # Only papers with available evidence can
    # actually participate in the critical review.
    final_review_ids = (
        requested_review_ids
        & available_evidence_ids
    )
        
    # ----------------------------------------------
    # FILTER EVIDENCE FOR CRITICAL REVIEW
    # ----------------------------------------------
    filtered_evidence_package = []

    for evidence in evidence_package:
        paper_id = get_paper_id(
            evidence
        )
        if paper_id not in final_review_ids:
            print(
                "\nExcluded from critical review:"
            )

            print(
                f"  {evidence.get('title')}"
            )

            continue
        
        filtered_evidence_package.append(
            evidence
        )   

    print(
        f"\nEvidence before review selection: "
        f"{len(evidence_package)}"
    )

    print(
        f"Automatically eligible for review: "
        f"{len(automatically_review_ids)}"
    )

    print(
        f"Manually added to review: "
        f"{len(manually_included_ids)}"
    )

    print(
        f"Manually removed from review: "
        f"{len(manually_excluded_ids)}"
    )

    print(
        f"Evidence used for critical review: "
        f"{len(filtered_evidence_package)}"
    )

    # ----------------------------------------------
    # STEP 9: CRITICAL REVIEW
    # ----------------------------------------------
    report_progress(
        "review",
        "Performing critical review",
        percent=80
    )

    print("\n")
    print("=" * 70)
    print("CRITICAL REVIEW IN PROGRESS")
    print("=" * 70)

    review = await asyncio.to_thread(
    review_evidence,
    user_question,
    query_analysis,
    filtered_evidence_package
    )

    display_review(
        review
    )

    # ----------------------------------------------
    # RETURN UPDATED RESULTS
    # ----------------------------------------------
    return {

        "query_analysis": query_analysis,
        
        "zotero_papers":
            zotero_papers,

        "pubmed_papers":
            pubmed_papers,

        "prepared_zotero_papers":
            prepared_zotero_papers,

        "prepared_pubmed_papers":
            prepared_pubmed_papers,

        "evidence_package":
            evidence_package,

        "review":
            review
    }


# --------------------------------------------------
# MAIN PROGRAM
# --------------------------------------------------
async def main(
    user_question,
    search_source="both",
    analysis_mode="evidence",
    query_limit=5,
    search_limit=20,
    max_total=100,
    job_id=None,
    progress_callback=None
):
    
    def report_progress(
        stage,
        message,
        percent=None,
        current=None,
        total=None
    ):

        if progress_callback:

            progress_callback(
                stage=stage,
                message=message,
                percent=percent,
                current=current,
                total=total
            )

    # ----------------------------------------------
    # VALIDATE SEARCH SOURCE
    # ----------------------------------------------
    search_source = (
        str(search_source)
        .lower()
        .strip()
    )

    valid_sources = {
        "zotero",
        "pubmed",
        "both"
    }

    if search_source not in valid_sources:

        raise ValueError(
            f"Invalid search source: "
            f"{search_source}"
        )

    # ----------------------------------------------
    # STEP 1: QUERY ANALYSIS
    # ----------------------------------------------
    report_progress(
        "query",
        "Analyzing research question",
        percent=5
    )
    
    print("\nAnalysing your question...\n")

    query_analysis = await asyncio.to_thread(
        analyze_query,
        user_question,
        query_limit
    )

    display_query_analysis(
        query_analysis
    )

    # ----------------------------------------------
    # INITIALIZE RESULTS
    # ----------------------------------------------
    zotero_papers = {}
    pubmed_papers = []

    prepared_zotero_papers = []
    prepared_pubmed_papers = []

    zotero_evidence = []
    pubmed_evidence = []

    # ----------------------------------------------
    # STEP 2A: SEARCH ZOTERO
    # ----------------------------------------------
    if search_source in [
        "zotero",
        "both"
    ]:
        
        zotero_status = check_zotero_connection()

        if not zotero_status["available"]:
            raise RuntimeError(
                zotero_status["error"]
            )

        
        report_progress(
            "search",
            "Searching Zotero",
            percent=20
        )


        def zotero_progress_callback(
            stage=None,
            message=None,
            percent=None,
            current=None,
            total=None,
            **kwargs
        ):

            # ------------------------------------------
            # CALCULATE OVERALL PROGRESS
            # ------------------------------------------
            if (
                current is not None
                and total
                and total > 0
            ):

                overall_percent = (
                    20
                    +
                    (current / total) * 5
                )

            else:

                overall_percent = 20

            # ------------------------------------------
            # SEND UPDATED PROGRESS
            # ------------------------------------------
            report_progress(
                "search",
                message or "Searching Zotero",
                percent=round(overall_percent),
                current=current,
                total=total
            )

    try:

        zotero_papers = await search_beaver(
            query_analysis["search_queries"],
            limit=search_limit,
            max_total=max_total,
            progress_callback=zotero_progress_callback
        )

    except Exception as error:

        raise RuntimeError(
            "Beaver MCP is unavailable or failed to initialize. "
            "Please make sure Zotero is running and the Beaver "
            "integration is enabled, then try again."
        ) from error            
        

        # ----------------------------------------------
        # ENRICH ZOTERO PAPERS WITH PUBMED METADATA
        # ----------------------------------------------
        report_progress(
            "search",
            "Matching Zotero papers with PubMed",
            percent=25
        )


        if isinstance(
            zotero_papers,
            dict
        ):

            total_papers = len(
                zotero_papers
            )

            if total_papers > 0:

                report_progress(
                    "search",
                    "Matching Zotero papers with PubMed",
                    percent=25,
                    current=0,
                    total=total_papers
                )


                for current, (
                    paper_id,
                    paper
                ) in enumerate(
                    list(zotero_papers.items()),
                    start=1
                ):
                    
                    
                    try:

                        zotero_papers[paper_id] = (
                            await asyncio.to_thread(
                                enrich_zotero_paper_from_pubmed,
                                paper
                            )
                        )

                    except Exception as error:

                        print(
                            f"⚠ PubMed enrichment failed for: "
                            f"{paper.get('title', 'Unknown paper')}"
                        )

                        print(
                            f"  {error}"
                        )

                    # ------------------------------------------
                    # UPDATE PROGRESS
                    # ------------------------------------------
                    enrichment_percent = (
                        25
                        +
                        (
                            current / total_papers
                        ) * 5
                    )

                    report_progress(
                        "search",
                        f"Matching Zotero papers with PubMed "
                        f"({current}/{total_papers})",
                        percent=round(
                            enrichment_percent
                        ),
                        current=current,
                        total=total_papers
                    )


        print(
            f"\nZotero papers found: "
            f"{len(zotero_papers)}"
        )

    # ----------------------------------------------
    # NORMALIZE ZOTERO PAPER METADATA
    # ----------------------------------------------
    if isinstance(zotero_papers, dict):
        
        zotero_papers = {
            paper_id: normalize_zotero_paper(paper)
            for paper_id, paper in zotero_papers.items()
        }


    print(
        f"\nZotero papers found: "
        f"{len(zotero_papers)}"
    )   

    # ----------------------------------------------
    # STEP 2B: SEARCH PUBMED
    # ----------------------------------------------
    if search_source in [
        "pubmed",
        "both"
    ]:

        report_progress(
            "search",
            "Searching PubMed",
            percent=30
        )


        def pubmed_progress_callback(
            stage=None,
            message=None,
            percent=None,
            current=None,
            total=None,
            **kwargs
        ):

            # ------------------------------------------
            # CALCULATE OVERALL PROGRESS
            # ------------------------------------------
            if (
                current is not None
                and total
                and total > 0
            ):

                overall_percent = (
                    30
                    +
                    (current / total) * 10
                )

            else:

                overall_percent = 30


            # ------------------------------------------
            # SEND UPDATED PROGRESS
            # ------------------------------------------
            report_progress(
                "search",
                message or "Searching PubMed",
                percent=round(
                    overall_percent
                ),
                current=current,
                total=total
            )


        pubmed_papers = await asyncio.to_thread(
            search_pubmed,
            query_analysis["search_queries"],
            search_limit,
            max_total,
            pubmed_progress_callback
        )

        print(
            f"\nPubMed papers found: "
            f"{len(pubmed_papers)}"
        )

    # ----------------------------------------------
    # STEP 3A: SELECT ZOTERO PAPERS
    # ----------------------------------------------
    report_progress(
        "selection",
        "Selecting relevant papers",
        percent=40
    )

    prepared_zotero_papers = []

    zotero_paper_list = (
        list(zotero_papers.values())
        if isinstance(zotero_papers, dict)
        else zotero_papers
    )

    if zotero_paper_list:

        print("\n")
        print("=" * 70)
        print("PREPARING ZOTERO PAPERS")
        print("=" * 70)

        for paper in zotero_paper_list:

            # ------------------------------------------
            # VALIDATE PAPER
            # ------------------------------------------
            if not isinstance(paper, dict):

                print(
                    f"\n⚠ Invalid Zotero paper entry skipped: "
                    f"{repr(paper)}"
                )

                continue

            # ------------------------------------------
            # GET ATTACHMENTS
            # ------------------------------------------
            attachments = paper.get(
                "attachments",
                []
            )

            if not attachments:

                print(
                    f"\n⚠ No attachments available: "
                    f"{paper.get('title')}"
                )

                continue

            # ------------------------------------------
            # FIND AVAILABLE ATTACHMENTS
            # ------------------------------------------
            available_attachments = get_available_pdf_attachments(
                paper
            )

            # ------------------------------------------
            # SKIP PAPERS WITHOUT READABLE ATTACHMENTS
            # ------------------------------------------
            if not available_attachments:

                print(
                    f"\n⚠ No readable attachment: "
                    f"{paper.get('title')}"
                )

                continue

            # ------------------------------------------
            # ADD PAPER FOR EVIDENCE EXTRACTION
            # ------------------------------------------
            prepared_zotero_papers.append(
                {
                    "paper": paper,
                    "attachment":
                        available_attachments[0],
                    "score": len(
                        paper.get(
                            "found_by",
                            []
                        )
                    )
                }
            )

        print(
            f"\nPrepared Zotero papers: "
            f"{len(prepared_zotero_papers)}"
        )

        display_selected_papers(
            prepared_zotero_papers
        )

    # ----------------------------------------------
    # STEP 3B: SELECT PUBMED PAPERS
    # ----------------------------------------------
    if pubmed_papers:

        print("\n")
        print("=" * 70)
        print("SELECTING PUBMED PAPERS")
        print("=" * 70)

        prepared_pubmed_papers = (
            select_best_papers(
                pubmed_papers
            )
        )

        display_selected_papers(
            prepared_pubmed_papers
        )

    # ----------------------------------------------
    # STEP 4A: EXTRACT ZOTERO EVIDENCE
    # ----------------------------------------------
    report_progress(
        "evidence",
        "Extracting scientific evidence",
        percent=55
    )

    if prepared_zotero_papers:

        print("\n")
        print("=" * 70)
        print("EXTRACTING ZOTERO EVIDENCE")
        print("=" * 70)

        zotero_evidence = await extract_evidence(
            prepared_zotero_papers
        )
        
    # ----------------------------------------------
    # STEP 4B: EXTRACT PUBMED EVIDENCE
    # ----------------------------------------------
    if prepared_pubmed_papers:

        print("\n")
        print("=" * 70)
        print("EXTRACTING PUBMED ABSTRACTS")
        print("=" * 70)

        pubmed_evidence = (
            extract_pubmed_evidence(
                prepared_pubmed_papers
            )
        )

    # ----------------------------------------------
    # STEP 5: MERGE EVIDENCE
    # ----------------------------------------------
    evidence_package = (
        zotero_evidence +
        pubmed_evidence
    )

    # ----------------------------------------------
    # STEP 5A: DISPLAY EVIDENCE SUMMARY
    # ----------------------------------------------
    display_evidence_summary(
        evidence_package
    )


    # ----------------------------------------------
    # STOP IF NO EVIDENCE WAS EXTRACTED
    # ----------------------------------------------
    if not evidence_package:

        print(
            "\n⚠ No evidence could be extracted "
            "from the selected papers."
        )

        return {
            "search_source": search_source,

            "zotero_papers":
                list(zotero_papers.values())
                if isinstance(zotero_papers, dict)
                else zotero_papers,

            "pubmed_papers":
                pubmed_papers,

            "prepared_zotero_papers":
                prepared_zotero_papers,

            "prepared_pubmed_papers":
                prepared_pubmed_papers,

            "evidence_package": [],            
            
            "review_paper_ids": [],

            "review_evidence_package": [],

            "review": None
        }

    # ----------------------------------------------
    # PAPERS USED FOR INITIAL CRITICAL REVIEW
    # ----------------------------------------------
    final_review_ids = {
        get_paper_id(evidence)
        for evidence in evidence_package
    }

    filtered_evidence_package = evidence_package.copy()

    print(
        f"\nEvidence available for critical review: "
        f"{len(filtered_evidence_package)}"
    )


    # --------------------------------------------------
    # DISPLAY LITERATURE SUMMARY
    # --------------------------------------------------

    def display_summary(summary):

        print("\n")
        print("=" * 70)
        print("LITERATURE SUMMARY")
        print("=" * 70)

        print("\nTOPIC OVERVIEW:")

        print(
            summary.get(
                "topic_overview",
                "Not available."
            )
        )

        print("\nMAIN FINDINGS:")

        for finding in summary.get(
            "main_findings",
            []
        ):

            print(
                f"- {finding}"
            )

        print("\nKEY THEMES:")

        for theme in summary.get(
            "key_themes",
            []
        ):

            print(
                f"- {theme}"
            )

        print("\nRESEARCH GAPS:")

        for gap in summary.get(
            "research_gaps",
            []
        ):

            print(
                f"- {gap}"
            )

        print("\nCONCLUSION:")

        print(
            summary.get(
                "conclusion",
                "Not available."
            )
        )

        print()


    # ----------------------------------------------
    # STEP 6: CRITICAL REVIEW
    # ----------------------------------------------
    report_progress(
        "review",
        "Performing critical review",
        percent=80
    )

    print("\n")
    print("=" * 70)
    print("CRITICAL REVIEW IN PROGRESS")
    print("=" * 70)

    
    if analysis_mode == "summary":

        report_progress(
            "review",
            "Generating literature summary",
            percent=80
        )

        print("\n")
        print("=" * 70)
        print("LITERATURE SUMMARY IN PROGRESS")
        print("=" * 70)

        # Number the papers first
        numbered_evidence_package = []

        for index, paper in enumerate(
            filtered_evidence_package,
            start=1
        ):

            paper_copy = paper.copy()

            paper_copy["reference_number"] = index

            numbered_evidence_package.append(
                paper_copy
            )


        # Give the numbered papers to the AI
        review = await asyncio.to_thread(
            summarize_papers,
            user_question,
            query_analysis,
            numbered_evidence_package
        )

        # ------------------------------------------
        # ADD REFERENCES TO RESULT
        # ------------------------------------------

        references = []

        for paper in numbered_evidence_package:

            references.append(
                {
                    "reference_number":
                        paper.get(
                            "reference_number"
                        ),

                    "title":
                        paper.get(
                            "title",
                            ""
                        ),

                    "authors":
                        paper.get(
                            "authors",
                            []
                        ),

                    "year":
                        paper.get(
                            "year",
                            ""
                        ),

                    "journal":
                        paper.get(
                            "journal",
                            ""
                        ),

                    "doi":
                        paper.get(
                            "doi",
                            ""
                        ),

                    "pmid":
                        paper.get(
                            "pmid",
                            ""
                        )
                }
            )

        review["references"] = references

    else:

        report_progress(
            "review",
            "Performing critical review",
            percent=80
        )

        print("\n")
        print("=" * 70)
        print("CRITICAL REVIEW IN PROGRESS")
        print("=" * 70)

        review = await asyncio.to_thread(
            review_evidence,
            user_question,
            query_analysis,
            filtered_evidence_package
        )

        display_review(
            review
        )
    
    # ----------------------------------------------
    # RETURN RESULTS
    # ----------------------------------------------
    return {
    
    "analysis_mode":
        analysis_mode,
    
    "search_source":
        search_source,

    "query_analysis":
        query_analysis,

    # ------------------------------------------
    # ALL IDENTIFIED PAPERS
    # ------------------------------------------
    "zotero_papers":
        list(zotero_papers.values())
        if isinstance(zotero_papers, dict)
        else zotero_papers,

    "pubmed_papers":
        pubmed_papers,

    # ------------------------------------------
    # PAPERS PREPARED FOR EVIDENCE EXTRACTION
    # ------------------------------------------
    "prepared_zotero_papers":
        prepared_zotero_papers,

    "prepared_pubmed_papers":
        prepared_pubmed_papers,

    # ------------------------------------------
    # SUCCESSFULLY EXTRACTED EVIDENCE
    # ------------------------------------------
    "evidence_package":
        evidence_package,

    # ------------------------------------------
    # PAPERS ACTUALLY USED FOR CRITICAL REVIEW
    # ------------------------------------------
    "review_paper_ids":
        list(final_review_ids),

    "review_paper_count":
        len(final_review_ids),

    "review_evidence_package":
        filtered_evidence_package,

    # ------------------------------------------
    # CRITICAL REVIEW RESULT
    # ------------------------------------------
    "review":
        review
}

if __name__ == "__main__":

    user_question = input(
        "\nEnter your scientific question:\n\n> "
    )

    print(
        "\nSelect literature source:"
    )

    print(
        "1 - Zotero only"
    )

    print(
        "2 - PubMed only"
    )

    print(
        "3 - Both Zotero and PubMed"
    )

    source_choice = input(
        "\nYour choice [3]: "
    ).strip()


    source_map = {
        "1": "zotero",
        "2": "pubmed",
        "3": "both",
        "": "both"
    }

    search_source = source_map.get(
        source_choice,
        "both"
    )

    asyncio.run(
        main(
            user_question,
            search_source=search_source,
            search_limit=40,
            max_total=100
        )
    )
