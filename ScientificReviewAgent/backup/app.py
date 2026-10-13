import streamlit as st
import asyncio

from integrated_research_agent_zotero_pubmed import main


# --------------------------------------------------
# CITATION FORMATTING
# --------------------------------------------------

def format_citation(paper):

    authors = paper.get(
        "authors",
        []
    )

    year = paper.get(
        "year",
        ""
    )

    title = paper.get(
        "title",
        "Unknown title"
    )

    journal = paper.get(
        "journal",
        ""
    )

    volume = paper.get(
        "volume",
        ""
    )

    issue = paper.get(
        "issue",
        ""
    )

    pages = paper.get(
        "pages",
        ""
    )

    doi = paper.get(
        "doi",
        ""
    )

    pmid = paper.get(
        "pmid",
        ""
    )


    # ----------------------------------------------
    # FORMAT AUTHORS
    # ----------------------------------------------

    if isinstance(authors, list):

        if len(authors) <= 3:

            authors_text = ", ".join(authors)

        else:

            authors_text = (
                ", ".join(authors[:3])
                + ", et al."
            )

    else:

        authors_text = str(authors)


    # ----------------------------------------------
    # BUILD CITATION
    # ----------------------------------------------

    citation_parts = []

    if authors_text:
        citation_parts.append(authors_text)

    if year:
        citation_parts.append(f"({year})")

    if title:
        citation_parts.append(title)

    citation = " ".join(citation_parts)


    # ----------------------------------------------
    # JOURNAL INFORMATION
    # ----------------------------------------------

    journal_info = ""

    if journal:

        journal_info = journal

        if volume:

            journal_info += f", {volume}"

            if issue:

                journal_info += f"({issue})"

        if pages:

            journal_info += f", {pages}"

        citation += f". *{journal_info}*"


    # ----------------------------------------------
    # DOI
    # ----------------------------------------------

    if doi:

        citation += f". DOI: {doi}"


    # ----------------------------------------------
    # PMID
    # ----------------------------------------------

    if pmid:

        citation += f". PMID: {pmid}"


    return citation


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Scientific Review Agent",
    page_icon="🔬",
    layout="wide"
)


# --------------------------------------------------
# HEADER
# --------------------------------------------------

st.title(
    "🔬 Scientific Research and Critical Review Agent"
)

st.write(
    """
Ask a scientific question and the system will search
your Zotero library and PubMed, extract relevant evidence,
and critically evaluate the available literature.
"""
)


# --------------------------------------------------
# RESEARCH QUESTION
# --------------------------------------------------

user_question = st.text_area(
    "Research question",
    placeholder=(
        "For example: Does chronic exposure to nanoplastics "
        "induce oxidative stress and DNA damage?"
    ),
    height=120
)


# --------------------------------------------------
# ANALYZE BUTTON
# --------------------------------------------------

if st.button(
    "🔬 Analyze Scientific Evidence",
    type="primary"
):

    if not user_question.strip():

        st.warning(
            "Please enter a scientific research question."
        )

    else:

        st.info(
            "Scientific evidence analysis started..."
        )

        try:

            results = asyncio.run(
                main(user_question)
            )

            st.success(
                "Analysis completed!"
            )

            review = results["review"]
            

            # --------------------------------------------------
            # CREATE PAPER LOOKUP
            # --------------------------------------------------

            evidence_lookup = {}

            for paper in results.get(
                "evidence_package",
                []
            ):

                title = paper.get(
                    "title",
                    ""
                )

                if title:

                    evidence_lookup[
                        title.strip().lower()
                    ] = paper


            # --------------------------------------------------
            # RESEARCH STATISTICS
            # --------------------------------------------------

            zotero_count = len(
                results.get(
                    "zotero_papers",
                    []
                )
            )

            pubmed_count = len(
                results.get(
                    "pubmed_papers",
                    []
                )
            )

            evidence_count = len(
                results.get(
                    "evidence_package",
                    []
                )
            )


            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Zotero papers",
                zotero_count
            )

            col2.metric(
                "PubMed papers",
                pubmed_count
            )

            col3.metric(
                "Evidence sources",
                evidence_count
            )


            # --------------------------------------------------
            # FINAL REVIEW
            # --------------------------------------------------

            st.header(
                "🔬 Critical Review"
            )


            # --------------------------------------------------
            # ANSWER SUMMARY
            # --------------------------------------------------

            st.subheader(
                "Answer Summary"
            )

            st.write(
                review.get(
                    "answer_summary",
                    "No summary available."
                )
            )


            # --------------------------------------------------
            # CONFIDENCE AND CONCLUSION
            # --------------------------------------------------

            col1, col2 = st.columns(
                [1, 3]
            )

            with col1:

                st.subheader(
                    "Overall Confidence"
                )

                confidence = review.get(
                    "overall_confidence",
                    "Not available"
                )

                st.info(
                    confidence.capitalize()
                )


            with col2:

                st.subheader(
                    "Conclusion"
                )

                st.success(
                    review.get(
                        "conclusion",
                        "No conclusion available."
                    )
                )

            # --------------------------------------------------
            # EVIDENCE ASSESSMENT
            # --------------------------------------------------

            st.subheader(
                "Evidence Assessment"
            )

            evidence_assessment = review.get(
                "evidence_assessment",
                []
            )

            for number, evidence in enumerate(
                evidence_assessment,
                start=1
            ):

                paper_title = evidence.get(
                    "paper",
                    f"Paper {number}"
                )

                relevance = evidence.get(
                    "relevance",
                    "unknown"
                )


                # ----------------------------------------------
                # FIND PAPER IN EVIDENCE PACKAGE
                # ----------------------------------------------

                paper_data = evidence_lookup.get(
                    paper_title.strip().lower()
                )


                # ----------------------------------------------
                # CREATE CITATION
                # ----------------------------------------------

                if paper_data:

                    citation = format_citation(
                        paper_data
                    )

                else:

                    citation = paper_title


                # ----------------------------------------------
                # DISPLAY PAPER
                # ----------------------------------------------

                with st.expander(
                    f"{number}. {paper_title} — Relevance: {relevance}"
                ):

                    st.markdown(
                        "### Citation"
                    )

                    st.markdown(
                        citation
                    )

                    st.divider()

                    st.markdown(
                        "### What this paper supports"
                    )

                    st.write(
                        evidence.get(
                            "supports",
                            "Not specified."
                        )
                    )

                    st.markdown(
                        "### What this paper does not support"
                    )

                    st.write(
                        evidence.get(
                            "does_not_support",
                            "Not specified."
                        )
                    )

                    st.markdown(
                        "### Limitations"
                    )

                    st.write(
                        evidence.get(
                            "limitations",
                            "Not specified."
                        )
                    )

                    st.markdown(
                        "### What this paper supports"
                    )

                    st.write(
                        evidence.get(
                            "supports",
                            "Not specified."
                        )
                    )

                    st.markdown(
                        "### What this paper does not support"
                    )

                    st.write(
                        evidence.get(
                            "does_not_support",
                            "Not specified."
                        )
                    )

                    st.markdown(
                        "### Limitations"
                    )

                    st.write(
                        evidence.get(
                            "limitations",
                            "Not specified."
                        )
                    )


            # --------------------------------------------------
            # ALTERNATIVE INTERPRETATIONS
            # --------------------------------------------------

            st.subheader(
                "Alternative Interpretations"
            )

            alternative_interpretations = review.get(
                "alternative_interpretations",
                []
            )

            if alternative_interpretations:

                for interpretation in alternative_interpretations:

                    st.markdown(
                        f"- {interpretation}"
                    )

            else:

                st.write(
                    "No alternative interpretations identified."
                )


            # --------------------------------------------------
            # EVIDENCE GAPS
            # --------------------------------------------------

            st.subheader(
                "Evidence Gaps"
            )

            evidence_gaps = review.get(
                "evidence_gaps",
                []
            )

            if evidence_gaps:

                for gap in evidence_gaps:

                    st.markdown(
                        f"- {gap}"
                    )

            else:

                st.write(
                    "No major evidence gaps identified."
                )

        except Exception as error:

            st.error(
                f"An error occurred: {error}"
            )