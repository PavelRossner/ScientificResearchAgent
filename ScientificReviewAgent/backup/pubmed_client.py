import requests


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PUBMED_BASE_URL = (
    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
)


# --------------------------------------------------
# PUBMED SEARCH
# --------------------------------------------------

def search_pubmed(query, limit=10):

    print("\nSearching PubMed...\n")

    # ----------------------------------------------
    # STEP 1: SEARCH PUBMED
    # ----------------------------------------------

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


    # ----------------------------------------------
    # NO RESULTS
    # ----------------------------------------------

    if not pmids:

        print(
            "No PubMed papers found."
        )

        return []


    print(
        f"Found {len(pmids)} papers."
    )


    # ----------------------------------------------
    # STEP 2: GET PAPER DETAILS
    # ----------------------------------------------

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

    summary_data = response.json()


    # ----------------------------------------------
    # BUILD RESULTS
    # ----------------------------------------------

    papers = []

    for pmid in pmids:

        paper = summary_data[
            "result"
        ][pmid]

        papers.append(
            {
                "source": "pubmed",
                "pmid": pmid,
                "title": paper.get(
                    "title",
                    ""
                ),
                "authors": [
                    author.get("name", "")
                    for author in paper.get(
                        "authors",
                        []
                    )
                ],
                "journal": paper.get(
                    "fulljournalname",
                    ""
                ),
                "year": paper.get(
                    "pubdate",
                    ""
                ),
                "doi": get_doi(
                    paper
                )
            }
        )

    return papers


# --------------------------------------------------
# GET DOI
# --------------------------------------------------

def get_doi(paper):

    for article_id in paper.get(
        "articleids",
        []
    ):

        if article_id.get(
            "idtype"
        ) == "doi":

            return article_id.get(
                "value"
            )

    return None


# --------------------------------------------------
# DISPLAY RESULTS
# --------------------------------------------------

def display_papers(papers):

    print("\n")
    print("=" * 70)
    print("PUBMED RESULTS")
    print("=" * 70)

    for number, paper in enumerate(
        papers,
        start=1
    ):

        print(
            f"\n{number}. {paper['title']}"
        )

        print(
            f"   PMID: {paper['pmid']}"
        )

        print(
            f"   Authors: "
            f"{', '.join(paper['authors'])}"
        )

        print(
            f"   Journal: "
            f"{paper['journal']}"
        )

        print(
            f"   Year: "
            f"{paper['year']}"
        )

        if paper["doi"]:

            print(
                f"   DOI: "
                f"{paper['doi']}"
            )


# --------------------------------------------------
# MAIN PROGRAM
# --------------------------------------------------

def main():

    query = input(
        "\nEnter a research topic:\n\n> "
    )

    papers = search_pubmed(
        query,
        limit=10
    )

    display_papers(
        papers
    )


if __name__ == "__main__":
    main()