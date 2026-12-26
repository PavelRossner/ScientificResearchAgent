import { useState, useEffect } from "react";
import { Document, Packer, Paragraph, HeadingLevel, TextRun, AlignmentType, ExternalHyperlink } from "docx";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import ScientificResearchAgentHelp from "./ScientificResearchAgentHelp";

// Shared typography for all DOCX exports so modules use the same base fonts and spacing.
const DOCX_SHARED_STYLES = {
    default: {
        document: {
            run: { font: "Arial", size: 22, color: "222222" },
            paragraph: { spacing: { after: 120, line: 276 } }
        }
    },
    paragraphStyles: [
        { id: "Title", name: "Title", basedOn: "Normal", next: "Normal", run: { font: "Arial", size: 32, bold: true, color: "17365D" }, paragraph: { spacing: { before: 0, after: 240 } } },
        { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", run: { font: "Arial", size: 28, bold: true, color: "17365D" }, paragraph: { spacing: { before: 300, after: 140 } } },
        { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", run: { font: "Arial", size: 24, bold: true, color: "1F4E79" }, paragraph: { spacing: { before: 240, after: 120 } } },
        { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", run: { font: "Arial", size: 22, bold: true, color: "1F4E79" }, paragraph: { spacing: { before: 180, after: 100 } } }
    ]
};

function normalizeTitle(title) {
    return (title || "")
        .toLowerCase()

        // Normalize common Greek letters
        .replace(/α/g, "alpha")
        .replace(/β/g, "beta")
        .replace(/γ/g, "gamma")

        // Normalize punctuation
        .replace(/[^\w\s]/g, "")

        // Normalize whitespace
        .replace(/\s+/g, " ")

        .trim();
}


function getPaperId(paper) {
    if (!paper) {
        return "";
    }

    // ------------------------------------------
    // ZOTERO
    // ------------------------------------------
    if (
        paper.source === "zotero" &&
        paper.item_id
    ) {
        return `zotero-${paper.item_id}`;
    }

    // ------------------------------------------
    // PUBMED
    // ------------------------------------------
    if (
        paper.source === "pubmed" &&
        paper.pmid
    ) {
        return `pubmed-${String(paper.pmid).trim()}`;
    }

    // ------------------------------------------
    // DOI FALLBACK
    // ------------------------------------------
    if (paper.doi) {
        return `doi-${String(paper.doi)
            .trim()
            .toLowerCase()
            .replace(/^https?:\/\/doi\.org\//, "")
            .replace(/^doi:\s*/i, "")
            }`;
    }

    // ------------------------------------------
    // TITLE FALLBACK
    // ------------------------------------------
    return `title-${normalizeTitle(paper.title)}`;
}


function getAllPapers(result) {
    const zoteroPapers =
        (result.zotero_papers || []).map(
            item => item.paper || item
        );

    const pubmedPapers =
        (result.pubmed_papers || []).map(
            item => item.paper || item
        );

    return [
        ...zoteroPapers,
        ...pubmedPapers
    ];
}


function getExcludedPaperDetails(
    result,
    excludedPapers,
    manuallyAddedPapers = []
) {

    if (!result) {
        return [];
    }

    const allPapers =
        getAllPapersIncludingManual(
            result,
            manuallyAddedPapers
        );

    return allPapers
        .filter(
            paper =>
                excludedPapers.includes(
                    getPaperId(paper)
                )
        )
        .map(
            paper => ({
                id: getPaperId(paper),
                title: paper.title || "Unknown title",
                citation: formatCitation(paper),
                source: paper.source || "",
                pmid: paper.pmid || "",
                doi: paper.doi || ""
            })
        );
}


function isPaperAutomaticallySelected(
    paper,
    result) {

    const selectedPapers = [

        ...(result?.prepared_zotero_papers || []),
        ...(result?.prepared_pubmed_papers || [])
    ];

    const paperId =
        getPaperId(
            paper
        );

    return selectedPapers.some(
        item => {

            const selectedPaper =
                item.paper || item;

            return (
                getPaperId(
                    selectedPaper
                ) === paperId
            );
        }
    );
}


function getPaperStatus(
    paper,
    result
) {
    if (!paper) {

        return {
            level: 0,
            text: "",
            className: ""
        };
    }

    const paperId =
        getPaperId(
            paper
        );

    const normalizedPaperTitle =
        normalizeTitle(
            paper.title
        );

    // ------------------------------------------
    // REFERENCED IN FINAL REVIEW
    // ------------------------------------------
    const reviewPapers =
        result.review?.evidence_assessment || [];

    const isReferencedInReview =
        reviewPapers.some(
            evidence =>
                normalizeTitle(
                    evidence.paper
                ) === normalizedPaperTitle
        );

    if (isReferencedInReview) {

        return {
            level: 4,
            text: "Referenced in review",
            className: "status-review"
        };
    }

    // ------------------------------------------
    // EVIDENCE EXTRACTED
    // ------------------------------------------
    const evidencePapers =
        result.evidence_package || [];

    const isEvidenceExtracted =
        evidencePapers.some(
            evidence => {

                const evidencePaperId =
                    getPaperId(evidence);

                return (
                    evidencePaperId === paperId
                    ||
                    normalizeTitle(
                        evidence.title
                    ) === normalizedPaperTitle
                );
            }
        );

    if (isEvidenceExtracted) {

        return {
            level: 3,
            text: "Evidence extracted",
            className: "status-evidence"
        };
    }

    // ------------------------------------------
    // SELECTED FOR EVIDENCE EXTRACTION
    // ------------------------------------------
    const selectedPapers = [

        ...(result.prepared_zotero_papers || []),
        ...(result.prepared_pubmed_papers || [])

    ];

    const isSelected =
        selectedPapers.some(
            item => {

                const selectedPaper =
                    item.paper || item;

                return (
                    getPaperId(
                        selectedPaper
                    ) === paperId
                    ||
                    normalizeTitle(
                        selectedPaper.title
                    ) === normalizedPaperTitle
                );
            }
        );

    if (isSelected) {

        return {
            level: 2,
            text: "Selected",
            className: "status-selected"
        };
    }

    // ------------------------------------------
    // FOUND
    // ------------------------------------------
    return {
        level: 1,
        text: "Found",
        className: "status-found"
    };
}


function formatJournalName(journal) {
    if (!journal) return "";

    const minorWords = new Set([
        "a",
        "an",
        "and",
        "as",
        "at",
        "by",
        "for",
        "in",
        "of",
        "on",
        "or",
        "the",
        "to",
        "with"
    ]);

    return journal
        .toLowerCase()
        .split(/\s+/)
        .map((word, index) => {
            if (
                index > 0 &&
                minorWords.has(word)
            ) {
                return word;
            }

            return word.charAt(0).toUpperCase() +
                word.slice(1);
        })
        .join(" ");
}


function formatCitation(paper) {

    if (!paper) {
        return "Citation information not available.";
    }

    // ------------------------------------------
    // NORMALIZE FIELDS FROM BOTH SOURCES
    // ------------------------------------------

    const authors = paper.authors || "";
    const year = paper.year || "";
    const title = paper.title || "Unknown title";

    // PubMed normally uses journal.
    // Zotero currently may use publication.
    const journal = formatJournalName(
        paper.journal ||
        paper.publication ||
        ""
    );

    const volume = paper.volume || "";
    const issue = paper.issue || "";
    const pages = paper.pages || "";
    const doi = paper.doi || "";
    const pmid = paper.pmid || "";

    // ------------------------------------------
    // BUILD IDENTICAL CITATION FORMAT
    // ------------------------------------------

    let citation = "";

    if (authors) {
        citation += authors;
    }

    if (year) {
        citation += ` (${year})`;
    }

    if (title) {
        citation += `. ${title}`;
    }

    if (journal) {
        citation += `. ${journal}`;
    }

    if (volume) {
        citation += `, ${volume}`;
    }

    if (issue) {
        citation += `(${issue})`;
    }

    if (pages) {
        citation += `, ${pages}`;
    }

    citation += ".";

    if (doi) {
        citation += ` DOI: ${doi}`;
    }

    if (pmid) {
        citation += ` PMID: ${pmid}`;
    }

    return citation;
}


//Creates clickable doi
function renderCitationWithLinks(citation) {

    if (!citation) {
        return null;
    }

    const doiRegex =
        /(10\.\d{4,9}\/[-._;()/:A-Z0-9]+)/gi;

    const parts =
        citation.split(doiRegex);

    return parts.map(
        (part, index) => {

            const isDoi =
                /^10\.\d{4,9}\/[-._;()/:A-Z0-9]+$/i.test(
                    part
                );

            if (isDoi) {

                // Remove punctuation that belongs to the
                // reference text rather than the DOI.
                const cleanDoi =
                    part.replace(/[.,;:]$/, "");

                return (
                    <span key={index}>

                        <a
                            href={`https://doi.org/${cleanDoi}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="doi-link"
                        >
                            {cleanDoi}
                        </a>

                        {part.length > cleanDoi.length
                            ? part.slice(cleanDoi.length)
                            : null}

                    </span>
                );
            }

            return (
                <span key={index}>
                    {part}
                </span>
            );
        }
    );
}


function sortPapers(
    papers,
    result,
    sortBy,
    manuallyAddedPapers = []
) {

    const papersCopy =
        [...papers];

    return papersCopy.sort(
        (a, b) => {

            const paperA =
                a.paper || a;

            const paperB =
                b.paper || b;


            // ------------------------------------------
            // MANUALLY ADDED
            // ------------------------------------------

            if (sortBy === "manual") {

                const paperAManual =
                    manuallyAddedPapers.some(
                        addedPaper =>
                            getPaperId(
                                addedPaper.paper || addedPaper
                            ) ===
                            getPaperId(paperA)
                    );

                const paperBManual =
                    manuallyAddedPapers.some(
                        addedPaper =>
                            getPaperId(
                                addedPaper.paper || addedPaper
                            ) ===
                            getPaperId(paperB)
                    );

                if (
                    paperAManual &&
                    !paperBManual
                ) {
                    return -1;
                }

                if (
                    !paperAManual &&
                    paperBManual
                ) {
                    return 1;
                }

                return 0;
            }


            // ------------------------------------------
            // EVIDENCE
            // ------------------------------------------
            if (sortBy === "evidence") {

                const statusA =
                    getPaperStatus(
                        paperA,
                        result,
                        manuallyAddedPapers
                    );

                const statusB =
                    getPaperStatus(
                        paperB,
                        result,
                        manuallyAddedPapers
                    );

                // --------------------------------------
                // PRIMARY SORT:
                // Evidence relevance
                // --------------------------------------
                const relevanceDifference =
                    statusB.level -
                    statusA.level;

                if (relevanceDifference !== 0) {

                    return relevanceDifference;

                }

                // --------------------------------------
                // SECONDARY SORT:
                // Publication year — oldest first
                // --------------------------------------
                const yearA =
                    Number(paperA.year) || 0;

                const yearB =
                    Number(paperB.year) || 0;

                const yearDifference =
                    yearA - yearB;

                if (yearDifference !== 0) {

                    return yearDifference;

                }

                // --------------------------------------
                // TERTIARY SORT:
                // Title — A to Z
                // --------------------------------------
                return (
                    paperA.title || ""
                ).localeCompare(
                    paperB.title || ""
                );
            }

            // ------------------------------------------
            // YEAR — NEWEST FIRST
            // ------------------------------------------
            if (sortBy === "year-desc") {

                return (
                    Number(paperB.year || 0) -
                    Number(paperA.year || 0)
                );
            }


            // ------------------------------------------
            // YEAR — OLDEST FIRST
            // ------------------------------------------
            if (sortBy === "year-asc") {

                return (
                    Number(paperA.year || 0) -
                    Number(paperB.year || 0)
                );
            }


            // ------------------------------------------
            // TITLE
            // ------------------------------------------
            if (sortBy === "title") {

                return (
                    paperA.title || ""
                ).localeCompare(
                    paperB.title || ""
                );
            }


            // ------------------------------------------
            // SEARCH RELEVANCE
            // ------------------------------------------
            if (sortBy === "search-relevance") {

                const scoreA =
                    paperA.found_by?.length || 0;

                const scoreB =
                    paperB.found_by?.length || 0;

                // --------------------------------------
                // PRIMARY SORT:
                // SEARCH RELEVANCE
                // --------------------------------------
                const relevanceDifference =
                    scoreB - scoreA;

                if (relevanceDifference !== 0) {

                    return relevanceDifference;

                }

                // --------------------------------------
                // SECONDARY SORT:
                // PUBLICATION YEAR — OLDEST FIRST
                // --------------------------------------
                const yearA =
                    Number(paperA.year) || 0;

                const yearB =
                    Number(paperB.year) || 0;

                const yearDifference =
                    yearA - yearB;

                if (yearDifference !== 0) {

                    return yearDifference;

                }

                // --------------------------------------
                // TERTIARY SORT:
                // TITLE — A TO Z
                // --------------------------------------
                return (
                    paperA.title || ""
                ).localeCompare(
                    paperB.title || ""
                );
            }

            return 0;
        }
    );
}


function getUniquePapers(papers) {
    const seen = new Set();

    return papers.filter(
        item => {

            const paper =
                item.paper || item;

            const paperId =
                getPaperId(paper);

            if (seen.has(paperId)) {
                return false;
            }

            seen.add(paperId);

            return true;
        }
    );
}


function getAllPapersIncludingManual(
    result,
    manuallyAddedPapers = []
) {
    const existingPapers =
        getAllPapers(result);

    const existingIds =
        new Set(
            existingPapers.map(
                paper => getPaperId(paper)
            )
        );

    const additionalPapers =
        manuallyAddedPapers.filter(
            paper =>
                !existingIds.has(
                    getPaperId(paper)
                )
        );

    return [
        ...existingPapers,
        ...additionalPapers
    ];
}


function normalizeDoi(doi) {
    return String(doi || "").trim().replace(/^https?:\/\/(dx\.)?doi\.org\//i, "").replace(/^doi:\s*/i, "");
}

function getWosReference(record, index) {
    const authors = Array.isArray(record?.authors) ? record.authors.join(", ") : (record?.authors || "");
    const parts = [];
    if (authors) parts.push(authors);
    if (record?.year) parts.push(`(${record.year})`);
    if (record?.title) parts.push(record.title);
    if (record?.journal) parts.push(record.journal);
    let citation = `${index + 1}. ${parts.join(". ") || "Bibliographic details unavailable"}`;
    if (record?.doi) citation += `. https://doi.org/${normalizeDoi(record.doi)}`;
    else if (record?.url) citation += `. ${record.url}`;
    return citation;
}

function linkifyWosCitations(markdown, records = []) {
    // Convert numeric source markers such as [1] or [1, 3] to links to the
    // corresponding reference entries. Do not rewrite existing Markdown links.
    return String(markdown || "").replace(/(?<!\!)\[(\d+(?:\s*,\s*\d+)*)\](?!\()/g, (match, numbers) => {
        const linked = numbers.split(",").map(value => {
            const n = Number(value.trim());
            if (!Number.isInteger(n) || n < 1 || n > records.length) return value.trim();
            return `[${n}](#wos-reference-${n})`;
        });
        return linked.join(", ");
    });
}

function getPdfBibliographicDetails(article) {
    const summary = String(article?.summary || article?.analysis || "");

    const field = (name) => {
        const match = summary.match(
            new RegExp(
                `^\\s*(?:[-*]\\s*)?(?:\\*\\*)?${name}(?:\\*\\*)?\\s*:\\s*(.+?)\\s*$`,
                "im"
            )
        );

        return match
            ? match[1].trim().replace(/^\*+|\*+$/g, "")
            : "";
    };

    const first = (...values) =>
        values
            .map(value => String(value || "").trim())
            .find(Boolean) || "";

    const authors = first(
        article?.authors,
        field("Authors"),
        field("Author")
    ).replace(/\s*;\s*/g, ", ");

    const yearText = first(
        article?.year,
        field("Year")
    );

    const year =
        yearText.match(/\b(?:19|20)\d{2}\b/)?.[0] || "";

    const title = first(
        article?.title,
        field("Title"),
        field("Article title")
    );

    const journal = first(
        article?.journal,
        field("Journal"),
        field("Source title")
    );

    const volume = first(
        article?.volume,
        field("Volume")
    );

    const issue = first(
        article?.issue,
        field("Issue")
    );

    const pages = first(
        article?.pages,
        field("Pages"),
        field("Page range")
    );

    let doi = first(
        article?.doi,
        field("DOI"),
        summary.match(/\b10\.\d{4,9}\/[\-._;()/:A-Z0-9]+/i)?.[0]
    );

    doi = doi
        .replace(/^https?:\/\/(?:dx\.)?doi\.org\//i, "")
        .replace(/^doi:\s*/i, "")
        .replace(/[\s.,;]+$/g, "");

    const rawUrl = first(
        article?.url,
        field("URL"),
        field("Link")
    );

    const url = doi
        ? `https://doi.org/${doi}`
        : (
            /^https?:\/\//i.test(rawUrl)
                ? rawUrl.replace(/[.,;]+$/, "")
                : ""
        );

    // Construct the reference from the available metadata.
    const parts = [];

    if (authors) parts.push(`${authors}.`);
    if (year) parts.push(`(${year}).`);
    if (title) parts.push(`${title}.`);

    let journalPart = journal ? `${journal}` : "";

    if (volume) {
        journalPart += journalPart ? `, ${volume}` : volume;
    }

    if (issue) {
        journalPart += `(${issue})`;
    }

    if (pages) {
        journalPart += journalPart ? `, ${pages}` : pages;
    }

    if (journalPart) {
        parts.push(`${journalPart}.`);
    }

    const explicit = String(article?.reference || "").trim();

    const reference = parts.length
        ? parts.join(" ")
        : explicit;

    return {
        authors,
        year,
        title,
        journal,
        volume,
        issue,
        pages,
        doi,
        url,
        reference
    };
}

function cleanPdfReferenceText(value) {
    return String(value || "")
        .replace(/\[\s*Page\s+\d+\s*\]/gi, "")
        .replace(/\s{2,}/g, " ")
        .replace(/\s+([,.;:])/g, "$1")
        .trim();
}

function getPdfReference(article, index) {
    const filename = String(
        article?.filename || article?.name || `Source PDF ${index + 1}`
    );

    const reference = cleanPdfReferenceText(article?.reference);
    const title = cleanPdfReferenceText(article?.title);
    const authors = cleanPdfReferenceText(article?.authors);
    const journal = cleanPdfReferenceText(article?.journal);
    const year = cleanPdfReferenceText(article?.year);
    const doi = String(article?.doi || "")
        .replace(/^https?:\/\/(?:dx\.)?doi\.org\//i, "")
        .trim();

    const parts = [];

    if (authors) parts.push(`${authors}.`);
    if (year) parts.push(`(${year}).`);
    if (title) parts.push(`${title}.`);
    if (journal) parts.push(`${journal}.`);

    const base = parts.length
        ? parts.join(" ")
        : reference || filename;

    return `${index + 1}. ${base}${doi ? ` https://doi.org/${doi}` : ""}`;
}

function linkifyPdfCitations(markdown, articles = []) {
    let text = String(markdown || "");
    const normalize = value => String(value || "").toLowerCase().replace(/[“”‘’\"']/g, "").replace(/[^a-z0-9]+/g, "");
    const indexed = articles.map((article, index) => ({
        filename: String(article?.filename || article?.name || "").trim(),
        normalized: normalize(article?.filename || article?.name || ""),
        index: index + 1
    })).filter(item => item.filename).sort((a, b) => b.filename.length - a.filename.length);

    // Link complete filename citations, including quoted filenames and page ranges.
    text = text.replace(/\[([^\]\n]*?\.pdf[^\]\n]*?)\]/gi, (whole, inner) => {
        const cleaned = String(inner).replace(/^[\s\"“”'‘’]+|[\s\"“”'‘’]+$/g, "");
        const normalizedCitation = normalize(cleaned);
        const item = indexed.find(candidate => normalizedCitation.includes(candidate.normalized));
        if (!item) return whole;
        return `[${cleaned.replace(/[\[\]]/g, "").trim()}](#pdf-reference-${item.index})`;
    });

    // Also support numeric source markers such as [1] and [1, 2].
    text = text.replace(/(?<![!])\[(\d+(?:\s*,\s*\d+)*)\](?!\()/g, (_match, numbers) =>
        numbers.split(",").map(value => {
            const n = Number(value.trim());
            return Number.isInteger(n) && n >= 1 && n <= articles.length
                ? `[${n}](#pdf-reference-${n})`
                : value.trim();
        }).join(", ")
    );
    return text;
}

function getWosReferenceUrl(record) {
    const doi = normalizeDoi(record?.doi);
    if (doi) return `https://doi.org/${doi}`;
    const url = String(record?.url || "").trim();
    return /^https?:\/\//i.test(url) ? url : "";
}

function App() {

    const [openAiApiKey, setOpenAiApiKey] = useState("");
    const [apiKeySaving, setApiKeySaving] = useState(false);
    const [apiKeyError, setApiKeyError] = useState("");
    const [showApiKeySettings, setShowApiKeySettings] = useState(false);
    const [apiKeySaved, setApiKeySaved] = useState(false);
    const [apiKeyStatusLoading, setApiKeyStatusLoading] = useState(true);
    const [apiKeyConfigured, setApiKeyConfigured] = useState(false);
    const [analysisMode, setAnalysisMode] = useState("evidence");
    const [question, setQuestion] = useState("");
    const [researchSummaryJobId, setResearchSummaryJobId] = useState(null);
    const [researchSummaryProgress, setResearchSummaryProgress] = useState(null);
    const [researchSummary, setResearchSummary] = useState(null);
    const [researchSummaryLoading, setResearchSummaryLoading] = useState(false);
    const [researchSummaryError, setResearchSummaryError] = useState("");
    const [researchTopic, setResearchTopic] = useState("");
    const [researchSummaryPurpose, setResearchSummaryPurpose] = useState("");
    const [researchSummaryTargetWords, setResearchSummaryTargetWords] = useState("");
    const [researchSummaryMaxPages, setResearchSummaryMaxPages] = useState("");
    const [researchSummaryRequiredSections, setResearchSummaryRequiredSections] = useState("");
    const [grantHypothesis, setGrantHypothesis] = useState("");
    const [grantSourceText, setGrantSourceText] = useState("");
    const [grantProposalLength, setGrantProposalLength] = useState("concise");
    const [grantProposal, setGrantProposal] = useState(null);
    const [grantProposalProgress, setGrantProposalProgress] = useState(null);
    const [grantLoading, setGrantLoading] = useState(false);
    const [grantError, setGrantError] = useState("");
    const [grantTargetWords, setGrantTargetWords] = useState("");
    const [grantMaxPages, setGrantMaxPages] = useState("");
    const [grantRequiredSections, setGrantRequiredSections] = useState("");
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState(null);
    const [activeTab, setActiveTab] = useState("overview");
    const [paperSort, setPaperSort] = useState("evidence");
    const [excludedPapers, setExcludedPapers] = useState([]);
    const [includedPapers, setIncludedPapers] = useState([]);
    const [manuallyAddedPapers, setManuallyAddedPapers] = useState([]);
    const [reviewIncludedPapers, setReviewIncludedPapers] = useState([]);
    const [reviewExcludedPapers, setReviewExcludedPapers] = useState([]);
    const [removedPaperIds, setRemovedPaperIds] = useState([]);
    const [showAddPaper, setShowAddPaper] = useState(false);
    const [paperSearchQuery, setPaperSearchQuery] = useState("");
    const [paperSearchResults, setPaperSearchResults] = useState([]);
    const [paperSearchLoading, setPaperSearchLoading] = useState(false);
    const [paperSearchError, setPaperSearchError] = useState("");
    const [searchSource, setSearchSource] = useState("both");
    const [queryLimit, setQueryLimit] = useState(5);
    const [papersPerQuery, setPapersPerQuery] = useState(20);
    const [maxTotalPapers, setMaxTotalPapers] = useState(100);
    const [analysisProgress, setAnalysisProgress] = useState(null);
    const [currentJobId, setCurrentJobId] = useState(null);
    const [currentAnalysisId, setCurrentAnalysisId] = useState(null);
    const [analysisType, setAnalysisType] = useState(null);
    const [analysisHistory, setAnalysisHistory] = useState([]);
    const [showFavoritesOnly, setShowFavoritesOnly] = useState(false);
    const [historyLoading, setHistoryLoading] = useState(false);
    const [showReanalysisConfirmation, setShowReanalysisConfirmation] = useState(false);
    const [historyExpanded, setHistoryExpanded] = useState(false);
    const [showScrollToTop, setShowScrollToTop] = useState(false);
    const [showHelp, setShowHelp] = useState(false);
    const [pdfReviewQuestion, setPdfReviewQuestion] = useState("");
    const [pdfReviewFiles, setPdfReviewFiles] = useState([]);
    const [pdfTargetWords, setPdfTargetWords] = useState("");
    const [pdfTargetPages, setPdfTargetPages] = useState("10");
    const [pdfRequiredSections, setPdfRequiredSections] = useState(`Scope and overview
    Thematic synthesis
    Comparison and consistency of findings
    Limitations and evidence gaps
    Conclusions`
    );
    const [pdfReviewLoading, setPdfReviewLoading] = useState(false);
    const [pdfReviewError, setPdfReviewError] = useState("");
    const [pdfReviewResult, setPdfReviewResult] = useState(null);
    const [pdfReviewProgress, setPdfReviewProgress] = useState(null);
    const [pdfReviewAbortController, setPdfReviewAbortController] = useState(null);
    const [wosQuestion, setWosQuestion] = useState("");
    const [wosExportFile, setWosExportFile] = useState(null);
    const [wosLoading, setWosLoading] = useState(false);
    const [wosError, setWosError] = useState("");
    const [wosResult, setWosResult] = useState(null);
    const [wosLoginUrl, setWosLoginUrl] = useState(() => {
        try { return localStorage.getItem("research-agent-wos-login-url") || ""; }
        catch { return ""; }
    });
    const [wosProgress, setWosProgress] = useState(0);
    const [wosProgressMessage, setWosProgressMessage] = useState("");


    useEffect(() => {
        loadAnalysisHistory();
    },
        []
    );


    useEffect(() => {
        if (
            manuallyAddedPapers.length === 0 &&
            paperSort === "manual"
        ) {

            setPaperSort("evidence");
        }
    }, [
        manuallyAddedPapers.length,
        paperSort
    ]);


    useEffect(() => {
        const handleScroll = () => {

            setShowScrollToTop(
                window.scrollY > 400
            );
        };

        window.addEventListener(
            "scroll",
            handleScroll
        );

        return () => {
            window.removeEventListener(
                "scroll",
                handleScroll
            );
        };
    }, []);


    useEffect(() => {
        let cancelled = false;
        let retryTimer = null;
        const checkApiKeyStatus = async () => {
            try {
                const response = await fetch(
                    "/api/Research/settings/openai-key"
                );

                const data = await response.json();

                // ------------------------------------------
                // FASTAPI IS STILL STARTING
                // ------------------------------------------
                if (response.status === 503) {
                    if (!cancelled) {

                        retryTimer = setTimeout(
                            checkApiKeyStatus,
                            1000
                        );
                    }
                    return;
                }

                // ------------------------------------------
                // OTHER HTTP ERROR
                // ------------------------------------------
                if (!response.ok) {
                    throw new Error(
                        data.detail ||
                        "Could not check API key status."
                    );
                }

                // ------------------------------------------
                // SUCCESS
                // ------------------------------------------
                if (!cancelled) {
                    setApiKeyConfigured(
                        Boolean(data.configured)
                    );

                    setApiKeyStatusLoading(
                        false
                    );
                }

            } catch (error) {
                if (!cancelled) {

                    console.error(
                        "API key status error:",
                        error
                    );

                    setApiKeyConfigured(false);
                    setApiKeyStatusLoading(false);
                }
            }
        };

        checkApiKeyStatus();

        // ------------------------------------------
        // CLEAN UP ON UNMOUNT
        // ------------------------------------------
        return () => {
            cancelled = true;

            if (retryTimer) {
                clearTimeout(retryTimer);
            }
        };

    }, []);


    async function saveOpenAiApiKey() {
        const apiKey =
            openAiApiKey.trim();

        if (!apiKey) {

            setApiKeyError(
                "Please enter an API key."
            );
            setApiKeySaved(false);
            return;
        }

        try {
            setApiKeySaving(true);
            setApiKeyError("");
            setApiKeySaved(false);

            const response = await fetch(
                "/api/Research/settings/openai-key",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify(
                        {
                            apikey: apiKey
                        }
                    )
                }
            );
            const data =
                await response.json();

            if (!response.ok) {

                throw new Error(
                    data.detail ||
                    "Could not save the API key."
                );
            }
            setApiKeySaved(true);
            setApiKeyConfigured(true);
            setOpenAiApiKey("");
            setTimeout(
                () => {
                    setShowApiKeySettings(false);
                    setApiKeySaved(false);
                },
                3000
            );
        }

        catch (error) {
            console.error(
                "API key save error:",
                error
            );

            setApiKeySaved(false);
            setApiKeyError(
                error.message ||
                "Could not connect to the application server."
            );
        }
        finally {
            setApiKeySaving(false);
        }
    }


    const papersForDisplay =
        result
            ? getUniquePapers([
                ...(result.pubmed_papers || []),
                ...manuallyAddedPapers
            ])
            : [];



    function clearCurrentAnalysis() {

        console.log(
            "Clearing current analysis."
        );

        setResult(
            null
        );

        setCurrentAnalysisId(
            null
        );

        setQuestion(
            ""
        );

        setManuallyAddedPapers(
            []
        );

        setRemovedPaperIds(
            []
        );

        setActiveTab(
            "overview"
        );
    }


    function getValidEvidenceAssessment(result) {

        if (!result) {
            return [];
        }

        const allPapers =
            getAllPapersIncludingManual(
                result
            );

        const evidenceAssessment =
            result.review?.evidence_assessment || [];

        return evidenceAssessment.filter(
            evidence =>
                allPapers.some(
                    paper =>
                        normalizeTitle(
                            evidence.paper
                        ) ===
                        normalizeTitle(
                            paper.title
                        )
                )
        );
    }


    async function searchPubMedForPaper() {
        const query =
            paperSearchQuery.trim();

        if (!query) {
            return;
        }

        setPaperSearchLoading(true);
        setPaperSearchError("");
        setPaperSearchResults([]);

        try {

            const response = await fetch(
                `/api/research/search-pubmed?query=${encodeURIComponent(query)}&limit=10`
            );

            const text =
                await response.text();

            console.log(
                "PubMed search response:",
                response.status,
                text
            );

            if (!response.ok) {

                throw new Error(
                    text ||
                    "PubMed search failed."
                );
            }

            const data =
                JSON.parse(text);

            setPaperSearchResults(
                data.results || []
            );

        } catch (error) {

            console.error(
                "PubMed search error:",
                error
            );

            setPaperSearchError(
                error.message ||
                "PubMed search failed."
            );

        } finally {

            setPaperSearchLoading(false);
        }
    }



    function isPaperExcluded(paper) {
        const paperId = getPaperId(paper);

        return excludedPapers.includes(paperId);
    }



    function togglePaperInclusion(paper) {
        const paperId =
            getPaperId(paper);

        setIncludedPapers(previous => {

            if (
                previous.includes(paperId)
            ) {

                return previous.filter(
                    id => id !== paperId
                );

            }
            return [
                ...previous,
                paperId
            ];
        });
    }


    async function togglePaperReanalysisRemoval(paper) {
        const paperId =
            getPaperId(
                paper
            );

        if (!paperId) {
            return;
        }

        const alreadyRemoved =
            removedPaperIds.includes(
                paperId
            );

        const updatedRemovedIds =
            alreadyRemoved
                ? removedPaperIds.filter(
                    id => id !== paperId
                )
                : [
                    ...removedPaperIds,
                    paperId
                ];

        // Update React state
        setRemovedPaperIds(
            updatedRemovedIds
        );

        // Save to database
        if (currentAnalysisId) {

            const response =
                await fetch(
                    `/api/Research/history/${currentAnalysisId}/removed-papers`,
                    {
                        method: "PUT",

                        headers: {
                            "Content-Type": "application/json"
                        },

                        body: JSON.stringify(
                            updatedRemovedIds
                        )
                    }
                );

            if (!response.ok) {

                console.error(
                    "Could not save removed paper IDs."
                );
            }
        }
    }


    async function addPaperToReanalysis(paper) {
        const normalizedPaper =
            normalizePaperForReanalysis(
                paper
            );

        const paperId =
            getPaperId(
                normalizedPaper
            );

        if (!paperId) {
            return;
        }

        const alreadyAdded =
            manuallyAddedPapers.some(
                existingPaper =>
                    getPaperId(
                        existingPaper
                    ) === paperId
            );

        if (alreadyAdded) {
            return;
        }

        const updatedPapers = [
            ...manuallyAddedPapers,
            normalizedPaper
        ];

        // Update React state
        setManuallyAddedPapers(
            updatedPapers
        );

        // Save to database
        if (currentAnalysisId) {

            const response =
                await fetch(
                    `/api/Research/history/${currentAnalysisId}/manual-papers`,
                    {
                        method: "PUT",

                        headers: {
                            "Content-Type": "application/json"
                        },

                        body: JSON.stringify(
                            updatedPapers
                        )
                    }
                );

            if (!response.ok) {

                console.error(
                    "Could not save manually added papers."
                );
            }
        }

        // Cancel previous removal
        setRemovedPaperIds(
            previous =>
                previous.filter(
                    id => id !== paperId
                )
        );

        // Cancel previous exclusion
        setExcludedPapers(
            previous =>
                previous.filter(
                    id => id !== paperId
                )
        );
    }


    function togglePaperReviewInclusion(paper) {
        const paperId =
            getPaperId(
                paper
            );

        setReviewIncludedPapers(
            previous => {

                if (
                    previous.includes(
                        paperId
                    )
                ) {

                    return previous.filter(
                        id => id !== paperId
                    );

                }

                return [
                    ...previous,
                    paperId
                ];

            }
        );

        // If the paper was explicitly excluded, remove it from that list
        setReviewExcludedPapers(
            previous =>
                previous.filter(
                    id => id !== paperId
                )
        );
    }


    function togglePaperReviewExclusion(paper) {
        const paperId =
            getPaperId(paper);

        setReviewExcludedPapers(
            previous => {
                if (
                    previous.includes(
                        paperId
                    )
                ) {
                    return previous.filter(
                        id => id !== paperId
                    );
                }

                return [
                    ...previous,
                    paperId
                ];
            }
        );

        // If the paper was manually included remove it from that list

        setReviewIncludedPapers(
            previous =>
                previous.filter(
                    id => id !== paperId
                )
        );
    }


    function getReanalysisSelectionSummary(result) {
        if (!result) {

            return {
                total: 0,
                automatic: 0,
                manual: 0,
                removed: 0
            };

        }

        const allPapers =
            getAllPapersIncludingManual(
                result
            );

        let automatic = 0;
        let manual = 0;

        allPapers.forEach(
            paper => {

                const paperId =
                    getPaperId(
                        paper
                    );

                const isRemoved =
                    removedPaperIds.includes(
                        paperId
                    );

                const isAutomaticallySelected =
                    isPaperAutomaticallySelected(
                        paper,
                        result
                    );

                const isManuallyAdded =
                    manuallyAddedPapers.some(
                        addedPaper =>
                            getPaperId(
                                addedPaper
                            ) === paperId
                    );

                // --------------------------------------
                // REMOVED PAPERS ARE NOT CURRENTLY
                // SELECTED FOR RE-ANALYSIS
                // --------------------------------------
                if (isRemoved) {
                    return;
                }

                // --------------------------------------
                // AUTOMATICALLY SELECTED
                // --------------------------------------
                if (isAutomaticallySelected) {

                    automatic++;

                    return;
                }

                // --------------------------------------
                // MANUALLY ADDED AND CURRENTLY INCLUDED
                // --------------------------------------
                if (isManuallyAdded) {

                    manual++;

                }
            }
        );

        // --------------------------------------
        // MANUALLY REMOVED
        // --------------------------------------
        const removed =
            removedPaperIds.length;

        return {

            total:
                automatic +
                manual,
            automatic,
            manual,
            removed
        };
    }


    async function analyzeResearch() {
        if (!question.trim()) {

            setError(
                "Please enter a scientific research question."
            );

            return;
        }

        setLoading(true);
        setError(null);

        // ------------------------------------------
        // RESET PREVIOUS ANALYSIS STATE
        // ------------------------------------------
        setResult(null);

        setExcludedPapers([]);
        setIncludedPapers([]);
        setManuallyAddedPapers([]);

        setRemovedPaperIds([]);

        setReviewIncludedPapers([]);
        setReviewExcludedPapers([]);

        setAnalysisProgress(null);
        setAnalysisType("analysis");

        try {

            // ------------------------------------------
            // START ANALYSIS
            // ------------------------------------------
            const response = await fetch(
                "/api/Research/analyze",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        question: question,
                        analysisMode: analysisMode,
                        searchSource: searchSource,
                        queryLimit: queryLimit,
                        papersPerQuery: papersPerQuery,
                        maxTotalPapers: maxTotalPapers
                    })
                }
            );

            if (!response.ok) {

                let errorPayload = null;

                try {
                    errorPayload = await response.json();
                }
                catch {
                    // Response was not valid JSON.
                }

                throw new Error(
                    getApiErrorMessage(
                        errorPayload,
                        `The analysis could not be started (HTTP ${response.status}). Please try again.`
                    )
                );
            }

            const startData =
                await response.json();

            console.log(
                "Analysis start response:",
                startData
            );

            const jobId =
                startData?.jobId;


            if (!jobId) {

                throw new Error(
                    "The analysis server did not return a job ID."
                );
            }

            setCurrentJobId(
                jobId
            );

            console.log(
                "Analysis job started:",
                jobId
            );

            // ------------------------------------------
            // POLL PROGRESS
            // ------------------------------------------
            while (true) {

                await new Promise(
                    resolve =>
                        setTimeout(
                            resolve,
                            1000
                        )
                );

                const progressResponse =
                    await fetch(
                        `/api/Research/progress/${jobId}`
                    );


                if (!progressResponse.ok) {

                    let errorPayload = null;

                    try {
                        errorPayload = await progressResponse.json();
                    }
                    catch {
                        // Response was not valid JSON.
                    }

                    throw new Error(
                        getApiErrorMessage(
                            errorPayload,
                            `Could not retrieve analysis progress (HTTP ${progressResponse.status}). Please try again.`
                        )
                    );
                }

                const progress =
                    await progressResponse.json();


                console.log(
                    "Analysis progress:",
                    progress
                );

                setAnalysisProgress(
                    progress
                );

                // --------------------------------------
                // ERROR
                // --------------------------------------
                if (progress.error) {

                    throw new Error(
                        progress.error
                    );
                }

                // --------------------------------------
                // COMPLETE
                // --------------------------------------
                if (
                    progress.completed
                ) {
                    if (!progress.result) {

                        throw new Error(
                            "Analysis completed but no result was returned."
                        );
                    }

                    // ----------------------------------
                    // UPDATE COMPLETE RESULT
                    // ----------------------------------
                    setResult(
                        progress.result
                    );

                    // ----------------------------------
                    // REFRESH ANALYSIS HISTORY
                    // ----------------------------------
                    await loadAnalysisHistory();

                    // ----------------------------------
                    // OPEN RESULTS / OVERVIEW
                    // ----------------------------------
                    setActiveTab(
                        "overview"
                    );

                    // ----------------------------------
                    // CLEAR CURRENT JOB
                    // ----------------------------------
                    setCurrentJobId(
                        null
                    );

                    // ----------------------------------
                    // SCROLL TO RESULTS
                    // ----------------------------------
                    setTimeout(() => {

                        document
                            .getElementById(
                                "research-results"
                            )
                            ?.scrollIntoView(
                                {
                                    behavior: "smooth",
                                    block: "start"
                                }
                            );

                    }, 300);

                    break;
                }
            }
        }

        catch (error) {
            console.error(error);

            setError(
                error.message ||
                "An error occurred while analyzing the research question."
            );
        }
        finally {
            setLoading(false);
        }
    }


    async function generateResearchSummary() {

        if (!researchTopic.trim()) {
            setError(
                "Please enter a research topic."
            );
            return;
        }

        if (!question.trim()) {
            setError(
                "Please enter the papers you want to include."
            );
            return;
        }

        setResearchSummaryLoading(true);
        setError(null);
        setResult(null);
        setResearchSummary(null);
        setResearchSummaryProgress({
            stage: "starting",
            message: "Starting research summary...",
            percent: 0,
            current: null,
            total: null,
            completed: false,
            error: null,
            cancelled: false
        });

        try {

            // ------------------------------------------
            // START RESEARCH SUMMARY
            // ------------------------------------------

            setResearchSummaryError("");

            const response = await fetch(
                "/api/Research/research-summary",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        researchTopic: researchTopic,
                        paperRequest: question,
                        purpose: researchSummaryPurpose || "",
                        maxWords: researchSummaryTargetWords
                            ? Number(researchSummaryTargetWords)
                            : null,
                        maxPages: researchSummaryMaxPages
                            ? Number(researchSummaryMaxPages)
                            : null,
                        requiredSections:
                            researchSummaryRequiredSections || ""
                    })
                }
            );

            if (!response.ok) {

                let errorPayload = null;

                try {
                    errorPayload = await response.json();
                }
                catch {
                    // Response was not valid JSON.
                }

                throw new Error(
                    getApiErrorMessage(
                        errorPayload,
                        `The research summary could not be started (HTTP ${response.status}). Please try again.`
                    )
                );
            }

            const startData =
                await response.json();

            console.log(
                "Research summary start response:",
                startData
            );

            const jobId =
                startData?.jobId;

            if (!jobId) {

                throw new Error(
                    "The research summary server did not return a job ID."
                );
            }

            setResearchSummaryJobId(
                jobId
            );

            console.log(
                "Research summary job started:",
                jobId
            );

            // ------------------------------------------
            // POLL PROGRESS
            // ------------------------------------------

            while (true) {

                await new Promise(
                    resolve =>
                        setTimeout(
                            resolve,
                            1000
                        )
                );

                const progressResponse =
                    await fetch(
                        `/api/Research/research-summary/progress/${jobId}`
                    );

                if (!progressResponse.ok) {

                    let errorPayload = null;

                    try {
                        errorPayload = await progressResponse.json();
                    }
                    catch {
                        // Response was not valid JSON.
                    }

                    throw new Error(
                        getApiErrorMessage(
                            errorPayload,
                            `Could not retrieve research summary progress (HTTP ${progressResponse.status}). Please try again.`
                        )
                    );
                }

                const progress =
                    await progressResponse.json();

                console.log(
                    "Research summary progress:",
                    progress
                );

                setResearchSummaryProgress(
                    progress
                );

                // --------------------------------------
                // ERROR
                // --------------------------------------

                if (progress.error) {

                    setResearchSummaryError(
                        progress.error
                    );

                    setError(
                        progress.error
                    );

                    break;
                }

                // --------------------------------------
                // COMPLETE
                // --------------------------------------

                if (progress.completed) {

                    if (!progress.result) {
                        throw new Error(
                            "Research summary completed but no result was returned."
                        );
                    }

                    // -------------------------------------------------
                    // DISPLAY RESULT
                    // -------------------------------------------------

                    setResearchSummary(
                        progress.result
                    );

                    setResearchSummaryJobId(
                        null
                    );

                    // -------------------------------------------------
                    // SAVE RESULT TO DATABASE
                    // -------------------------------------------------

                    try {

                        const saveResponse =
                            await fetch(
                                "/api/Research/research-summary/save",
                                {
                                    method: "POST",

                                    headers: {
                                        "Content-Type":
                                            "application/json"
                                    },

                                    body: JSON.stringify({
                                        title:
                                            progress.result
                                                ?.research_summary
                                                ?.title || "",

                                        researchTopic:
                                            researchTopic || "",

                                        paperRequest:
                                            question || "",

                                        purpose:
                                            researchSummaryPurpose || "",

                                        maxWords:
                                            researchSummaryTargetWords
                                                ? Number(
                                                    researchSummaryTargetWords
                                                )
                                                : null,

                                        maxPages:
                                            researchSummaryMaxPages
                                                ? Number(
                                                    researchSummaryMaxPages
                                                )
                                                : null,

                                        requiredSections:
                                            researchSummaryRequiredSections || "",

                                        summary:
                                            progress.result
                                    })
                                }
                            );

                        if (!saveResponse.ok) {

                            const saveError =
                                await saveResponse.text();

                            console.error(
                                "Research summary could not be saved:",
                                saveError
                            );

                        }
                        else {

                            const savedSummary =
                                await saveResponse.json();

                            console.log(
                                "Research summary saved:",
                                savedSummary
                            );
                        }

                    }
                    catch (saveError) {

                        // Saving failure should not
                        // prevent the generated
                        // summary from being displayed.

                        console.error(
                            "Error saving research summary:",
                            saveError
                        );
                    }

                    break;
                }
            }
        }

        catch (error) {

            console.error(
                "Research summary error:",
                error
            );

            const message =
                error.message ||
                "An error occurred while generating the research summary.";

            setResearchSummaryError(message);

            setError(message);
        }

        finally {

            setResearchSummaryLoading(
                false
            );
        }
    }


    function clearEvidenceAssessmentForm() {

        setQuestion("");
        setResult(null);
        setError(null);
    }


    function clearLiteratureSummaryForm() {

        setQuestion("");
        setResult(null);
        setError(null);
    }


    function clearScientificWritingForm() {

        setResearchTopic("");
        setQuestion("");
        setResearchSummaryPurpose("");
        setResearchSummaryTargetWords("");
        setResearchSummaryMaxPages("");
        setResearchSummaryRequiredSections("");
        setResearchSummary(null);
        setResearchSummaryProgress(null);
        setResearchSummaryJobId(null);
        setError(null);
    }


    function clearGrantProposalForm() {

        setGrantHypothesis("");
        setGrantSourceText("");
        setGrantFundingAgency("");
        setGrantProgramme("");
        setGrantTargetWords("");
        setGrantMaxPages("");
        setGrantRequiredSections("");
        setGrantProposalLength("concise");
        setGrantProposal(null);
        setError(null);
    }


    function clearCurrentModule() {

        if (analysisMode === "grant") {
            clearGrantProposalForm();
            return;
        }

        if (analysisMode === "writing") {
            clearScientificWritingForm();
            return;
        }

        // Evidence Assessment and Literature Summary
        setQuestion("");
        setResult(null);
        setError(null);
    }


    // ==========================================
    // GENERATE GRANT PROPOSAL
    // ==========================================
    async function generateGrantProposal() {

        if (!grantHypothesis.trim()) {
            setGrantError(
                "Please enter the central hypothesis."
            );
            return;
        }

        if (!grantSourceText.trim()) {
            setGrantError(
                "Please enter the source text."
            );
            return;
        }

        setGrantLoading(true);
        setGrantError("");
        setGrantProposal(null);

        // ------------------------------------------
        // INITIAL PROGRESS
        // ------------------------------------------

        setGrantProposalProgress({
            stage: "starting",
            message: "Starting grant writing support...",
            percent: 0,
            completed: false,
            error: null,
            cancelled: false
        });

        try {

            // ------------------------------------------
            // START GRANT PROPOSAL JOB
            // ------------------------------------------

            const response = await fetch(
                "/api/Research/grant-proposal",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        hypothesis:
                            grantHypothesis.trim(),

                        source_text:
                            grantSourceText.trim(),

                        proposal_length:
                            grantProposalLength,

                        target_words:
                            grantTargetWords.trim()
                                ? Number(grantTargetWords)
                                : null,

                        max_pages:
                            grantMaxPages.trim()
                                ? Number(grantMaxPages)
                                : null,

                        required_sections:
                            grantRequiredSections.trim()
                    })
                }
            );


            if (!response.ok) {

                let errorPayload = null;

                try {
                    errorPayload = await response.json();
                }
                catch {
                    // Response was not valid JSON.
                }

                throw new Error(
                    getApiErrorMessage(
                        errorPayload,
                        `Grant proposal generation could not be started (HTTP ${response.status}). Please try again.`
                    )
                );
            }
            const data =
                await response.json();

            if (!data.jobId) {

                throw new Error(
                    "The grant proposal service did not return a job ID."
                );
            }

            const jobId = data.jobId;

            // ------------------------------------------
            // POLL FOR PROGRESS
            // ------------------------------------------

            let completedProposal = null;

            while (true) {

                await new Promise(
                    resolve =>
                        setTimeout(resolve, 1000)
                );

                const progressResponse =
                    await fetch(
                        `/api/Research/grant-proposal/progress/${jobId}`
                    );


                if (!progressResponse.ok) {

                    let errorPayload = null;

                    try {
                        errorPayload = await progressResponse.json();
                    }
                    catch {
                        // Response was not valid JSON.
                    }

                    throw new Error(
                        getApiErrorMessage(
                            errorPayload,
                            `Could not retrieve grant proposal progress (HTTP ${progressResponse.status}). Please try again.`
                        )
                    );
                }

                const progress =
                    await progressResponse.json();

                // ------------------------------------------
                // UPDATE PROGRESS UI
                // ------------------------------------------

                setGrantProposalProgress({
                    stage:
                        progress.stage || "",

                    message:
                        progress.message ||
                        "Generating grant text...",

                    percent:
                        progress.percent ?? 0,

                    completed:
                        progress.completed || false,

                    error:
                        progress.error || null,

                    cancelled:
                        progress.cancelled || false
                });

                // ------------------------------------------
                // ERROR
                // ------------------------------------------

                if (progress.error) {

                    throw new Error(
                        progress.error
                    );
                }

                // ------------------------------------------
                // CANCELLED
                // ------------------------------------------

                if (progress.cancelled) {

                    throw new Error(
                        "Grant proposal generation was cancelled."
                    );
                }

                // ------------------------------------------
                // COMPLETED
                // ------------------------------------------

                if (progress.completed) {

                    completedProposal =
                        progress.result?.proposal;

                    if (!completedProposal) {

                        throw new Error(
                            "Grant proposal generation completed, but no proposal was returned."
                        );
                    }

                    break;
                }
            }

            // ------------------------------------------
            // DISPLAY RESULT
            // ------------------------------------------

            setGrantProposal(
                completedProposal
            );

            // ------------------------------------------
            // SAVE GRANT PROPOSAL
            // ------------------------------------------

            try {

                const saveResponse =
                    await fetch(
                        "/api/Research/grant-proposal/save",
                        {
                            method: "POST",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            body: JSON.stringify({

                                title:
                                    completedProposal?.title ||
                                    "Grant Writing Support",

                                hypothesis:
                                    grantHypothesis.trim(),

                                sourceText:
                                    grantSourceText.trim(),

                                proposalLength:
                                    grantProposalLength,

                                targetWords:
                                    grantTargetWords.trim()
                                        ? Number(grantTargetWords)
                                        : null,

                                maxPages:
                                    grantMaxPages.trim()
                                        ? Number(grantMaxPages)
                                        : null,

                                requiredSections:
                                    grantRequiredSections.trim(),

                                proposal:
                                    completedProposal
                            })
                        }
                    );

                if (!saveResponse.ok) {

                    const saveError =
                        await saveResponse.text();

                    console.error(
                        "Grant proposal could not be saved:",
                        saveError
                    );
                }
                else {

                    const savedProposal =
                        await saveResponse.json();

                    console.log(
                        "Grant proposal saved:",
                        savedProposal
                    );

                    await loadAnalysisHistory();
                }

            }
            catch (saveError) {

                console.error(
                    "Error saving grant proposal:",
                    saveError
                );
            }

            // ------------------------------------------
            // SCROLL TO GENERATED PROPOSAL
            // ------------------------------------------

            setTimeout(() => {

                document
                    .getElementById(
                        "grant-proposal-results"
                    )
                    ?.scrollIntoView({
                        behavior: "smooth",
                        block: "start"
                    });

            }, 200);

        }
        catch (error) {

            console.error(
                "Grant writing support generation error:",
                error
            );

            setGrantError(
                error.message ||
                "An error occurred while generating the grant text."
            );

            setGrantProposalProgress(
                previous => ({
                    ...(previous || {}),
                    completed: true,
                    error:
                        error.message ||
                        "Grant text generation failed."
                })
            );
        }
        finally {

            setGrantLoading(false);
        }
    }


    async function stopAnalysis() {
        if (!currentJobId) {
            return;
        }

        try {

            const response = await fetch(
                `/api/Research/cancel/${currentJobId}`,
                {
                    method: "POST"
                }
            );

            if (!response.ok) {

                throw new Error(
                    `Could not stop analysis: ${response.status}`
                );
            }

            console.log(
                "Analysis cancellation requested"
            );

        }
        catch (error) {

            console.error(
                "Stop analysis error:",
                error
            );

            setError(
                error.message ||
                "Could not stop the analysis."
            );
        }
    }


    function normalizeAuthors(authors) {
        if (!Array.isArray(authors)) {
            return [];
        }

        return authors
            .map((author) => {

                // Already a string
                if (typeof author === "string") {
                    return author;
                }

                // Object with name
                if (author?.name) {
                    return author.name;
                }

                // Zotero firstName + lastName
                if (
                    author?.firstName ||
                    author?.lastName
                ) {

                    return [
                        author.firstName,
                        author.lastName
                    ]
                        .filter(Boolean)
                        .join(" ");
                }

                // Alternative field names
                if (
                    author?.first_name ||
                    author?.last_name
                ) {

                    return [
                        author.first_name,
                        author.last_name
                    ]
                        .filter(Boolean)
                        .join(" ");
                }

                return null;
            })
            .filter(Boolean);
    }


    function normalizePaperForReanalysis(paper) {
        return {

            ...paper,

            title:
                paper.title
                    ? String(paper.title)
                    : "",
            authors:
                normalizeAuthors(
                    paper.authors
                ),
            year:
                paper.year != null
                    ? String(paper.year)
                    : "",
            journal:
                paper.journal != null
                    ? String(paper.journal)
                    : "",
            volume:
                paper.volume != null
                    ? String(paper.volume)
                    : "",
            issue:
                paper.issue != null
                    ? String(paper.issue)
                    : "",
            pages:
                paper.pages != null
                    ? String(paper.pages)
                    : "",
            doi:
                paper.doi != null
                    ? String(paper.doi)
                    : "",
            pmid:
                paper.pmid != null
                    ? String(paper.pmid)
                    : "",
            abstract:
                paper.abstract != null
                    ? String(paper.abstract)
                    : "",
            found_by:
                Array.isArray(paper.found_by)
                    ? paper.found_by.map(
                        item => String(item)
                    )
                    : [],
            source:
                paper.source
                    ? String(paper.source)
                    : ""
        };
    }


    function getReanalysisPaperCounts(result) {
        if (!result) {

            return {
                zotero: 0,
                pubmed: 0,
                total: 0
            };

        }

        const countPapers = (
            papers
        ) => {

            return (
                papers || []
            )
                .map(
                    item =>
                        item.paper || item
                )
                .filter(
                    paper => {

                        const paperId =
                            getPaperId(
                                paper
                            );

                        const automaticallySelected =
                            isPaperAutomaticallySelected(
                                paper,
                                result
                            );

                        const manuallyIncluded =
                            includedPapers.includes(
                                paperId
                            );

                        const excluded =
                            excludedPapers.includes(
                                paperId
                            );

                        const manuallyRemoved =
                            removedPaperIds.includes(
                                paperId
                            );

                        return (
                            (
                                automaticallySelected ||
                                manuallyIncluded
                            )
                            &&
                            !excluded
                            &&
                            !manuallyRemoved
                        );

                    }
                )
                .length;
        };


        // ------------------------------------------
        // ORIGINAL PAPERS
        // ------------------------------------------
        const zotero =
            countPapers(
                result.zotero_papers
            );


        const pubmed =
            countPapers(
                result.pubmed_papers
            );


        // ------------------------------------------
        // MANUALLY ADDED PAPERS
        // ------------------------------------------
        const manuallyAdded =
            manuallyAddedPapers
                .filter(
                    paper => {

                        const paperId =
                            getPaperId(
                                paper
                            );

                        const excluded =
                            excludedPapers.includes(
                                paperId
                            );

                        const manuallyRemoved =
                            removedPaperIds.includes(
                                paperId
                            );

                        return (
                            !excluded &&
                            !manuallyRemoved
                        );

                    }
                )
                .filter(
                    paper => {

                        // Avoid counting a paper that is already present in the original PubMed list

                        const paperId =
                            getPaperId(
                                paper
                            );

                        return !(
                            result.pubmed_papers || []
                        )
                            .some(
                                item =>
                                    getPaperId(
                                        item.paper || item
                                    ) === paperId
                            );
                    }
                )
                .length;

        const finalPubmed =
            pubmed +
            manuallyAdded;

        return {
            zotero,
            pubmed:
                finalPubmed,
            total:
                zotero +
                finalPubmed
        };
    }


    function getReviewSelectionSummary(result) {
        if (!result) {
            return {
                total: 0,
                automatic: 0,
                manual: 0,
                removed: 0
            };
        }

        const allPapers =
            getAllPapers(result);

        const manuallyIncludedIds =
            new Set(
                reviewIncludedPapers
            );

        const manuallyExcludedIds =
            new Set(
                reviewExcludedPapers
            );

        let automatic = 0;
        let removed = 0;

        // --------------------------------------
        // COUNT REMOVED PAPERS
        // --------------------------------------
        removed =
            reviewExcludedPapers.length;


        // --------------------------------------
        // COUNT AUTOMATICALLY USED PAPERS
        // --------------------------------------
        allPapers.forEach(
            paper => {

                const paperId =
                    getPaperId(paper);

                // User explicitly removed this paper
                if (
                    manuallyExcludedIds.has(
                        paperId
                    )
                ) {
                    return;
                }

                // User explicitly added this paper
                // It must not also be counted as automatic
                if (
                    manuallyIncludedIds.has(
                        paperId
                    )
                ) {
                    return;
                }

                const automaticallyUsed =
                    result.review?.evidence_assessment?.some(
                        evidence =>
                            normalizeTitle(
                                evidence.paper
                            ) ===
                            normalizeTitle(
                                paper.title
                            )
                    );

                if (automaticallyUsed) {
                    automatic++;
                }
            }
        );

        // --------------------------------------
        // MANUALLY INCLUDED
        // --------------------------------------
        const manual =
            reviewIncludedPapers.filter(
                paperId =>
                    !manuallyExcludedIds.has(
                        paperId
                    )
            ).length;

        return {

            total:
                automatic +
                manual,
            automatic,
            manual,
            removed
        };
    }


    async function reanalyzeEvidence() {
        if (!result) {
            return;
        }

        setLoading(true);
        setError(null);
        setAnalysisProgress(null);
        setAnalysisType("reanalysis");

        try {

            // ------------------------------------------
            // PREPARE PAPERS
            // ------------------------------------------

            const zoteroPapersForReanalysis =
                (result.zotero_papers || [])
                    .map(
                        item => item.paper || item
                    )
                    .filter(
                        paper => {

                            const paperId =
                                getPaperId(paper);

                            const automaticallySelected =
                                isPaperAutomaticallySelected(
                                    paper,
                                    result
                                );

                            const manuallyIncluded =
                                includedPapers.includes(
                                    paperId
                                );

                            const excluded =
                                excludedPapers.includes(
                                    paperId
                                );

                            const removed =
                                removedPaperIds.includes(
                                    paperId
                                );

                            // --------------------------------------
                            // REMOVAL ALWAYS OVERRIDES INCLUSION
                            // --------------------------------------

                            if (excluded || removed) {
                                return false;
                            }

                            return (
                                automaticallySelected ||
                                manuallyIncluded
                            );
                        }
                    )
                    .map(
                        normalizePaperForReanalysis
                    );

            const pubmedPapersForReanalysis =
                (result.pubmed_papers || [])
                    .map(
                        item => item.paper || item
                    )
                    .filter(
                        paper => {

                            const paperId =
                                getPaperId(paper);

                            const automaticallySelected =
                                isPaperAutomaticallySelected(
                                    paper,
                                    result
                                );

                            const manuallyIncluded =
                                includedPapers.includes(
                                    paperId
                                );

                            const excluded =
                                excludedPapers.includes(
                                    paperId
                                );

                            const removed =
                                removedPaperIds.includes(
                                    paperId
                                );

                            // --------------------------------------
                            // REMOVAL ALWAYS OVERRIDES INCLUSION
                            // --------------------------------------

                            if (excluded || removed) {
                                return false;
                            }

                            return (
                                automaticallySelected ||
                                manuallyIncluded
                            );
                        }
                    )
                    .map(
                        normalizePaperForReanalysis
                    );

            console.log(
                "Zotero papers for re-analysis:",
                zoteroPapersForReanalysis
            );

            console.log(
                "PubMed papers for re-analysis:",
                pubmedPapersForReanalysis
            );

            // ==========================================
            // MANUALLY ADDED PAPERS
            // ==========================================
            const manuallyAddedPapersForReanalysis =
                manuallyAddedPapers
                    .filter(
                        paper => {

                            const paperId =
                                getPaperId(paper);

                            const excluded =
                                excludedPapers.includes(
                                    paperId
                                );

                            const removed =
                                removedPaperIds.includes(
                                    paperId
                                );

                            return (
                                !excluded &&
                                !removed
                            );
                        }
                    )
                    .map(
                        paper => ({
                            ...normalizePaperForReanalysis(paper),
                            manually_added: true
                        })
                    );

            // ==========================================
            // COMBINE PUBMED PAPERS
            // ==========================================          
            const finalPubmedPapersForReanalysis = [
                ...manuallyAddedPapersForReanalysis,
                ...pubmedPapersForReanalysis
            ].filter(
                (paper, index, array) =>
                    index ===
                    array.findIndex(
                        other =>
                            getPaperId(other) ===
                            getPaperId(paper)
                    )
            );

            // ==========================================
            // ALL PAPERS INCLUDED IN THIS RE-ANALYSIS
            // ==========================================
            const allPapersForReanalysis = [
                ...zoteroPapersForReanalysis,
                ...finalPubmedPapersForReanalysis
            ];

            const reanalysisPaperIds =
                new Set(
                    allPapersForReanalysis.map(
                        paper =>
                            getPaperId(paper)
                    )
                );

            // ==========================================
            // CRITICAL REVIEW PAPERS MUST BE A SUBSET
            // OF THE RE-ANALYSIS PAPERS
            // ==========================================
            const validReviewIncludedPapers =
                reviewIncludedPapers.filter(
                    paperId =>
                        reanalysisPaperIds.has(
                            paperId
                        )
                );

            const validReviewExcludedPapers =
                reviewExcludedPapers.filter(
                    paperId =>
                        reanalysisPaperIds.has(
                            paperId
                        )
                );

            console.log(
                "Papers selected for re-analysis:",
                allPapersForReanalysis.length
            );

            console.log(
                "Papers selected for critical review:",
                validReviewIncludedPapers.length
            );

            // ------------------------------------------
            // START RE-ANALYSIS
            // ------------------------------------------
            const response = await fetch(
                "/api/Research/reanalyze",
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({

                        question: question,
                        zoteroPapers: zoteroPapersForReanalysis,
                        pubmedPapers: finalPubmedPapersForReanalysis,
                        excludedPapers: excludedPapers,
                        manuallyAddedPapers: manuallyAddedPapers.map(normalizePaperForReanalysis),
                        removedPaperIds: removedPaperIds,
                        reviewIncludedPapers: validReviewIncludedPapers,
                        reviewExcludedPapers: validReviewExcludedPapers
                    })
                }
            );

            if (!response.ok) {

                const errorText =
                    await response.text();

                console.error(
                    "Re-analysis backend error:",
                    errorText
                );

                throw new Error(
                    `Re-analysis failed: ${response.status} - ${errorText}`
                );
            }

            // ------------------------------------------
            // GET JOB ID
            // ------------------------------------------
            const startData =
                await response.json();

            const jobId =
                startData.jobId;

            const analysisId =
                startData.analysisId;

            if (!jobId) {

                throw new Error(
                    "The re-analysis server did not return a job ID."
                );
            }

            if (!analysisId) {

                throw new Error(
                    "The re-analysis server did not return an analysis ID."
                );
            }

            setCurrentAnalysisId(
                analysisId
            );

            setCurrentJobId(
                jobId
            );

            console.log(
                "Re-analysis job started:",
                jobId
            );

            // ------------------------------------------
            // POLL PROGRESS
            // ------------------------------------------
            while (true) {

                await new Promise(
                    resolve =>
                        setTimeout(
                            resolve,
                            1000
                        )
                );

                const progressResponse =
                    await fetch(
                        `/api/Research/progress/${jobId}`
                    );

                if (!progressResponse.ok) {

                    let errorPayload = null;

                    try {
                        errorPayload = await progressResponse.json();
                    }
                    catch {
                        // Response was not valid JSON.
                    }

                    throw new Error(
                        getApiErrorMessage(
                            errorPayload,
                            `Could not retrieve re-analysis progress (HTTP ${progressResponse.status}). Please try again.`
                        )
                    );
                }

                const progress =
                    await progressResponse.json();

                console.log(
                    "Re-analysis progress:",
                    progress
                );


                // Update progress display
                setAnalysisProgress(
                    progress
                );

                if (progress.cancelled) {

                    console.log(
                        "Analysis was cancelled."
                    );

                    setCurrentJobId(null);

                    setLoading(
                        false
                    );

                    break;
                }

                // --------------------------------------
                // ERROR
                // --------------------------------------
                if (progress.error) {

                    throw new Error(
                        progress.error
                    );
                }

                // --------------------------------------
                // COMPLETE
                // --------------------------------------
                if (progress.completed) {

                    if (!progress.result) {

                        throw new Error(
                            "Re-analysis completed but no result was returned."
                        );
                    }

                    console.log(
                        "Final re-analysis result:",
                        progress.result
                    );

                    // ----------------------------------
                    // UPDATE COMPLETE RESULT
                    // ----------------------------------
                    setResult(
                        progress.result
                    );

                    // ----------------------------------
                    // REFRESH ANALYSIS HISTORY
                    // ----------------------------------
                    await loadAnalysisHistory();

                    setCurrentJobId(null);

                    // ----------------------------------
                    // OPEN RESULTS / OVERVIEW
                    // ----------------------------------
                    setActiveTab("overview");

                    // ----------------------------------
                    // SCROLL TO RESULTS
                    // ----------------------------------
                    setTimeout(() => {
                        document
                            .getElementById("research-results")
                            ?.scrollIntoView({
                                behavior: "smooth",
                                block: "start"
                            });
                    }, 300);

                    break;
                }
            }
        }

        catch (error) {

            console.error(
                "Re-analysis error:",
                error
            );

            setError(
                error.message ||
                "An error occurred during re-analysis."
            );
        }

        finally {

            setLoading(false);
        }
    }


    // ==========================================
    // LOAD ANALYSIS HISTORY
    // ==========================================
    async function loadAnalysisHistory() {
        try {

            setHistoryLoading(true);

            const response =
                await fetch(
                    "/api/research/history"
                );

            if (!response.ok) {

                throw new Error(
                    "Could not load analysis history."
                );
            }

            const data =
                await response.json();

            setAnalysisHistory(
                data
            );

        }
        catch (error) {

            console.error(
                "Error loading analysis history:",
                error
            );
        }
        finally {

            setHistoryLoading(false);
        }
    }



    async function toggleFavorite(analysisId, currentValue) {
        try {
            const response = await fetch(
                `/api/Research/history/${analysisId}/favorite`,
                {
                    method: "PUT",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        isFavorite: !currentValue
                    })
                }
            );

            if (!response.ok) {
                throw new Error(
                    "Could not update favorite status."
                );
            }

            // Refresh history so the UI reflects the database
            await loadAnalysisHistory();

        } catch (error) {
            console.error(
                "Favorite update error:",
                error
            );
        }
    }



    async function loadAnalysis(
        analysis
    ) {

        try {

            // ==========================================
            // LOAD SCIENTIFIC WRITING
            // ==========================================
            if (
                analysis.recordType === "research-summary"
            ) {

                const response =
                    await fetch(
                        `/api/Research/research-summary/history/${analysis.id}`
                    );

                if (!response.ok) {

                    throw new Error(
                        "Could not load the research summary."
                    );
                }

                const loadedSummary =
                    await response.json();

                console.log(
                    "Loaded research summary:",
                    loadedSummary
                );

                setAnalysisMode(
                    "writing"
                );

                setResearchTopic(
                    loadedSummary.researchTopic || ""
                );

                setQuestion(
                    loadedSummary.paperRequest || ""
                );

                setResearchSummaryPurpose(
                    loadedSummary.purpose || ""
                );

                setResearchSummaryTargetWords(
                    loadedSummary.maxWords != null
                        ? String(loadedSummary.maxWords)
                        : ""
                );

                setResearchSummaryMaxPages(
                    loadedSummary.maxPages != null
                        ? String(loadedSummary.maxPages)
                        : ""
                );

                setResearchSummaryRequiredSections(
                    loadedSummary.requiredSections || ""
                );

                setResearchSummary(
                    loadedSummary.summary
                );

                setGrantProposal(null);

                setResult(null);

                setLoading(
                    false
                );

                setResearchSummaryLoading(
                    false
                );

                setResearchSummaryJobId(
                    null
                );

                setResearchSummaryProgress(
                    null
                );

                setCurrentAnalysisId(
                    null
                );

                setHistoryExpanded(
                    false
                );

                setTimeout(
                    () => {

                        document
                            .getElementById(
                                "research-results"
                            )
                            ?.scrollIntoView(
                                {
                                    behavior: "smooth",
                                    block: "start"
                                }
                            );
                    },
                    200
                );

                return;
            }

            // ==========================================
            // LOAD GRANT PROPOSAL
            // ==========================================
            if (
                analysis.recordType === "grant-proposal"
            ) {

                const response =
                    await fetch(
                        `/api/Research/grant-proposal/history/${analysis.id}`
                    );

                if (!response.ok) {

                    throw new Error(
                        "Could not load the grant proposal."
                    );
                }

                const loadedProposal =
                    await response.json();

                console.log(
                    "Loaded grant proposal:",
                    loadedProposal
                );

                // ------------------------------------------
                // SWITCH TO GRANT PROPOSAL
                // ------------------------------------------
                setAnalysisMode(
                    "grant"
                );

                // ------------------------------------------
                // RESTORE GRANT SETTINGS
                // ------------------------------------------
                setGrantHypothesis(
                    loadedProposal.hypothesis || ""
                );

                setGrantSourceText(
                    loadedProposal.sourceText || ""
                );

                setGrantProposalLength(
                    loadedProposal.proposalLength || ""
                );

                setGrantTargetWords(
                    loadedProposal.maxWords != null
                        ? String(loadedProposal.maxWords)
                        : ""
                );

                setGrantMaxPages(
                    loadedProposal.maxPages != null
                        ? String(loadedProposal.maxPages)
                        : ""
                );

                setGrantRequiredSections(
                    loadedProposal.requiredSections || ""
                );

                // ------------------------------------------
                // RESTORE GENERATED PROPOSAL
                // ------------------------------------------
                setGrantProposal(
                    loadedProposal.proposal
                );

                // ------------------------------------------
                // CLEAR OTHER ANALYSIS STATE
                // ------------------------------------------
                setResearchSummary(null);
                setResult(null);

                setLoading(
                    false
                );

                setGrantLoading(
                    false
                );

                setCurrentJobId(
                    null
                );

                setCurrentAnalysisId(
                    null
                );

                // ------------------------------------------
                // COLLAPSE HISTORY
                // ------------------------------------------
                setHistoryExpanded(
                    false
                );

                // ------------------------------------------
                // SCROLL TO GRANT PROPOSAL
                // ------------------------------------------
                setTimeout(
                    () => {

                        document
                            .getElementById(
                                "grant-proposal-results"
                            )
                            ?.scrollIntoView(
                                {
                                    behavior: "smooth",
                                    block: "start"
                                }
                            );
                    },
                    200
                );

                return;
            }

            // ==========================================
            // LOAD LOCAL PDF / WEB OF SCIENCE REVIEW
            // ==========================================
            if (["pdf-literature-review", "wos-literature-review"].includes(analysis.recordType)) {
                const response = await fetch(`/api/Research/history/${analysis.id}`);
                if (!response.ok) throw new Error("Could not load the literature review.");
                const loadedReview = await response.json();
                const storedQuestion = analysis.question || loadedReview.question || "";
                setQuestion(storedQuestion);
                setResult(null);
                setResearchSummary(null);
                setGrantProposal(null);
                setCurrentAnalysisId(analysis.id);
                setLoading(false);
                setCurrentJobId(null);
                if (analysis.recordType === "pdf-literature-review") {
                    setAnalysisMode("pdf");
                    setPdfReviewQuestion(storedQuestion);
                    setPdfReviewResult(loadedReview);
                    setWosResult(null);
                } else {
                    setAnalysisMode("wos");
                    setWosQuestion(storedQuestion);
                    setWosResult(loadedReview);
                    setPdfReviewResult(null);
                }
                setHistoryExpanded(false);
                return;
            }

            const response =
                await fetch(
                    `/api/Research/history/${analysis.id}`
                );

            if (!response.ok) {

                throw new Error(
                    "Could not load the analysis."
                );
            }

            const loadedResult =
                await response.json();

            setCurrentAnalysisId(
                analysis.id
            );

            console.log(
                "Loaded analysis:",
                loadedResult
            );

            setAnalysisMode(
                loadedResult.analysis_mode || "evidence"
            );

            setResearchSummary(
                null
            );

            setGrantProposal(
                null
            );

            // ------------------------------------------
            // RESTORE ANALYSIS RESULT
            // ------------------------------------------
            setResult(
                loadedResult
            );

            setManuallyAddedPapers(
                loadedResult.manually_added_papers || []
            );

            setRemovedPaperIds(
                loadedResult.removed_paper_ids || []
            );

            // ------------------------------------------
            // RESTORE RESEARCH QUESTION
            // ------------------------------------------
            setQuestion(
                analysis.question || ""
            );

            // ------------------------------------------
            // RESTORE SEARCH SOURCE
            // ------------------------------------------
            if (
                analysis.searchSource
            ) {

                setSearchSource(
                    analysis.searchSource
                );
            }

            // ------------------------------------------
            // RESTORE SEARCH SETTINGS
            // ------------------------------------------
            if (
                analysis.queryLimit !== null &&
                analysis.queryLimit !== undefined
            ) {

                setQueryLimit(
                    analysis.queryLimit
                );
            }

            if (
                analysis.papersPerQuery !== null &&
                analysis.papersPerQuery !== undefined
            ) {

                setPapersPerQuery(
                    analysis.papersPerQuery
                );
            }

            if (
                analysis.maxTotalPapers !== null &&
                analysis.maxTotalPapers !== undefined
            ) {

                setMaxTotalPapers(
                    analysis.maxTotalPapers
                );
            }

            // ------------------------------------------
            // CLEAR RUNNING ANALYSIS STATE
            // ------------------------------------------
            setLoading(
                false
            );

            setCurrentJobId(
                null
            );
            // ------------------------------------------
            // OPEN LOADED RESULTS
            // ------------------------------------------
            setActiveTab(
                "overview"
            );

            // ------------------------------------------
            // COLLAPSE ANALYSIS HISTORY
            // ------------------------------------------
            setHistoryExpanded(
                false
            );
            // ------------------------------------------
            // SCROLL TO LOADED RESULTS
            // ------------------------------------------
            setTimeout(
                () => {

                    document
                        .getElementById(
                            "research-results"
                        )
                        ?.scrollIntoView(
                            {
                                behavior: "smooth",
                                block: "start"
                            }
                        );
                },
                200
            );
        }

        catch (error) {

            console.error(
                "Error loading analysis:",
                error
            );

            alert(
                "Could not load the analysis."
            );
        }
    }


    async function deleteAnalysis(
        analysis
    ) {
        try {
            console.log(
                "Deleting analysis:",
                analysis.id
            );

            console.log(
                "Current analysis ID:",
                currentAnalysisId
            );

            let deleteUrl;

            if (
                analysis.recordType === "research-summary"
            ) {

                deleteUrl =
                    `/api/Research/research-summary/history/${analysis.id}`;
            }
            else if (
                analysis.recordType === "grant-proposal"
            ) {

                deleteUrl =
                    `/api/Research/grant-proposal/history/${analysis.id}`;
            }
            else {

                deleteUrl =
                    `/api/Research/history/${analysis.id}`;
            }

            const response =
                await fetch(
                    deleteUrl,
                    {
                        method: "DELETE"
                    }
                );

            if (!response.ok) {

                throw new Error(
                    "Could not delete the analysis."
                );
            }

            const remainingHistory =
                analysisHistory.filter(
                    item =>
                        String(item.id) !==
                        String(analysis.id)
                );

            // ------------------------------------------
            // UPDATE HISTORY IMMEDIATELY
            // ------------------------------------------
            setAnalysisHistory(
                remainingHistory
            );

            // ------------------------------------------
            // WAS THE CURRENTLY DISPLAYED ANALYSIS DELETED?
            // ------------------------------------------
            const deletedCurrentAnalysis =
                currentAnalysisId &&
                String(currentAnalysisId) ===
                String(analysis.id);

            console.log(
                "Deleted current analysis:",
                deletedCurrentAnalysis
            );

            // ------------------------------------------
            // CLEAR IF CURRENT ANALYSIS WAS DELETED
            // ------------------------------------------
            if (deletedCurrentAnalysis) {

                clearCurrentAnalysis();
            }

            // ------------------------------------------
            // IMPORTANT FALLBACK:
            // IF HISTORY IS NOW EMPTY, THERE SHOULD BE
            // NO SAVED ANALYSIS DISPLAYED
            // ------------------------------------------
            if (
                remainingHistory.length === 0
            ) {

                console.log(
                    "Analysis history is empty."
                );

                clearCurrentAnalysis();
            }

            // ------------------------------------------
            // OPTIONAL DATABASE REFRESH
            // ------------------------------------------
            await loadAnalysisHistory();

        }

        catch (error) {

            console.error(
                "Error deleting analysis:",
                error
            );

            alert(
                "Could not delete the analysis."
            );
        }
    }



    async function exitApplication() {
        try {
            await fetch(
                "/api/research/shutdown",
                {
                    method: "POST"
                }
            );

            window.close();
        }
        catch (error) {
            console.error(
                "Could not close application:",
                error
            );
        }
    }

    //Creates clickable references in text
    function renderTextWithCitations(text) {
        if (!text) {
            return null;
        }

        const parts = text.split(
            /(\[(?:\d+(?:\s*[-–—]\s*\d+)?)(?:\s*,\s*\d+(?:\s*[-–—]\s*\d+)?)*\])/
        );

        return parts.map((part, index) => {

            if (
                !part.startsWith("[") ||
                !part.endsWith("]")
            ) {
                return (
                    <span key={index}>
                        {part}
                    </span>
                );
            }

            const citationContent =
                part.slice(1, -1);

            const numbers =
                citationContent.match(/\d+/g);

            if (!numbers || numbers.length === 0) {
                return (
                    <span key={index}>
                        {part}
                    </span>
                );
            }

            return (
                <span key={index}>
                    [
                    {numbers.map(
                        (number, numberIndex) => (
                            <span key={number}>
                                {numberIndex > 0 && ","}

                                <a
                                    href={`#reference-${number}`}
                                    className="citation-link"
                                    onClick={(event) => {
                                        event.preventDefault();

                                        const reference =
                                            document.getElementById(
                                                `reference-${number}`
                                            );

                                        if (reference) {
                                            reference.scrollIntoView({
                                                behavior: "smooth",
                                                block: "start"
                                            });
                                        }
                                    }}
                                    title={
                                        `Go to reference ${number}`
                                    }
                                >
                                    {number}
                                </a>
                            </span>
                        )
                    )}
                    ]
                </span>
            );
        });
    }


    function renderResearchSummaryResult() {
        const summary = researchSummary?.research_summary;

        if (!summary) {
            return null;
        }

        return (
            <div className="research-summary-result">
                <div className="result-header">
                    <div
                        className="research-summary-title-row"
                        style={{
                            display: "flex",
                            flexDirection: "column",
                            alignItems: "flex-start",
                            gap: "10px"
                        }}
                    >

                        <h2 style={{ margin: 0 }}>
                            {summary.title ||
                                "Scientific Research Summary"}
                        </h2>

                        <button
                            type="button"
                            className="app-button app-button-export"
                            onClick={exportResearchSummaryDocx}
                            style={{
                                width: "fit-content",
                                minWidth: "auto",
                                padding: "6px 12px",
                                fontSize: "12px",
                                lineHeight: "1.3"
                            }}
                        >
                            Export to DOCX
                        </button>

                    </div>
                </div>

                {researchSummaryRequiredSections?.trim() ? (

                    <div className="summary-custom-sections">

                        {Array.isArray(summary.custom_sections) &&
                            summary.custom_sections.map(
                                (section, index) => (

                                    <section
                                        key={index}
                                        className="summary-custom-section"
                                    >

                                        <h2>
                                            {section.title}
                                        </h2>

                                        {section.content
                                            ?.split(/\n\s*\n/)
                                            .map(
                                                (
                                                    paragraph,
                                                    paragraphIndex
                                                ) => {

                                                    const text =
                                                        paragraph.trim();

                                                    if (!text) {
                                                        return null;
                                                    }

                                                    return (
                                                        <p
                                                            key={
                                                                paragraphIndex
                                                            }
                                                        >
                                                            {renderTextWithCitations(text)}
                                                        </p>
                                                    );
                                                }
                                            )}

                                    </section>
                                )
                            )}

                    </div>

                ) : (

                    <>
                        {summary.research_background && (
                            <section>
                                <h2>Research Background</h2>
                                <p>
                                    {renderTextWithCitations(
                                        summary.research_background
                                    )}
                                </p>
                            </section>
                        )}

                        {summary.research_programme && (
                            <section>
                                <h2>Research Programme</h2>
                                <p>
                                    {renderTextWithCitations(
                                        summary.research_programme
                                    )}
                                </p>
                            </section>
                        )}

                        {summary.major_findings && (
                            <section>
                                <h2>Major Findings</h2>
                                <p>
                                    {renderTextWithCitations(
                                        summary.major_findings
                                    )}
                                </p>
                            </section>
                        )}

                        {Array.isArray(summary.research_themes) &&
                            summary.research_themes.length > 0 && (
                                <section className="review-section">
                                    <h2>Research Themes</h2>

                                    {summary.research_themes.map(
                                        (theme, index) => (
                                            <div
                                                key={index}
                                                className="research-theme"
                                            >
                                                <h3>
                                                    {theme.theme}
                                                </h3>

                                                <p>
                                                    {renderTextWithCitations(
                                                        theme.summary
                                                    )}
                                                </p>
                                            </div>
                                        )
                                    )}
                                </section>
                            )}

                        {summary.integration_of_findings && (
                            <section className="review-section">
                                <h2>Integration of Findings</h2>

                                <p>
                                    {renderTextWithCitations(
                                        summary.integration_of_findings
                                    )}
                                </p>
                            </section>
                        )}

                        {summary.scientific_significance && (
                            <section className="review-section">
                                <h2>Scientific Significance</h2>

                                <p>
                                    {renderTextWithCitations(
                                        summary.scientific_significance
                                    )}
                                </p>
                            </section>
                        )}

                        {summary.remaining_questions && (
                            <section className="review-section">
                                <h2>Remaining Questions</h2>

                                <p>
                                    {renderTextWithCitations(
                                        summary.remaining_questions
                                    )}
                                </p>
                            </section>
                        )}

                        {summary.future_directions && (
                            <section className="review-section">
                                <h2>Future Directions</h2>

                                <p>
                                    {renderTextWithCitations(
                                        summary.future_directions
                                    )}
                                </p>
                            </section>
                        )}
                    </>
                )}

                {Array.isArray(summary.references) &&
                    summary.references.length > 0 && (
                        <section className="review-section">
                            <h2>References</h2>

                            <ol className="reference-list">
                                {summary.references.map(
                                    (reference, index) => (
                                        <li
                                            key={
                                                reference.reference_number ||
                                                index + 1
                                            }
                                            id={
                                                `reference-${reference.reference_number ||
                                                index + 1
                                                }`
                                            }
                                            className="reference-item"
                                        >
                                            {renderCitationWithLinks(
                                                reference.reference
                                            )}
                                        </li>
                                    )
                                )}
                            </ol>
                        </section>
                    )}

            </div>
        );
    }



    function getAnalysisTypeLabel(analysis) {
        switch (analysis.analysisMode) {
            case "evidence":
                return "Evidence Assessment";

            case "summary":
                return "Literature Summary";

            case "writing":
                return "Scientific Writing";

            case "pdf-literature-review":
                return "Local PDF Literature Review";

            case "wos-literature-review":
                return "Web of Science Literature Review";

            case "grant":
                return "Grant Writing Support";

            default:
                return analysis.analysisMode || "Unknown";
        }
    }


    // EXPORT HELPERS
    // ==========================================
    function downloadFile(
        content,
        fileName,
        mimeType
    ) {

        const blob =
            new Blob(
                [content],
                {
                    type: mimeType
                }
            );

        const url =
            URL.createObjectURL(
                blob
            );

        const link =
            document.createElement(
                "a"
            );

        link.href = url;

        link.download =
            fileName;

        document.body.appendChild(
            link
        );

        link.click();

        document.body.removeChild(
            link
        );

        URL.revokeObjectURL(
            url
        );
    }

    // ==========================================
    // EXPORT COMPLETE JSON
    // ==========================================
    function exportAnalysisJson() {

        if (!result) {
            return;
        }

        const analysisMode =
            result.analysis_mode || "evidence";

        // --------------------------------------
        // GET EXCLUDED PAPER DETAILS
        // --------------------------------------
        const excludedPaperDetails =
            getExcludedPaperDetails(
                result,
                excludedPapers,
                manuallyAddedPapers
            );

        // --------------------------------------
        // CREATE EXPORT DATA
        // --------------------------------------
        const exportData = {
            export_information: {
                application:
                    "Scientific Research Agent",
                exported_at:
                    new Date().toISOString(),
                analysis_type:
                    analysisMode === "summary"
                        ? "Literature Summary"
                        : "Evidence Assessment"
            },

            // --------------------------------------
            // ORIGINAL RESEARCH QUESTION
            // --------------------------------------
            research_question:
                question,

            // --------------------------------------
            // SEARCH SETTINGS
            // --------------------------------------
            search_settings: {
                analysi_mode:
                    analysisMode,
                search_source:
                    searchSource,
                query_limit:
                    queryLimit,
                papers_per_query:
                    papersPerQuery,
                max_total_papers:
                    maxTotalPapers
            },

            // --------------------------------------
            // PAPER SELECTION SUMMARY
            // --------------------------------------
            paper_selection: {
                total_papers:
                    getAllPapers(result).length,
                included_papers:
                    getAllPapers(result).length -
                    excludedPaperDetails.length,
                excluded_papers:
                    excludedPaperDetails.length
            },

            // --------------------------------------
            // EXCLUDED PAPERS WITH DETAILS
            // --------------------------------------
            excluded_papers:
                excludedPaperDetails,

            // --------------------------------------
            // COMPLETE ANALYSIS RESULT
            // --------------------------------------
            analysis_result:
                result
        };

        // --------------------------------------
        // FORMAT JSON
        // --------------------------------------
        const formattedJson =
            JSON.stringify(
                exportData,
                null,
                2
            );

        const safeDate =
            new Date()
                .toISOString()
                .slice(0, 10);

        downloadFile(
            formattedJson,
            `scientific-analysis-${safeDate}.json`,
            "application/json"
        );
    }

    // ==========================================
    // HTML ESCAPING
    // ==========================================
    function escapeHtml(value) {

        if (
            value === null ||
            value === undefined
        ) {
            return "";
        }

        return String(value)

            .replace(
                /&/g,
                "&amp;"
            )

            .replace(
                /</g,
                "&lt;"
            )

            .replace(
                />/g,
                "&gt;"
            )

            .replace(
                /"/g,
                "&quot;"
            )

            .replace(
                /'/g,
                "&#039;"
            );
    }



    // ==========================================
    // EXPORT EVIDENCE ASSESSMENT - DOCX
    // ==========================================

    async function exportEvidenceAssessmentDocx() {

        if (
            !result ||
            result.analysis_mode !== "evidence"
        ) {
            return;
        }

        const review =
            result.review || {};

        const references =
            Array.isArray(review.references)
                ? review.references
                : [];

        const children = [];

        // --------------------------------------
        // HELPER FOR HEADINGS
        // --------------------------------------

        function addHeading(heading, spacingBefore = 300) {

            if (
                !heading ||
                !String(heading).trim()
            ) {
                return;
            }

            children.push(
                new Paragraph({
                    children: [
                        new TextRun({
                            text: String(heading).trim(),
                            bold: true,
                            color: "000000",
                            size: 28
                        })
                    ],
                    heading: HeadingLevel.HEADING_1,
                    spacing: {
                        before: spacingBefore,
                        after: 150
                    }
                })
            );
        }

        // --------------------------------------
        // HELPER FOR BODY TEXT
        // --------------------------------------

        function addBodyText(text) {

            if (
                !text ||
                !String(text).trim()
            ) {
                return;
            }

            const paragraphs =
                String(text)
                    .split(/\n\s*\n/);

            paragraphs.forEach(
                paragraph => {

                    if (
                        paragraph.trim()
                    ) {

                        children.push(
                            new Paragraph({
                                text: paragraph.trim(),
                                alignment: AlignmentType.JUSTIFIED,
                                spacing: {
                                    after: 200
                                }
                            })
                        );
                    }
                }
            );
        }

        // --------------------------------------
        // HELPER FOR TEXT SECTIONS
        // --------------------------------------

        function addSection(
            heading,
            text
        ) {

            if (
                !text ||
                !String(text).trim()
            ) {
                return;
            }

            addHeading(heading);
            addBodyText(text);
        }

        // --------------------------------------
        // TITLE
        // --------------------------------------

        const documentTitle =
            question &&
                question.trim()
                ? `${question.trim()}: a scientific evidence assessment`
                : "Scientific Evidence Assessment";

        children.push(
            new Paragraph({
                children: [
                    new TextRun({
                        text: documentTitle,
                        bold: true,
                        color: "000000",
                        size: 28,
                        alignment: AlignmentType.JUSTIFIED,
                    })
                ],
                spacing: {
                    after: 300
                }
            })
        );

        // --------------------------------------
        // ANSWER SUMMARY
        // --------------------------------------

        addSection(
            "Answer Summary",
            review.answer_summary
        );

        // --------------------------------------
        // OVERALL CONFIDENCE
        // --------------------------------------

        addSection(
            "Overall Confidence",
            review.overall_confidence
        );

        // --------------------------------------
        // PAPER-BY-PAPER EVIDENCE ASSESSMENT
        // --------------------------------------

        if (
            Array.isArray(
                review.paper_by_paper_evidence_assessment
            ) &&
            review.paper_by_paper_evidence_assessment.length > 0
        ) {

            addHeading(
                "Paper-by-Paper Evidence Assessment"
            );

            review.paper_by_paper_evidence_assessment.forEach(
                (item, index) => {

                    if (!item) {
                        return;
                    }

                    let text = "";

                    if (
                        typeof item === "string"
                    ) {

                        text = item;

                    } else {

                        const title =
                            item.title ||
                            item.paper_title ||
                            "";

                        const assessment =
                            item.assessment ||
                            item.evidence_assessment ||
                            item.summary ||
                            "";

                        if (title) {
                            text += title;
                        }

                        if (
                            title &&
                            assessment
                        ) {
                            text += "\n";
                        }

                        if (assessment) {
                            text += assessment;
                        }
                    }

                    if (
                        text.trim()
                    ) {

                        children.push(
                            new Paragraph({
                                text:
                                    `${index + 1}. ${text.trim()}`,
                                alignment:
                                    AlignmentType.JUSTIFIED,
                                spacing: {
                                    after: 200
                                }
                            })
                        );
                    }
                }
            );
        }

        // --------------------------------------
        // ALTERNATIVE INTERPRETATIONS
        // --------------------------------------

        if (
            Array.isArray(
                review.alternative_interpretations
            ) &&
            review.alternative_interpretations.length > 0
        ) {

            addHeading(
                "Alternative Interpretations"
            );

            review.alternative_interpretations.forEach(
                item => {

                    if (
                        item &&
                        String(item).trim()
                    ) {

                        children.push(
                            new Paragraph({
                                text:
                                    String(item).trim(),
                                alignment:
                                    AlignmentType.JUSTIFIED,
                                spacing: {
                                    after: 150
                                }
                            })
                        );
                    }
                }
            );
        }

        // --------------------------------------
        // EVIDENCE GAPS
        // --------------------------------------

        if (
            Array.isArray(
                review.evidence_gaps
            ) &&
            review.evidence_gaps.length > 0
        ) {

            addHeading(
                "Evidence Gaps"
            );

            review.evidence_gaps.forEach(
                item => {

                    if (
                        item &&
                        String(item).trim()
                    ) {

                        children.push(
                            new Paragraph({
                                text:
                                    String(item).trim(),
                                alignment:
                                    AlignmentType.JUSTIFIED,
                                spacing: {
                                    after: 150
                                }
                            })
                        );
                    }
                }
            );
        }

        // --------------------------------------
        // CONCLUSION
        // --------------------------------------

        addSection(
            "Conclusion",
            review.conclusion
        );

        // --------------------------------------
        // REFERENCES
        // --------------------------------------

        if (
            references.length > 0
        ) {

            addHeading(
                "References",
                400
            );

            references.forEach(
                (reference, index) => {

                    const paper =
                        reference.paper ||
                        reference;

                    children.push(
                        new Paragraph({
                            text:
                                `${index + 1}. ` +
                                `${formatCitation(paper)}`,
                            alignment:
                                AlignmentType.JUSTIFIED,
                            spacing: {
                                after: 150
                            }
                        })
                    );
                }
            );
        }

        // --------------------------------------
        // CREATE DOCUMENT
        // --------------------------------------

        const doc =
            new Document({
                styles: DOCX_SHARED_STYLES,
                sections: [
                    {
                        properties: {},
                        children: children
                    }
                ]
            });

        // --------------------------------------
        // CREATE DOCX
        // --------------------------------------

        const blob =
            await Packer.toBlob(doc);

        // --------------------------------------
        // DOWNLOAD
        // --------------------------------------

        const safeDate =
            new Date()
                .toISOString()
                .slice(0, 10);

        const filename =
            `scientific-evidence-assessment-${safeDate}.docx`;

        const url =
            URL.createObjectURL(blob);

        const link =
            document.createElement("a");

        link.href = url;
        link.download = filename;

        document.body.appendChild(link);

        link.click();

        document.body.removeChild(link);

        URL.revokeObjectURL(url);
    }




    function addDocxHeading(children, text, level = 1, spacingBefore = 300) {
        if (!text || !String(text).trim()) {
            return;
        }

        children.push(
            new Paragraph({
                children: [
                    new TextRun({
                        text: String(text).trim(),
                        bold: true,
                        color: "000000",
                        size: 28
                    })
                ],
                heading:
                    level === 2
                        ? HeadingLevel.HEADING_2
                        : HeadingLevel.HEADING_1,
                spacing: {
                    before: spacingBefore,
                    after: 150
                }
            })
        );
    }

    function addDocxBody(children, text, spacingAfter = 180) {
        if (!text || !String(text).trim()) {
            return;
        }

        const paragraphs = String(text)
            .split(/\n\s*\n/);

        paragraphs.forEach(paragraph => {
            if (paragraph.trim()) {
                children.push(
                    new Paragraph({
                        text: paragraph.trim(),
                        alignment: AlignmentType.JUSTIFIED,
                        spacing: {
                            after: spacingAfter
                        }
                    })
                );
            }
        });
    }



    // ==========================================
    // EXPORT LITERATURE OVERVIEW - DOCX
    // ==========================================
    async function exportLiteratureOverviewDocx() {
        if (!result || result.analysis_mode !== "summary") return;

        const review = result.review || {};

        const references = Array.isArray(review.references)
            ? review.references
            : [];

        const children = [];

        function addHeading(heading, spacingBefore = 300) {
            if (!heading || !String(heading).trim()) {
                return;
            }

            children.push(
                new Paragraph({
                    children: [
                        new TextRun({
                            text: String(heading).trim(),
                            bold: true,
                            color: "000000",
                            size: 28
                        })
                    ],
                    heading: HeadingLevel.HEADING_1,
                    spacing: {
                        before: spacingBefore,
                        after: 150
                    }
                })
            );
        }

        function addBodyText(text) {
            if (!text || !String(text).trim()) {
                return;
            }

            const paragraphs = String(text)
                .split(/\n\s*\n/)
                .map(p => p.trim())
                .filter(Boolean);

            paragraphs.forEach(paragraph => {
                children.push(
                    new Paragraph({
                        children: [
                            new TextRun({
                                text: paragraph,
                                color: "000000",
                                size: 24
                            })
                        ],
                        alignment: AlignmentType.JUSTIFIED,
                        spacing: {
                            after: 180
                        }
                    })
                );
            });
        }

        // --------------------------------------------------
        // Document title
        // --------------------------------------------------

        const documentTitle =
            question && question.trim()
                ? `${question.trim()}: a literature summary`
                : "Literature Summary";

        children.push(
            new Paragraph({
                children: [
                    new TextRun({
                        text: documentTitle,
                        bold: true,
                        color: "000000",
                        size: 28
                    })
                ],
                spacing: { after: 400 }
            })
        );

        // --------------------------------------------------
        // Helper: add a heading and its text
        // --------------------------------------------------

        function addSection(heading, text) {
            if (text == null) {
                return;
            }

            // Handle plain text
            if (typeof text === "string") {
                if (!text.trim()) {
                    return;
                }

                addHeading(heading);
                addBodyText(text);
                return;
            }

            // Handle arrays of strings or objects
            if (Array.isArray(text)) {
                if (text.length === 0) {
                    return;
                }

                addHeading(heading);

                text.forEach(item => {
                    if (typeof item === "string") {
                        addBodyText(item);
                    } else if (item && typeof item === "object") {
                        const content =
                            item.summary ??
                            item.text ??
                            item.description ??
                            item.content;

                        if (content) {
                            addBodyText(String(content));
                        }
                    }
                });

                return;
            }

            // Handle objects containing text
            if (typeof text === "object") {
                const content =
                    text.summary ??
                    text.text ??
                    text.description ??
                    text.content;

                if (content) {
                    addHeading(heading);
                    addBodyText(String(content));
                }
            }
        }

        // --------------------------------------------------
        // Main Literature Overview sections
        // --------------------------------------------------

        addSection(
            "Literature Summary",
            review.literature_overview
        );

        addSection(
            "Background",
            review.background
        );

        addSection(
            "Current State of Knowledge",
            review.current_state_of_knowledge
        );

        // --------------------------------------------------
        // Major Research Themes
        // --------------------------------------------------
        if (
            Array.isArray(review.major_research_themes) &&
            review.major_research_themes.length > 0
        ) {
            addHeading(
                "Major Research Themes"
            );

            review.major_research_themes.forEach((theme, index) => {
                if (!theme) return;

                const themeHeading =
                    theme.title ||
                    theme.name ||
                    theme.theme ||
                    theme.heading ||
                    `Theme ${index + 1}`;

                addHeading(
                    themeHeading,
                    2
                );

                addBodyText(
                    theme.summary || ""
                );
            });
        }


        // --------------------------------------------------
        // AREAS OF UNCERTAINTY AND KNOWLEDGE GAPS
        // --------------------------------------------------

        addSection(
            "Areas of Uncertainty and Knowledge Gaps",
            review.knowledge_gaps
        );

        // --------------------------------------------------
        // Overall literature perspective
        // --------------------------------------------------

        addSection(
            "Overall Literature Perspective",
            review.overall_literature_perspective
        );

        // --------------------------------------------------
        // References
        // --------------------------------------------------

        children.push(
            new Paragraph({
                children: [
                    new TextRun({
                        text: "References",
                        bold: true,
                        color: "000000",
                        size: 28
                    })
                ],
                heading: HeadingLevel.HEADING_1,
                spacing: {
                    before: 400,
                    after: 200
                }
            })
        );

        if (references.length > 0) {
            references.forEach((reference, index) => {
                const paper = reference.paper || reference;

                children.push(
                    new Paragraph({
                        text: `${index + 1}. ${formatCitation(paper)}`,
                        alignment: AlignmentType.JUSTIFIED,
                        spacing: {
                            after: 150
                        }
                    })
                );
            });
        } else {
            children.push(
                new Paragraph({
                    text: "No references available."
                })
            );
        }

        // --------------------------------------------------
        // Create DOCX
        // --------------------------------------------------

        const doc = new Document({
            styles: DOCX_SHARED_STYLES,
            sections: [
                {
                    properties: {},
                    children
                }
            ]
        });

        const blob = await Packer.toBlob(doc);

        const safeDate = new Date()
            .toISOString()
            .slice(0, 10);

        const filename =
            `literature-overview-${safeDate}.docx`;

        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");
        link.href = url;
        link.download = filename;

        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);

        URL.revokeObjectURL(url);
    }


    async function exportResearchSummaryDocx() {

        if (!researchSummary?.research_summary) {
            return;
        }

        const summary =
            researchSummary.research_summary;

        const children = [];

        // =====================================================
        // TITLE
        // =====================================================
        if (summary.title) {

            children.push(
                new Paragraph({
                    children: [
                        new TextRun({
                            text: summary.title,
                            size: 28,
                            bold: true,
                            color: "000000"
                        })
                    ],
                    spacing: {
                        after: 300
                    }
                })
            );
        }

        // =====================================================
        // HELPER FOR SECTIONS
        // =====================================================
        function addSection(
            heading,
            text
        ) {
            if (!text || !String(text).trim()) {
                return;
            }

            addDocxHeading(
                children,
                heading
            );

            addDocxBody(
                children,
                text
            );
        }

        // =====================================================
        // RESEARCH SUMMARY CONTENT
        // =====================================================

        if (
            summary.custom_sections &&
            Array.isArray(
                summary.custom_sections
            ) &&
            summary.custom_sections.length > 0
        ) {

            // -------------------------------------------------
            // CUSTOM REQUIRED SECTIONS
            // -------------------------------------------------

            summary.custom_sections.forEach(
                section => {

                    if (!section) {
                        return;
                    }

                    const heading =
                        section.title || "";

                    const content =
                        section.content || "";

                    if (!heading && !content) {
                        return;
                    }

                    // -----------------------------------------
                    // SECTION HEADING
                    // -----------------------------------------

                    if (heading) {
                        addDocxHeading(
                            children,
                            heading
                        );
                    }

                    // -----------------------------------------
                    // SECTION CONTENT
                    // -----------------------------------------

                    if (content) {
                        const paragraphs =
                            String(content)
                                .split(/\n\s*\n/);

                        paragraphs.forEach(
                            paragraph => {

                                if (
                                    paragraph.trim()
                                ) {

                                    children.push(
                                        new Paragraph({
                                            text:
                                                paragraph.trim()
                                        })
                                    );
                                }
                            }
                        );
                    }
                }
            );

        }
        else {

            // -------------------------------------------------
            // STANDARD RESEARCH SUMMARY
            // -------------------------------------------------

            addSection(
                "Research Background",
                summary.research_background
            );

            addSection(
                "Research Programme",
                summary.research_programme
            );

            addSection(
                "Major Findings",
                summary.major_findings
            );

            // -------------------------------------------------
            // RESEARCH THEMES
            // -------------------------------------------------

            if (
                Array.isArray(
                    summary.research_themes
                ) &&
                summary.research_themes.length > 0
            ) {
                addDocxHeading(
                    children,
                    "Research Themes"
                );

                summary.research_themes.forEach(
                    theme => {

                        if (!theme) {
                            return;
                        }

                        if (theme.theme) {
                            addDocxHeading(
                                children,
                                theme.theme,
                                2,
                                200
                            );
                        }

                        if (theme.summary) {
                            addDocxBody(
                                children,
                                theme.summary
                            );
                        }
                    }
                );
            }

            addSection(
                "Integration of Findings",
                summary.integration_of_findings
            );

            addSection(
                "Scientific Significance",
                summary.scientific_significance
            );

            addSection(
                "Remaining Questions",
                summary.remaining_questions
            );

            addSection(
                "Future Directions",
                summary.future_directions
            );
        }

        // =====================================================
        // REFERENCES
        // =====================================================
        if (
            Array.isArray(
                summary.references
            ) &&
            summary.references.length > 0
        ) {

            addDocxHeading(
                children,
                "References",
                1,
                400
            );

            summary.references.forEach(
                (reference, index) => {

                    if (!reference) {
                        return;
                    }

                    let text = "";

                    if (
                        typeof reference === "string"
                    ) {

                        text =
                            `[${index + 1}] ${reference}`;

                    }
                    else if (
                        typeof reference === "object"
                    ) {

                        const number =
                            reference.reference_number ||
                            index + 1;

                        text =
                            `[${number}] ${reference.reference || ""
                            }`;
                    }

                    if (text) {
                        children.push(
                            new Paragraph({
                                text: text,
                                alignment: AlignmentType.JUSTIFIED,
                                spacing: {
                                    after: 150
                                }
                            })
                        );
                    }
                }
            );
        }

        // =====================================================
        // DOCUMENT
        // =====================================================
        const doc =
            new Document({
                styles: DOCX_SHARED_STYLES,
                sections: [
                    {
                        properties: {},
                        children: children
                    }
                ]
            });

        // =====================================================
        // CREATE FILE
        // =====================================================
        const blob =
            await Packer.toBlob(
                doc
            );

        const safeDate =
            new Date()
                .toISOString()
                .slice(0, 10);

        const filename =
            `scientific-writing-${safeDate}.docx`;

        const url =
            URL.createObjectURL(
                blob
            );

        const link =
            document.createElement("a");

        link.href = url;
        link.download = filename;

        document.body.appendChild(
            link
        );

        link.click();

        document.body.removeChild(
            link
        );

        URL.revokeObjectURL(
            url
        );
    }


    async function exportGrantProposalDocx() {
        if (!grantProposal) {
            return;
        }

        const proposal =
            grantProposal;

        const children = [];

        // =====================================================
        // TITLE
        // =====================================================
        if (proposal.title) {

            children.push(
                new Paragraph({
                    children: [
                        new TextRun({
                            text: proposal.title,
                            size: 28,
                            bold: true,
                            color: "000000"
                        })
                    ],
                    spacing: {
                        after: 300
                    }
                })
            );
        }


        // ==================================================
        // PROPOSAL CONTENT
        // ==================================================

        // --------------------------------------------------
        // CUSTOM REQUIRED SECTIONS
        // --------------------------------------------------

        if (
            grantRequiredSections?.trim() &&
            Array.isArray(proposal.custom_sections) &&
            proposal.custom_sections.length > 0
        ) {

            proposal.custom_sections.forEach(
                (section) => {

                    // ------------------------------------------
                    // SECTION HEADING
                    // ------------------------------------------

                    if (section.title?.trim()) {
                        addDocxHeading(
                            children,
                            section.title.trim()
                        );
                    }

                    // ------------------------------------------
                    // SECTION CONTENT
                    // ------------------------------------------

                    if (section.content?.trim()) {
                        addDocxBody(
                            children,
                            section.content
                        );
                    }
                }
            );

        } else {

            // ==================================================
            // STANDARD PROPOSAL STRUCTURE
            // ==================================================

            // ------------------------------------------
            // BACKGROUND
            // ------------------------------------------

            if (proposal.background) {

                addDocxHeading(
                    children,
                    "Background"
                );

                addDocxBody(
                    children,
                    proposal.background
                );
            }

            // ------------------------------------------
            // KNOWLEDGE GAP
            // ------------------------------------------

            if (proposal.knowledge_gap) {

                addDocxHeading(
                    children,
                    "Knowledge Gap"
                );

                addDocxBody(
                    children,
                    proposal.knowledge_gap
                );
            }

            // ------------------------------------------
            // CENTRAL HYPOTHESIS
            // ------------------------------------------

            if (
                proposal.central_hypothesis ||
                grantHypothesis
            ) {
                addDocxHeading(
                    children,
                    "Central Hypothesis"
                );

                addDocxBody(
                    children,
                    proposal.central_hypothesis ||
                    grantHypothesis ||
                    ""
                );
            }

            // ------------------------------------------
            // SPECIFIC AIMS
            // ------------------------------------------

            if (
                Array.isArray(proposal.specific_aims) &&
                proposal.specific_aims.length > 0
            ) {

                addDocxHeading(
                    children,
                    "Specific Aims"
                );

                proposal.specific_aims.forEach(
                    (aim, index) => {

                        const aimTitle =
                            typeof aim === "string"
                                ? aim
                                : (
                                    aim.title ||
                                    aim.aim ||
                                    `Aim ${index + 1}`
                                );

                        const aimDescription =
                            typeof aim === "string"
                                ? ""
                                : (
                                    aim.description ||
                                    aim.rationale ||
                                    aim.text ||
                                    ""
                                );

                        addDocxHeading(
                            children,
                            `${index + 1}. ${aimTitle}`,
                            2,
                            200
                        );

                        if (
                            aimDescription.trim()
                        ) {
                            addDocxBody(
                                children,
                                aimDescription,
                                200
                            );
                        }
                    }
                );
            }

            // ------------------------------------------
            // RESEARCH STRATEGY
            // ------------------------------------------

            if (proposal.research_strategy) {

                addDocxHeading(
                    children,
                    "Research Strategy / Experimental Approach"
                );

                addDocxBody(
                    children,
                    proposal.research_strategy
                );
            }

            // ------------------------------------------
            // EXPECTED OUTCOMES
            // ------------------------------------------

            if (proposal.expected_outcomes) {

                addDocxHeading(
                    children,
                    "Expected Outcomes"
                );

                addDocxBody(
                    children,
                    proposal.expected_outcomes
                );
            }

            // ------------------------------------------
            // ALTERNATIVE OUTCOMES
            // ------------------------------------------

            if (proposal.alternative_outcomes) {

                addDocxHeading(
                    children,
                    "Alternative Outcomes and Interpretation"
                );

                addDocxBody(
                    children,
                    proposal.alternative_outcomes
                );
            }

            // ------------------------------------------
            // SIGNIFICANCE
            // ------------------------------------------

            if (proposal.significance) {

                addDocxHeading(
                    children,
                    "Significance / Impact"
                );

                addDocxBody(
                    children,
                    proposal.significance
                );
            }
        }

        // =====================================================
        // REFERENCES
        // =====================================================
        if (
            Array.isArray(
                proposal.references
            ) &&
            proposal.references.length > 0
        ) {
            addDocxHeading(
                children,
                "References",
                1,
                400
            );

            proposal.references.forEach(
                (reference, index) => {
                    let text = "";

                    if (
                        typeof reference === "string"
                    ) {

                        text =
                            `[${index + 1}] ${reference}`;

                    }
                    else if (
                        reference &&
                        typeof reference === "object"
                    ) {

                        const number =
                            reference.number ||
                            index + 1;

                        text =
                            `[${number}] ${reference.reference ||
                            ""
                            }`;

                    }

                    if (text) {
                        children.push(
                            new Paragraph({
                                text: text,
                                alignment: AlignmentType.JUSTIFIED,
                                spacing: {
                                    after: 150
                                }
                            })
                        );
                    }
                }
            );
        }

        // =====================================================
        // DOCUMENT
        // =====================================================
        const doc =
            new Document({
                styles: DOCX_SHARED_STYLES,
                sections: [
                    {
                        properties: {},
                        children: children
                    }
                ]
            });

        // =====================================================
        // CREATE FILE
        // =====================================================
        const blob =
            await Packer.toBlob(
                doc
            );

        const safeDate =
            new Date()
                .toISOString()
                .slice(0, 10);

        const filename =
            `grant-proposal-${safeDate}.docx`;

        const url =
            URL.createObjectURL(blob);

        const link =
            document.createElement("a");

        link.href = url;
        link.download = filename;

        document.body.appendChild(
            link
        );

        link.click();

        document.body.removeChild(
            link
        );

        URL.revokeObjectURL(
            url
        );
    }



    // ==========================================
    // EXPORT HUMAN-READABLE REPORT
    // ==========================================
    function exportAnalysisReport() {
        if (!result) {
            return;
        }

        const review =
            result.review || {};

        const analysisMode =
            result.analysis_mode || "evidence";

        const queryAnalysis =
            result.query_analysis || {};

        const allPapers =
            getAllPapers(result);

        const evidencePackage =
            result.evidence_package || [];

        const references =
            Array.isArray(review.references) &&
                review.references.length > 0
                ? review.references
                : evidencePackage;

        const reportTitle =
            analysisMode === "summary"
                ? "Scientific Literature Overview"
                : "Scientific Evidence Assessment";

        const excludedPaperDetails =
            getExcludedPaperDetails(
                result,
                excludedPapers,
                manuallyAddedPapers
            );

        const zoteroPapers =
            result.zotero_papers || [];

        const pubmedPapers =
            result.pubmed_papers || [];

        const formatList =
            (items) => {

                if (
                    !Array.isArray(items) ||
                    items.length === 0
                ) {
                    return (
                        "<p>Not available.</p>"
                    );
                }

                return `
                    <ul>
                        ${items.map(
                    item =>
                        `<li>${escapeHtml(item)}</li>`
                ).join("")}
                    </ul>
                `;
            };


        const formatPapers =
            (papers) => {

                if (
                    !Array.isArray(papers) ||
                    papers.length === 0
                ) {
                    return (
                        "<p>No papers available.</p>"
                    );
                }

                return `
                    <ol>
                        ${papers.map(
                    item => {

                        const paper =
                            item.paper || item;

                        return `
                                    <li>
                                        <strong>
                                            ${escapeHtml(
                            paper.title ||
                            "Unknown title"
                        )}
                                        </strong>

                                        <br>

                                        ${escapeHtml(
                            formatCitation(
                                paper
                            )
                        )}

                                        ${paper.source
                                ? `<br><em>Source: ${escapeHtml(
                                    paper.source
                                )}</em>`
                                : ""
                            }

                                        ${paper.found_by?.length
                                ? `
                                                    <br>
                                                    <small>
                                                        Found by:
                                                        ${escapeHtml(
                                    paper.found_by.join(
                                        "; "
                                    )
                                )}
                                                    </small>
                                                `
                                : ""
                            }
                                    </li>
                                `;

                    }
                ).join("")}
                    </ol>
                `;
            };


        const formatReferences =
            (references) => {

                if (
                    !Array.isArray(references) ||
                    references.length === 0
                ) {
                    return `
                <p>
                    No references available.
                </p>
            `;
                }

                return `
            <ol class="reference-list">

                ${references.map(
                    reference => {

                        const paper =
                            reference.paper ||
                            reference;

                        return `

                            <li>

                                ${escapeHtml(
                            formatCitation(
                                paper
                            )
                        )}

                            </li>

                        `;
                    }
                ).join("")}

            </ol>
        `;
            };

        const evidenceAssessment =
            review.evidence_assessment || [];

        const formatEvidenceAssessment =
            () => {

                if (
                    evidenceAssessment.length === 0
                ) {
                    return (
                        "<p>No evidence assessment available.</p>"
                    );
                }

                return evidenceAssessment.map(
                    (
                        evidence,
                        index
                    ) => `
                        <div class="evidence-card">

                            <h3>
                                ${index + 1}.
                                ${escapeHtml(
                        evidence.paper
                    )}
                            </h3>

                            <p>
                                <strong>
                                    Relevance:
                                </strong>
                                ${escapeHtml(
                        evidence.relevance
                    )}
                            </p>

                            <h4>
                                What this paper supports
                            </h4>

                            <p>
                                ${escapeHtml(
                        evidence.supports
                    )}
                            </p>

                            <h4>
                                What this paper does not support
                            </h4>

                            <p>
                                ${escapeHtml(
                        evidence.does_not_support
                    )}
                            </p>

                            <h4>
                                Limitations
                            </h4>

                            <p>
                                ${escapeHtml(
                        evidence.limitations
                    )}
                            </p>

                        </div>
                    `
                ).join("");
            };

        const html = `
<!DOCTYPE html>

<html>

<head>

<meta charset="UTF-8">

<title>
${escapeHtml(reportTitle)}
</title>

<style>

body {
    font-family:
        Arial,
        sans-serif;

    line-height: 1.6;
    max-width: 1000px;
    margin: 40px auto;
    padding: 0 30px;
    color: #222;
}


h1 {
    border-bottom:
        3px solid #333;
    padding-bottom:
        10px;
}


h2 {
    margin-top:
        40px;
    border-bottom:
        1px solid #ccc;
    padding-bottom:
        6px;
}


h3 {
    margin-top:
        25px;
}


section {
    margin-bottom:
        30px;
}


.question-box {
    background:
        #f5f5f5;
    padding:
        20px;
    border-radius:
        8px;
    font-size:
        18px;
}


.metadata {
    background:
        #f7f7f7;
    padding:
        15px;
    border-radius:
        8px;
}


.evidence-card {
    border:
        1px solid #ddd;
    border-radius:
        8px;
    padding:
        20px;
    margin-bottom:
        20px;
}


li {
    margin-bottom:
        12px;
}


.footer {
    margin-top:
        50px;
    padding-top:
        20px;
    border-top:
        1px solid #ccc;
    font-size:
        12px;
    color:
        #666;
}


@media print {

    body {
        max-width:
            none;
        margin:
            0;
    }

}

</style>

</head>

<body>

<div class="metadata">

    <strong>
        Analysis type:
    </strong>

    ${escapeHtml(
            analysisMode === "summary"
                ? "Literature Summary"
                : "Evidence Assessment"
        )}

    <br><br>

    <strong>
        Exported:
    </strong>

    ${escapeHtml(
            new Date().toLocaleString()
        )}

</div>

<section>
<h2>
Original Research Question
</h2>

<div class="question-box">

${escapeHtml(question)}

</div>
</section>


<section>
<h2>
Search Settings
</h2>

<ul>

<li>
<strong>
Search source:
</strong>

${escapeHtml(searchSource)}
</li>


<li>
<strong>
Maximum search queries:
</strong>

${escapeHtml(queryLimit)}
</li>


<li>
<strong>
Papers per query:
</strong>

${escapeHtml(papersPerQuery)}
</li>


<li>
<strong>
Maximum total papers:
</strong>

${escapeHtml(maxTotalPapers)}
</li>

</ul>
</section>


<section>
<h2>
1. Query Analysis
</h2>

<h3>
Interpretation
</h3>

<p>

${escapeHtml(
            queryAnalysis.interpretation ||
            "Not available."
        )}

</p>


<h3>
Key Concepts
</h3>

${formatList(
            queryAnalysis.key_concepts
        )}

<h3>
Critical Issues
</h3>

${formatList(
            queryAnalysis.critical_issues
        )}


<h3>
Generated Search Queries
</h3>

${formatList(
            queryAnalysis.search_queries
        )}

</section>


<section>
<h2>
2. Literature Search Results
</h2>

<p>
<strong>
Zotero papers:
</strong>

${zoteroPapers.length}
</p>

<p>
<strong>
PubMed papers:
</strong>

${pubmedPapers.length}
</p>

<p>
<strong>
Total papers:
</strong>

${allPapers.length}
</p>
</section>


<section>
<h2>
3. ${analysisMode === "summary"
                ? "Literature Content Extraction"
                : "Evidence Extraction"
            }
</h2>
<p>
<strong>
${analysisMode === "summary"
                ? "Papers included for literature synthesis:"
                : "Evidence sources:"
            }
</strong>
${evidencePackage.length}
</p>

${formatPapers(
                evidencePackage
            )}
</section>


${analysisMode === "summary"

                ? `

<section>

<h2>
4. Literature Overview
</h2>


<h3>
Literature Overview
</h3>

<p>
${escapeHtml(
                    review.literature_overview ||
                    "Not available."
                )}
</p>


<h3>
Background
</h3>

<p>
${escapeHtml(
                    review.background ||
                    "Not available."
                )}
</p>


<h3>
Current State of Knowledge
</h3>

<p>
${escapeHtml(
                    review.current_state_of_knowledge ||
                    "Not available."
                )}
</p>


<h3>
Major Research Themes
</h3>

${Array.isArray(
                    review.major_research_themes
                ) &&
                    review.major_research_themes.length > 0

                    ? review.major_research_themes.map(
                        theme => `

                <div class="evidence-card">

                    <h3>
                        ${escapeHtml(
                            theme.theme ||
                            "Research theme"
                        )}
                    </h3>

                    <p>
                        ${escapeHtml(
                            theme.summary ||
                            "No summary available."
                        )}
                    </p>

                </div>

            `
                    ).join("")

                    : `
            <p>
                No major research themes available.
            </p>
        `
                }


<h3>
Areas of Uncertainty and Knowledge Gaps
</h3>

${formatList(
                    review.knowledge_gaps
                )}


<h3>
Overall Literature Perspective
</h3>

<p>
${escapeHtml(
                    review.overall_literature_perspective ||
                    "Not available."
                )}
</p>

</section>


<section>

<h2>
5. References
</h2>

${formatReferences(references)}
</section>

`

                : `

<section>

<h2>
4. Critical Review
</h2>


<h3>
Answer Summary
</h3>

<p>
${escapeHtml(
                    review.answer_summary ||
                    "Not available."
                )}
</p>


<h3>
Overall Confidence
</h3>

<p>
${escapeHtml(
                    review.overall_confidence ||
                    "Not available."
                )}
</p>


<h3>
Paper-by-Paper Evidence Assessment
</h3>

${formatEvidenceAssessment()}


<h3>
Alternative Interpretations
</h3>

${formatList(
                    review.alternative_interpretations
                )}


<h3>
Evidence Gaps
</h3>

${formatList(
                    review.evidence_gaps
                )}


<h3>
Conclusion
</h3>

<p>
${escapeHtml(
                    review.conclusion ||
                    "Not available."
                )}
</p>

</section>

`
            }

<section>
<h2>
${analysisMode === "summary"
                ? "6. Complete List of Retrieved Papers"
                : "5. Complete List of Retrieved Papers"
            }
</h2>

${formatPapers(
                allPapers
            )}

</section>


<section>
<h2>
${analysisMode === "summary"
                ? "7. Excluded Papers"
                : "6. Excluded Papers"
            }
</h2>

<p>
<strong>
Number of excluded papers:
</strong>
${excludedPaperDetails.length}
</p>

${excludedPaperDetails.length === 0

                ? `
        <p>
            No papers were excluded from the analysis.
        </p>
    `

                : `

        <ol>

            ${excludedPaperDetails.map(
                    paper => `

                    <li>

                        <strong>

                            ${escapeHtml(
                        paper.title ||
                        "Unknown title"
                    )}

                        </strong>

                        <br>

                        ${escapeHtml(
                        paper.citation ||
                        "Citation not available."
                    )}

                        ${paper.source
                            ? `
                                <br>

                                <em>
                                    Source:
                                    ${escapeHtml(
                                paper.source
                            )}
                                </em>
                            `
                            : ""
                        }

                    </li>

                `
                ).join("")}

        </ol>

    `
            }
</section>


<div class="footer">

Generated by Scientific Research Agent

</div>


</body>

</html>
        `;


        const safeDate =
            new Date()
                .toISOString()
                .slice(0, 10);


        downloadFile(

            html,

            `scientific-analysis-${safeDate}.html`,

            "text/html"
        );
    }


    // ==========================================
    // EXPORT LITERATURE OVERVIEW - MANUSCRIPT STYLE
    // ==========================================
    function exportLiteratureOverviewText() {
        if (
            !result ||
            result.analysis_mode !== "summary"
        ) {
            return;
        }

        const review =
            result.review || {};

        const references =
            Array.isArray(review.references)
                ? review.references
                : [];

        // --------------------------------------
        // BUILD CONTINUOUS LITERATURE NARRATIVE
        // --------------------------------------
        const narrativeParts = [];

        if (
            review.literature_overview
        ) {

            narrativeParts.push(
                review.literature_overview.trim()
            );
        }

        if (
            review.background
        ) {
            narrativeParts.push(
                review.background.trim()
            );
        }

        if (
            review.current_state_of_knowledge
        ) {
            narrativeParts.push(
                review.current_state_of_knowledge.trim()
            );
        }

        // --------------------------------------
        // MAJOR RESEARCH THEMES
        // --------------------------------------
        if (
            Array.isArray(
                review.major_research_themes
            )
        ) {
            review.major_research_themes.forEach(
                theme => {
                    if (
                        theme &&
                        theme.summary
                    ) {
                        narrativeParts.push(
                            theme.summary.trim()
                        );
                    }
                }
            );
        }

        // --------------------------------------
        // OVERALL PERSPECTIVE
        // --------------------------------------
        if (
            review.overall_literature_perspective
        ) {
            narrativeParts.push(
                review
                    .overall_literature_perspective
                    .trim()
            );
        }

        // --------------------------------------
        // JOIN AS CONTINUOUS TEXT
        // --------------------------------------
        const narrative =
            narrativeParts
                .filter(
                    part =>
                        part.length > 0
                )
                .join(
                    "\n\n"
                );

        // --------------------------------------
        // FORMAT REFERENCES
        // --------------------------------------
        const referencesText =
            references.length > 0
                ? references
                    .map(
                        (
                            reference,
                            index
                        ) => {

                            const paper =
                                reference.paper ||
                                reference;

                            return (
                                `${index + 1}. ` +
                                `${formatCitation(paper)}`
                            );
                        }
                    )
                    .join(
                        "\n\n"
                    )

                : "No references available.";

        // --------------------------------------
        // BUILD MANUSCRIPT-STYLE TEXT
        // --------------------------------------
        const text = `Literature Overview
${narrative}

References
${referencesText}
`.trim();

        // --------------------------------------
        // DOWNLOAD
        // --------------------------------------
        const safeDate =
            new Date()
                .toISOString()
                .slice(
                    0,
                    10
                );

        downloadFile(
            text,
            `literature-overview-${safeDate}.txt`,
            "text/plain;charset=utf-8"
        );
    }


    const reanalysisSummary =
        getReanalysisSelectionSummary(result);

    const reviewSelectionSummary =
        getReviewSelectionSummary(result);

    function getApiErrorMessage(payload, fallback) {
        if (typeof payload === "string" && payload.trim()) return payload;
        if (payload && typeof payload === "object") {
            const detail = payload.detail ?? payload.message ?? payload.title ?? payload.error;
            if (typeof detail === "string" && detail.trim()) return detail;
            if (detail && typeof detail === "object") return JSON.stringify(detail);
            try { return JSON.stringify(payload); } catch { /* use fallback */ }
        }
        return fallback;
    }

    async function stopPdfLiteratureReview() {
        if (pdfReviewAbortController) pdfReviewAbortController.abort();
    }

    async function runPdfLiteratureReview() {
        if (!pdfReviewQuestion.trim() || pdfReviewFiles.length === 0) {
            setPdfReviewError("Enter a research question and select at least one PDF.");
            return;
        }
        const controller = new AbortController();
        setPdfReviewAbortController(controller);
        setPdfReviewLoading(true);
        setPdfReviewError("");
        setPdfReviewResult(null);
        setPdfReviewProgress({ message: "Preparing PDF batches…", percent: 0, current: 0, total: 0 });
        try {
            // Keep each request comfortably below browser/server request limits.
            const batches = [];
            let batch = [], batchBytes = 0;
            for (const file of pdfReviewFiles) {
                if (file.size > 25 * 1024 * 1024) {
                    throw new Error(`${file.name} exceeds the 25 MB per-file limit.`);
                }
                if (batch.length && (batch.length >= 10 || batchBytes + file.size > 80 * 1024 * 1024)) {
                    batches.push(batch); batch = []; batchBytes = 0;
                }
                batch.push(file); batchBytes += file.size;
            }
            if (batch.length) batches.push(batch);
            const batchResults = [];
            const allArticles = [];
            for (let i = 0; i < batches.length; i++) {
                if (controller.signal.aborted) throw new DOMException("Analysis stopped by user.", "AbortError");
                setPdfReviewProgress({
                    message: `Analyzing batch ${i + 1} of ${batches.length} (${batches[i].length} PDFs)…`,
                    percent: Math.round((i / (batches.length + 1)) * 90), current: i + 1, total: batches.length
                });
                const form = new FormData();
                form.append("question", pdfReviewQuestion.trim());
                batches[i].forEach(file => form.append("files", file, file.name));
                const response = await fetch("/api/Research/pdf-literature-review", {
                    method: "POST", body: form, signal: controller.signal
                });
                const responseText = await response.text();
                let payload;
                try { payload = responseText ? JSON.parse(responseText) : {}; }
                catch { payload = { detail: responseText }; }
                if (!response.ok) throw new Error(getApiErrorMessage(payload, `PDF batch ${i + 1} failed (${response.status}).`));
                batchResults.push(payload);
                allArticles.push(...(Array.isArray(payload.articles) ? payload.articles : []));
            }
            if (controller.signal.aborted) throw new DOMException("Analysis stopped by user.", "AbortError");
            setPdfReviewProgress({ message: "Synthesizing findings across all batches…", percent: 94, current: batches.length, total: batches.length });
            const synthesisResponse = await fetch("/api/Research/pdf-literature-review/synthesize", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                signal: controller.signal,
                body: JSON.stringify({
                    question: pdfReviewQuestion.trim(),

                    targetWords: pdfTargetWords.trim()
                        ? Number(pdfTargetWords)
                        : null,

                    maxPages: pdfTargetPages.trim()
                        ? Number(pdfTargetPages)
                        : null,

                    requiredSections: pdfRequiredSections || "",

                    batches: batchResults.map((item, index) => ({
                        batch: index + 1,
                        overview: item.overview || "",
                        articles: item.articles || []
                    })),

                    articles: allArticles
                })
            });
            const synthesisText = await synthesisResponse.text();
            let finalPayload;
            try { finalPayload = synthesisText ? JSON.parse(synthesisText) : {}; }
            catch { finalPayload = { detail: synthesisText }; }
            if (!synthesisResponse.ok) throw new Error(getApiErrorMessage(finalPayload, `Cross-batch synthesis failed (${synthesisResponse.status}).`));
            const finalResult = {
                ...finalPayload,
                question: pdfReviewQuestion.trim(),
                articles: allArticles,
                sourceType: "full_text_pdf",
                batchesProcessed: batches.length
            };
            setPdfReviewProgress({ message: "Review complete.", percent: 100, current: batches.length, total: batches.length });
            setPdfReviewResult(finalResult);
            try {
                await saveLiteratureReviewHistory("pdf-literature-review", pdfReviewQuestion.trim(), finalResult);
            } catch (historyError) {
                setPdfReviewError(`Review completed, but saving to history failed: ${historyError.message}`);
            }
        } catch (error) {
            if (error?.name === "AbortError") {
                setPdfReviewProgress(previous => ({ ...(previous || {}), message: "Analysis stopped.", stopped: true }));
                setPdfReviewError("PDF literature review was stopped. Results from completed batches were not combined or saved.");
            } else {
                console.error("PDF literature review error:", error);
                setPdfReviewError(getApiErrorMessage(error?.message, "PDF literature review failed."));
            }
        } finally {
            setPdfReviewLoading(false);
            setPdfReviewAbortController(null);
        }
    }

    function openWosInstitutionalLogin() {
        const candidate = wosLoginUrl.trim();
        if (!candidate) {
            setWosError("Enter your institution's Web of Science login URL first.");
            return;
        }
        let parsed;
        try { parsed = new URL(candidate); }
        catch { setWosError("Enter a valid login URL beginning with https://"); return; }
        if (parsed.protocol !== "https:") {
            setWosError("For security, the institutional login URL must use HTTPS.");
            return;
        }
        try { localStorage.setItem("research-agent-wos-login-url", parsed.href); } catch { /* Storage may be disabled. */ }
        window.open(parsed.href, "_blank", "noopener,noreferrer");
        setWosError("");
    }

    async function runWosImportReview() {
        if (!wosQuestion.trim() || !wosExportFile) {
            setWosError("Enter a research question and select a Web of Science export file.");
            return;
        }
        setWosLoading(true);
        setWosProgress(0);
        setWosProgressMessage("Uploading export file…");
        setWosError("");
        setWosResult(null);
        try {
            const form = new FormData();
            form.append("question", wosQuestion.trim());
            form.append("file", wosExportFile, wosExportFile.name);
            // XMLHttpRequest provides real upload progress. The API currently does not
            // expose analysis-stage progress, so we show an indeterminate analysis stage
            // rather than inventing a percentage for work happening on the server.
            const payload = await new Promise((resolve, reject) => {
                const xhr = new XMLHttpRequest();
                xhr.open("POST", "/api/research/wos/import-review");
                xhr.upload.onprogress = event => {
                    if (event.lengthComputable) setWosProgress(Math.min(100, Math.round(event.loaded / event.total * 100)));
                };
                xhr.upload.onload = () => setWosProgressMessage("Upload complete. Analyzing records…");
                xhr.onerror = () => reject(new Error("Network error while uploading the Web of Science export."));
                xhr.onabort = () => reject(new Error("Web of Science import was cancelled."));
                xhr.onload = () => {
                    let data = {};
                    try { data = xhr.responseText ? JSON.parse(xhr.responseText) : {}; }
                    catch { data = { detail: xhr.responseText }; }
                    if (xhr.status < 200 || xhr.status >= 300) reject(new Error(data.detail || data.title || data.error || "Web of Science export analysis failed."));
                    else resolve(data);
                };
                xhr.send(form);
            });
            setWosProgress(100);
            setWosProgressMessage("Analysis complete.");
            setWosResult(payload);
            try {
                await saveLiteratureReviewHistory("wos-literature-review", wosQuestion.trim(), payload);
            } catch (historyError) {
                setWosError(`Review completed, but saving to history failed: ${historyError.message}`);
            }
        } catch (error) {
            setWosError(typeof error.message === "string" ? error.message : "Web of Science export analysis failed.");
        } finally {
            setWosLoading(false);
        }
    }

    async function downloadOverviewDocx(filename, markdown, title, metadata = [], references = []) {
        const lines = String(markdown || "").replace(/\r/g, "").split("\n");
        const children = [new Paragraph({ text: title || "Literature Review", heading: HeadingLevel.TITLE })];
        for (const item of metadata.filter(Boolean)) children.push(new Paragraph({ text: String(item), spacing: { after: 120 } }));
        if (metadata.some(Boolean)) children.push(new Paragraph({ text: "" }));
        for (const rawLine of lines) {
            const line = rawLine.trim();
            if (!line) { children.push(new Paragraph({ text: "" })); continue; }
            const clean = line.replace(/\*\*(.*?)\*\*/g, "$1").replace(/\*(.*?)\*/g, "$1").replace(/`([^`]+)`/g, "$1");
            const heading = clean.match(/^(#{1,6})\s+(.+)$/);
            if (heading) {
                const level = Math.min(heading[1].length, 3);
                const headingLevel = level === 1 ? HeadingLevel.HEADING_1 : level === 2 ? HeadingLevel.HEADING_2 : HeadingLevel.HEADING_3;
                children.push(new Paragraph({ text: heading[2], heading: headingLevel, spacing: { before: 200, after: 100 } }));
            } else if (/^[-*+]\s+/.test(clean)) {
                children.push(new Paragraph({ text: `• ${clean.replace(/^[-*+]\s+/, "")}`, spacing: { after: 80 } }));
            } else if (/^\d+[.)]\s+/.test(clean)) {
                children.push(new Paragraph({ text: clean, spacing: { after: 80 } }));
            } else {
                const runs = [];
                const citationPattern = /\[(\d+(?:\s*,\s*\d+)*)\]/g;
                let lastIndex = 0;
                let match;
                while ((match = citationPattern.exec(clean)) !== null) {
                    if (match.index > lastIndex) runs.push(new TextRun(clean.slice(lastIndex, match.index)));
                    const citationNumbers = match[1].split(",").map(x => Number(x.trim())).filter(n => Number.isInteger(n) && n > 0 && n <= references.length);
                    if (citationNumbers.length) {
                        citationNumbers.forEach((number, index) => {
                            if (index) runs.push(new TextRun(", "));
                            const url = getWosReferenceUrl(references[number - 1]);
                            const citationRun = new TextRun({ text: `[${number}]`, style: "Hyperlink" });
                            runs.push(url ? new ExternalHyperlink({ link: url, children: [citationRun] }) : new TextRun(`[${number}]`));
                        });
                    } else {
                        runs.push(new TextRun(match[0]));
                    }
                    lastIndex = citationPattern.lastIndex;
                }
                if (lastIndex < clean.length) runs.push(new TextRun(clean.slice(lastIndex)));
                children.push(new Paragraph({ children: runs.length ? runs : [new TextRun(clean)], spacing: { after: 120 } }));
            }
        }
        if (references.length) {
            children.push(new Paragraph({ text: "References", heading: HeadingLevel.HEADING_1, spacing: { before: 300, after: 140 } }));
            references.forEach((record, index) => {
                const isPdfSource = record?.sourceKind === "pdf" || Boolean(record?.filename);
                const referenceText = isPdfSource
                    ? getPdfReference(record, index).replace(/^\d+\.\s*/, "")
                    : getWosReference(record, index).replace(/^\d+\.\s*/, "");
                const url = getWosReferenceUrl(record);
                const doiOrUrl = record?.doi ? `https://doi.org/${normalizeDoi(record.doi)}` : (record?.url || "");
                const lineRuns = [new TextRun(`${index + 1}. ${referenceText}`)];
                if (url && doiOrUrl && !referenceText.includes(doiOrUrl)) {
                    lineRuns.push(new TextRun(" "));
                    lineRuns.push(new ExternalHyperlink({ link: url, children: [new TextRun({ text: doiOrUrl, style: "Hyperlink" })] }));
                }
                children.push(new Paragraph({ children: lineRuns, spacing: { after: 100 } }));
            });
        }
        const doc = new Document({ styles: DOCX_SHARED_STYLES, sections: [{ properties: {}, children }] });
        const blob = await Packer.toBlob(doc);
        // Delay revocation so browsers finish reading the generated ZIP/OOXML blob.
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 10000);
    }

    async function saveLiteratureReviewHistory(recordType, question, result) {
        const response = await fetch("/api/research/literature-review/history", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ recordType, question, result })
        });
        if (!response.ok) {
            const responseText = await response.text().catch(() => "");
            let message = responseText;
            try {
                const body = responseText ? JSON.parse(responseText) : null;
                message = body?.detail || body?.error || body?.message || body?.title || responseText;
            } catch { /* response is plain text */ }
            throw new Error(typeof message === "string" && message.trim()
                ? message
                : `The review was generated, but could not be saved to history (HTTP ${response.status}).`);
        }
        await loadAnalysisHistory();
        return response.json();
    }

    const displayedAnalysisHistory = analysisHistory
        .filter(analysis =>
            !showFavoritesOnly ||
            analysis.isFavorite
        )
        .sort((a, b) => {

            // Favorites first
            if (
                Boolean(a.isFavorite) !==
                Boolean(b.isFavorite)
            ) {
                return a.isFavorite ? -1 : 1;
            }

            // Within each group, newest first
            return new Date(b.createdAt) -
                new Date(a.createdAt);
        });


    /*MAIN APPLICATION JSX*/

    return (
        <div className="app">

            {showHelp ? (
                <div className="help-page">

                    <button
                        type="button"
                        className="app-button-back"
                        onClick={() => setShowHelp(false)}
                    >
                        ← Back to Research
                    </button>

                    <ScientificResearchAgentHelp />

                </div>
            ) : (


                <>
                    {/* HEADER */}
                    <header className="app-header">
                        <div className="app-header-title">
                            <span className="app-logo" aria-hidden="true">
                                <i className="bi bi-journal-text"></i>
                            </span>
                            <h1>Scientific Research Agent</h1>
                        </div>

                        <p className="app-header-subtitle">
                            Search scientific literature from Zotero and PubMed, critically evaluate the evidence, synthesize knowledge, and more...
                        </p>
                        <div className="app-header-credits">
                            <span>
                                Developed by <strong>Pavel Rossner</strong>
                            </span>
                            <span className="credits-separator">·</span>
                            <span>
                                Original concept by <strong>Ben Ranš</strong>
                            </span>
                            <span className="credits-separator">·</span>
                            <span className="credits-year">2026</span>
                        </div>
                    </header>
                    {/* ========================================= */}
                    {/* OPENAI SETTINGS */}
                    {/* ========================================= */}
                    <section className="settings-section">

                        <div className="settings-header-row">

                            <button
                                type="button"
                                className="settings-toggle"
                                onClick={() =>
                                    setShowApiKeySettings(
                                        !showApiKeySettings
                                    )
                                }
                            >
                                <span className="settings-title">
                                    <i className="bi bi-gear" aria-hidden="true"></i>
                                    API Key Settings
                                </span>

                                <span className="settings-status">
                                    {apiKeyStatusLoading
                                        ? "Checking..."
                                        : apiKeyConfigured
                                            ? "✓ Configured"
                                            : "Not configured"}
                                </span>

                                <span className="settings-arrow">
                                    {showApiKeySettings
                                        ? "▲"
                                        : "▼"}
                                </span>
                            </button>

                            {/* HELP */}
                            <button
                                type="button"
                                className="help-button"
                                onClick={() => setShowHelp(true)}
                                title="Open User Guide"
                            >
                                ?
                            </button>

                        </div>



                        {showApiKeySettings && (
                            <div className="settings-content">
                                <div className="api-key-input-row">
                                    <input
                                        id="openai-api-key"
                                        type="password"
                                        value={openAiApiKey}
                                        onChange={event => {
                                            setOpenAiApiKey(
                                                event.target.value
                                            );
                                            setApiKeySaved(false);
                                            setApiKeyError("");
                                        }}
                                        placeholder="Enter your OpenAI API key"
                                        disabled={apiKeySaving}
                                    />
                                    <button
                                        type="button"
                                        onClick={saveOpenAiApiKey}
                                        disabled={
                                            apiKeySaving ||
                                            !openAiApiKey.trim()
                                        }
                                    >
                                        {apiKeySaving
                                            ? "Saving..."
                                            : apiKeyConfigured
                                                ? "Replace API Key"
                                                : "Save API Key"}
                                    </button>
                                </div>

                                {apiKeyStatusLoading && (
                                    <p className="api-key-status">
                                        Checking API key configuration...
                                    </p>
                                )}

                                {!apiKeyStatusLoading &&
                                    apiKeyConfigured &&
                                    !apiKeySaved && (
                                        <p className="api-key-configured">
                                            ✓ An OpenAI API key is already configured.
                                        </p>
                                    )}

                                {apiKeySaved && (
                                    <p className="api-key-success">
                                        ✓ API key saved successfully.
                                    </p>
                                )}

                                {apiKeyError && (
                                    <p className="api-key-error">
                                        {apiKeyError}
                                    </p>
                                )}

                                <p className="api-settings-hint">
                                    Your API key is stored locally
                                    and is used only for OpenAI requests.
                                </p>
                            </div>
                        )}
                    </section>

                    <main className="content">

                        {/* =========================================================
                RESEARCH TASK
            ========================================================= */}

                        <section className="research-task-card">
                            <div className="research-task-card-header">
                                <div className="research-task-card-icon">
                                    <span className="app-logo" aria-hidden="true">
                                        <i className="bi bi-journal-text"></i>
                                    </span>
                                </div>

                                <div className="research-task-card-title">
                                    <h2
                                        style={{
                                            margin: "0 0 4px 0",
                                            color: "#183b63",
                                            fontSize: "22px",
                                            fontWeight: "600"
                                        }}
                                    >
                                        Research task
                                    </h2>
                                    <p>
                                        Select the type of research task you want to perform.
                                    </p>
                                </div>
                                <button
                                    className="app-button exit-button"
                                    onClick={exitApplication}
                                >
                                    <i className="bi bi-x-lg" aria-hidden="true"></i>
                                    <span>Exit Application</span>
                                </button>
                            </div>

                            <select
                                id="analysis-mode"
                                className="research-task-card-select"
                                value={analysisMode}
                                onChange={(event) =>
                                    setAnalysisMode(event.target.value)
                                }
                            >
                                <option value="evidence">
                                    Evidence assessment
                                </option>

                                <option value="summary">
                                    Literature summary
                                </option>

                                <option value="writing">
                                    Scientific writing
                                </option>

                                <option value="pdf">
                                    Local PDF Literature Review
                                </option>

                                <option value="wos">
                                    Web of Science Literature Review
                                </option>

                                <option value="grant">
                                    Grant Writing Support
                                </option>

                            </select>

                            <div className="research-task-description">
                                {analysisMode === "evidence" && (
                                    <>
                                        Evaluates evidence for a hypothesis or research question
                                        using a configurable literature search in PubMed and/or Zotero.
                                    </>
                                )}

                                {analysisMode === "summary" && (
                                    <>
                                        Synthesizes the current state of knowledge from a given research topic
                                        using a configurable literature search in PubMed and/or Zotero.
                                    </>
                                )}

                                {analysisMode === "writing" && (
                                    <>
                                        Generates a structured scientific text from a specified
                                        research topic using provided fulltext papers stored in Zotero.
                                    </>
                                )}

                                {analysisMode === "grant" && (
                                    <>
                                        Supports the development of a structured research grant application from a central
                                        hypothesis and supporting scientific material.
                                    </>
                                )}

                                {analysisMode === "pdf" && (
                                    <>
                                        Reviews locally selected PDF articles and synthesizes their findings into a literature overview. Zotero not required.
                                    </>
                                )}

                                {analysisMode === "wos" && (
                                    <>
                                        Imports Web of Science export records and generates an abstract-based literature overview.
                                    </>
                                )}
                            </div>

                        </section>

                        {/* ========================================== */}
                        {/* ANALYSIS HISTORY */}
                        {/* ========================================== */}
                        <section className="research-card history-section">
                            <div
                                className="analysis-history-header"
                                onClick={() => setHistoryExpanded(previous => !previous)}
                                role="button"
                                tabIndex={0}
                                aria-expanded={historyExpanded}
                                onKeyDown={event => {
                                    if (event.key === "Enter" || event.key === " ") {
                                        event.preventDefault();
                                        setHistoryExpanded(previous => !previous);
                                    }
                                }}
                            >
                                <div className="analysis-history-title-group">
                                    <div className="analysis-history-icon">
                                        <i className="bi bi-clock-history" aria-hidden="true"></i>
                                    </div>

                                    <div className="analysis-history-text">
                                        <h2>
                                            Analysis History
                                            <span className="history-chevron">
                                                {historyExpanded ? "⌃" : "⌄"}
                                            </span>
                                        </h2>

                                        <p>Previously completed analyses</p>
                                    </div>
                                </div>

                                <div className="history-header-actions">
                                    <button
                                        className={`app-button ${showFavoritesOnly
                                            ? "favorites-filter active"
                                            : "favorites-filter"
                                            }`}
                                        type="button"
                                        onClick={event => {
                                            event.stopPropagation();
                                            setShowFavoritesOnly(previous => !previous);
                                        }}
                                        title={
                                            showFavoritesOnly
                                                ? "Show all analyses"
                                                : "Show favorite analyses only"
                                        }
                                    >
                                        <>
                                            <i
                                                className={`bi ${showFavoritesOnly ? "bi-star-fill" : "bi-star"}`}
                                                aria-hidden="true"
                                            ></i>
                                            Favorites
                                        </>
                                    </button>

                                    <button
                                        className="app-button app-button-refresh"
                                        type="button"
                                        onClick={event => {
                                            event.stopPropagation();
                                            loadAnalysisHistory();
                                        }}
                                        disabled={historyLoading}
                                    >
                                        {historyLoading ? "Refreshing..." : "Refresh"}
                                    </button>
                                </div>
                            </div>

                            {historyExpanded && (
                                <div className="history-list">

                                    {displayedAnalysisHistory.map(
                                        analysis => (
                                            <div
                                                key={`${analysis.recordType}-${analysis.id}`}
                                                className="history-item"
                                            >
                                                <div className="history-main">
                                                    <h3>
                                                        {analysis.isReanalysis
                                                            ? `Re-analysis: ${getAnalysisTypeLabel(analysis)}`
                                                            : analysis.recordType === "pdf-literature-review" || analysis.analysisMode === "pdf" || analysis.analysisMode === "pdf-literature-review"
                                                                ? "Local PDF Literature Review"
                                                                : analysis.recordType === "wos-literature-review" || analysis.analysisMode === "wos" || analysis.analysisMode === "wos-literature-review"
                                                                    ? "Web of Science Literature Review"
                                                                    : getAnalysisTypeLabel(analysis) === "Unknown"
                                                                        ? "Analysis"
                                                                        : getAnalysisTypeLabel(analysis)}
                                                    </h3>

                                                    <p className="history-question">
                                                        {analysis.question}
                                                    </p>

                                                    <div className="history-details">
                                                        <span>
                                                            Analysis type:
                                                            {" "}
                                                            {getAnalysisTypeLabel(analysis)}
                                                        </span>

                                                        {!analysis.isReanalysis &&
                                                            analysis.searchSource && (
                                                                <span>
                                                                    Source:
                                                                    {" "}
                                                                    {analysis.searchSource}
                                                                </span>
                                                            )}

                                                        <span>
                                                            Created:
                                                            {" "}

                                                            {new Date(
                                                                analysis.createdAt
                                                            ).toLocaleString("cs-CZ", {
                                                                timeZone: "Europe/Prague"
                                                            })}
                                                        </span>

                                                        <span className={analysis.isReanalysis ? "history-status" : ""}>
                                                            Status:
                                                            {" "}
                                                            {analysis.status}
                                                        </span>
                                                    </div>
                                                </div>


                                                <button
                                                    type="button"
                                                    className={
                                                        analysis.isFavorite
                                                            ? "favorite-button is-favorite"
                                                            : "favorite-button"
                                                    }
                                                    onClick={() =>
                                                        toggleFavorite(
                                                            analysis.id,
                                                            analysis.isFavorite
                                                        )
                                                    }
                                                    title={
                                                        analysis.isFavorite
                                                            ? "Remove from favorites"
                                                            : "Add to favorites"
                                                    }
                                                    aria-label={
                                                        analysis.isFavorite
                                                            ? "Remove from favorites"
                                                            : "Add to favorites"
                                                    }
                                                >
                                                    {analysis.isFavorite
                                                        ? <i className="bi bi-star-fill" aria-hidden="true"></i>
                                                        : <i className="bi bi-star" aria-hidden="true"></i>}
                                                </button>

                                                <div className="history-actions">
                                                    <button
                                                        type="button"
                                                        className="load-button"
                                                        onClick={() =>
                                                            loadAnalysis(
                                                                analysis
                                                            )
                                                        }
                                                    >
                                                        Load
                                                    </button>

                                                    <button
                                                        type="button"
                                                        className="delete-button"
                                                        onClick={() =>
                                                            deleteAnalysis(
                                                                analysis
                                                            )
                                                        }
                                                    >
                                                        Delete
                                                    </button>
                                                </div>
                                            </div>
                                        )
                                    )}

                                </div>
                            )
                            }
                        </section>

                        {/* RESEARCH QUESTION */}
                        {!["grant", "pdf", "wos"].includes(analysisMode) && (<section className="research-card">
                            <div className="section-header research-question-header">
                                <div className="section-heading">

                                    <div className="section-icon question-icon">
                                        <i className="bi bi-chat-square-text" aria-hidden="true"></i>
                                    </div>

                                    <div>
                                        <h2
                                            style={{
                                                margin: "0 0 4px 0",
                                                color: "#183b63",
                                                fontSize: "22px",
                                                fontWeight: "600"
                                            }}
                                        >
                                            {analysisMode === "evidence" &&
                                                "Evidence assessment"
                                            }

                                            {analysisMode === "summary" &&
                                                "Literature summary"
                                            }

                                            {analysisMode === "writing" &&
                                                "Scientific writing"
                                            }
                                        </h2>

                                        <p style={{ fontSize: "16px" }}>
                                            {analysisMode === "evidence" &&
                                                "Enter your scientific research question."
                                            }

                                            {analysisMode === "summary" &&
                                                "Enter the research topic for the literature summary."
                                            }

                                            {analysisMode === "writing" &&
                                                "Enter the research topic and the papers to include."
                                            }
                                        </p>
                                    </div>

                                </div>


                                {/* EXPORT BUTTONS */}
                                <div className="export-actions">

                                    <button
                                        className="action-button export-report-button"
                                        onClick={exportAnalysisReport}
                                        disabled={!result}
                                    >
                                        <i className="bi bi-file-earmark-text" aria-hidden="true"></i>
                                        <span>Export Report</span>
                                    </button>

                                    <button
                                        className="action-button export-json-button"
                                        onClick={exportAnalysisJson}
                                        disabled={!result}
                                    >
                                        <i className="bi bi-file-earmark-zip" aria-hidden="true"></i>
                                        <span>Export JSON</span>
                                    </button>

                                    <button
                                        type="button"
                                        className="app-button app-button-clear"
                                        onClick={clearCurrentModule}
                                    >
                                        ↺
                                        <span>
                                            Clear
                                        </span>
                                    </button>

                                </div>

                            </div>


                            {analysisMode === "writing" ? (
                                <>
                                    <div className="research-writing-field"
                                        style={{
                                            marginBottom: "18px"
                                        }}>
                                        <label htmlFor="research-topic">
                                            Research topic
                                        </label>

                                        <input
                                            id="research-topic"
                                            type="text"
                                            value={researchTopic}
                                            onChange={(event) =>
                                                setResearchTopic(
                                                    event.target.value
                                                )
                                            }
                                            placeholder="Enter the scientific research topic..."
                                            style={{
                                                display: "block",
                                                width: "100%",
                                                height: "40px",
                                                boxSizing: "border-box",
                                                padding: "0 12px",
                                                border: "1px solid #cbd5e1",
                                                borderRadius: "6px",
                                                background: "#ffffff",
                                                color: "#243b53",
                                                fontFamily: "inherit",
                                                fontSize: "13px",
                                                marginTop: "10px"
                                            }}
                                        />
                                    </div>

                                    <div className="research-writing-field">
                                        <label htmlFor="writing-papers">
                                            Papers to include
                                        </label>

                                        <textarea
                                            id="writing-papers"
                                            className="research-question-input"
                                            value={question}
                                            style={{
                                                marginTop: "10px"
                                            }}
                                            onChange={(event) =>
                                                setQuestion(
                                                    event.target.value
                                                )
                                            }
                                            placeholder={
                                                "Enter the papers to include, one reference per line, copied from Zotero..."
                                            }
                                            rows="6"
                                        />
                                    </div>
                                </>
                            ) : (
                                <textarea
                                    id="question"
                                    className="research-question-input"
                                    value={question}
                                    onChange={(event) =>
                                        setQuestion(
                                            event.target.value
                                        )
                                    }
                                    placeholder="Enter your scientific research question..."
                                />
                            )}

                        </section>
                        )}

                        {/* SCIENTIFIC WRITING SETTINGS */}
                        {analysisMode === "writing" && (
                            <section className="research-card">

                                <div
                                    style={{
                                        display: "flex",
                                        alignItems: "center",
                                        gap: "14px",
                                        marginBottom: "20px"
                                    }}
                                >

                                    <div
                                        style={{
                                            width: "40px",
                                            height: "40px",
                                            flex: "0 0 40px",
                                            display: "flex",
                                            alignItems: "center",
                                            justifyContent: "center",
                                            borderRadius: "50%",
                                            background: "#eef5ff",
                                            color: "#2468d7",
                                            fontSize: "20px"
                                        }}
                                    >
                                        ⚙
                                    </div>

                                    <div>
                                        <h2
                                            style={{
                                                margin: "0 0 4px 0",
                                                color: "#183b63",
                                                fontSize: "22px",
                                                fontWeight: "600"
                                            }}
                                        >
                                            Scientific writing settings
                                        </h2>

                                        <p
                                            style={{
                                                margin: "0",
                                                color: "#54708c",
                                                fontSize: "13px"
                                            }}
                                        >
                                            Configure the purpose, length and required
                                            structure of the research summary.
                                        </p>
                                    </div>

                                </div>


                                <div
                                    style={{
                                        width: "100%",
                                        boxSizing: "border-box",
                                        display: "flex",
                                        flexDirection: "column",
                                        gap: "18px"
                                    }}
                                >

                                    {/* PURPOSE */}
                                    <div
                                        style={{
                                            width: "100%",
                                            boxSizing: "border-box"
                                        }}
                                    >

                                        <label
                                            htmlFor="research-summary-purpose"
                                            style={{
                                                display: "block",
                                                width: "100%",
                                                margin: "0 0 6px 0",
                                                fontSize: "13px",
                                                fontWeight: "600",
                                                color: "#334e68"
                                            }}
                                        >
                                            Purpose
                                        </label>

                                        <textarea
                                            id="research-summary-purpose"
                                            value={
                                                researchSummaryPurpose
                                            }
                                            onChange={(event) =>
                                                setResearchSummaryPurpose(
                                                    event.target.value
                                                )
                                            }
                                            placeholder={
                                                "Optional. Describe the purpose of the research summary..."
                                            }
                                            rows={3}
                                            style={{
                                                display: "block",
                                                width: "100%",
                                                maxWidth: "100%",
                                                minHeight: "80px",
                                                boxSizing: "border-box",
                                                padding: "10px 12px",
                                                border: "1px solid #cbd5e1",
                                                borderRadius: "6px",
                                                background: "#ffffff",
                                                color: "#243b53",
                                                fontFamily: "inherit",
                                                fontSize: "13px",
                                                resize: "vertical"
                                            }}
                                        />

                                    </div>


                                    {/* WORDS AND PAGES */}
                                    <div
                                        style={{
                                            display: "grid",
                                            gridTemplateColumns:
                                                "minmax(0, 1fr) minmax(0, 1fr)",
                                            gap: "18px",
                                            width: "100%",
                                            boxSizing: "border-box"
                                        }}
                                    >

                                        {/* TARGET WORDS */}
                                        <div
                                            style={{
                                                width: "100%",
                                                boxSizing: "border-box"
                                            }}
                                        >

                                            <label
                                                htmlFor="research-summary-max-words"
                                                style={{
                                                    display: "block",
                                                    width: "100%",
                                                    margin: "0 0 6px 0",
                                                    fontSize: "13px",
                                                    fontWeight: "600",
                                                    color: "#334e68"
                                                }}
                                            >
                                                Target words
                                            </label>

                                            <input
                                                id="research-summary-max-words"
                                                type="number"
                                                min="1"
                                                value={
                                                    researchSummaryTargetWords
                                                }
                                                onChange={(event) =>
                                                    setResearchSummaryTargetWords(
                                                        event.target.value
                                                    )
                                                }
                                                placeholder="Optional"
                                                style={{
                                                    display: "block",
                                                    width: "100%",
                                                    height: "40px",
                                                    boxSizing: "border-box",
                                                    padding: "0 12px",
                                                    border: "1px solid #cbd5e1",
                                                    borderRadius: "6px",
                                                    background: "#ffffff",
                                                    color: "#243b53",
                                                    fontFamily: "inherit",
                                                    fontSize: "13px"
                                                }}
                                            />

                                        </div>


                                        {/* MAXIMUM PAGES */}
                                        <div
                                            style={{
                                                width: "100%",
                                                boxSizing: "border-box"
                                            }}
                                        >

                                            <label
                                                htmlFor="research-summary-max-pages"
                                                style={{
                                                    display: "block",
                                                    width: "100%",
                                                    margin: "0 0 6px 0",
                                                    fontSize: "13px",
                                                    fontWeight: "600",
                                                    color: "#334e68"
                                                }}
                                            >
                                                Target pages
                                            </label>

                                            <input
                                                id="research-summary-max-pages"
                                                type="number"
                                                min="1"
                                                value={
                                                    researchSummaryMaxPages
                                                }
                                                onChange={(event) =>
                                                    setResearchSummaryMaxPages(
                                                        event.target.value
                                                    )
                                                }
                                                placeholder="Optional"
                                                style={{
                                                    display: "block",
                                                    width: "100%",
                                                    height: "40px",
                                                    boxSizing: "border-box",
                                                    padding: "0 12px",
                                                    border: "1px solid #cbd5e1",
                                                    borderRadius: "6px",
                                                    background: "#ffffff",
                                                    color: "#243b53",
                                                    fontFamily: "inherit",
                                                    fontSize: "13px"
                                                }}
                                            />

                                        </div>

                                    </div>


                                    {/* REQUIRED SECTIONS */}
                                    <div
                                        style={{
                                            width: "100%",
                                            boxSizing: "border-box"
                                        }}
                                    >

                                        <label
                                            htmlFor="research-summary-required-sections"
                                            style={{
                                                display: "block",
                                                width: "100%",
                                                margin: "0 0 6px 0",
                                                fontSize: "13px",
                                                fontWeight: "600",
                                                color: "#334e68"
                                            }}
                                        >
                                            Required sections
                                        </label>

                                        <textarea
                                            id="research-summary-required-sections"
                                            value={
                                                researchSummaryRequiredSections
                                            }
                                            onChange={(event) =>
                                                setResearchSummaryRequiredSections(
                                                    event.target.value
                                                )
                                            }
                                            placeholder={
                                                "Optional. Enter the required sections, one per line..."
                                            }
                                            rows={4}
                                            style={{
                                                display: "block",
                                                width: "100%",
                                                maxWidth: "100%",
                                                minHeight: "100px",
                                                boxSizing: "border-box",
                                                padding: "10px 12px",
                                                border: "1px solid #cbd5e1",
                                                borderRadius: "6px",
                                                background: "#ffffff",
                                                color: "#243b53",
                                                fontFamily: "inherit",
                                                fontSize: "13px",
                                                resize: "vertical"
                                            }}
                                        />

                                        <div
                                            style={{
                                                marginTop: "6px",
                                                fontSize: "11px",
                                                lineHeight: "1.4",
                                                color: "#718096"
                                            }}
                                        >
                                            For example: Background, Research programme,
                                            Major findings, Scientific significance,
                                            Future directions.
                                        </div>

                                    </div>

                                </div>

                            </section>
                        )}

                        {/* ================================= */}
                        {/* SCROLL TO TOP */}
                        {/* ================================= */}
                        {showScrollToTop && (
                            <button
                                type="button"
                                className="scroll-to-top-button"
                                onClick={() => {

                                    window.scrollTo({
                                        top: 0,
                                        behavior: "smooth"
                                    });
                                }}
                                aria-label="Scroll to top"
                            >
                                ↑ Top
                            </button>
                        )}


                        {/* =========================================================
                    SEARCH SETTINGS
                    Evidence Assessment and Literature Summary only
                ========================================================= */}

                        {(analysisMode === "evidence" ||
                            analysisMode === "summary") && (

                                <section className="research-card">

                                    <div className="section-header compact-settings-header">

                                        <div className="section-icon settings-icon">
                                            ⚙
                                        </div>

                                        <div>
                                            <h2
                                                style={{
                                                    margin: "0 0 3px 0",
                                                    color: "#183b63",
                                                    fontSize: "20px",
                                                    fontWeight: "600"
                                                }}
                                            >
                                                Search settings
                                            </h2>

                                            <p className="settings-description">
                                                Configure how the literature search will be performed
                                            </p>
                                        </div>

                                    </div>


                                    <div className="settings-grid compact-settings-grid">

                                        {/* SEARCH SOURCE */}
                                        <div className="setting-card compact-setting">

                                            <label
                                                className="setting-label"
                                                htmlFor="search-source"
                                            >
                                                Search source
                                            </label>

                                            <select
                                                id="search-source"
                                                className="setting-select"
                                                value={searchSource}
                                                onChange={(e) =>
                                                    setSearchSource(e.target.value)
                                                }
                                                title="Choose where to search for scientific literature"
                                            >
                                                <option value="both">
                                                    Zotero + PubMed
                                                </option>

                                                <option value="zotero">
                                                    Zotero only
                                                </option>

                                                <option value="pubmed">
                                                    PubMed only
                                                </option>
                                            </select>

                                        </div>


                                        {/* SEARCH QUERIES */}
                                        <div className="setting-card compact-setting">

                                            <label
                                                className="setting-label"
                                                htmlFor="search-query-limit"
                                            >
                                                Search queries
                                            </label>

                                            <input
                                                id="search-query-limit"
                                                type="number"
                                                className="setting-input"
                                                min="1"
                                                max="20"
                                                value={queryLimit}
                                                onChange={(e) =>
                                                    setQueryLimit(
                                                        Number(e.target.value)
                                                    )
                                                }
                                                title="Maximum number of search queries to generate"
                                            />

                                        </div>


                                        {/* PAPERS PER QUERY */}
                                        <div className="setting-card compact-setting">

                                            <label
                                                className="setting-label"
                                                htmlFor="papers-per-query"
                                            >
                                                Papers per query
                                            </label>

                                            <input
                                                id="papers-per-query"
                                                type="number"
                                                className="setting-input"
                                                min="1"
                                                max="100"
                                                value={papersPerQuery}
                                                onChange={(e) =>
                                                    setPapersPerQuery(
                                                        Number(e.target.value)
                                                    )
                                                }
                                                title="Maximum number of papers to retrieve per query"
                                            />

                                        </div>


                                        {/* MAXIMUM TOTAL PAPERS */}
                                        <div className="setting-card compact-setting">

                                            <label
                                                className="setting-label"
                                                htmlFor="max-total-papers"
                                            >
                                                Maximum total papers
                                            </label>

                                            <input
                                                id="max-total-papers"
                                                type="number"
                                                className="setting-input"
                                                min="1"
                                                max="500"
                                                value={maxTotalPapers}
                                                onChange={(e) =>
                                                    setMaxTotalPapers(
                                                        Number(e.target.value)
                                                    )
                                                }
                                                title="Maximum total number of papers across all queries"
                                            />

                                        </div>
                                    </div>

                                    {/* SEARCH SOURCE INFORMATION */}
                                    <div className="search-source-info">
                                        <i className="bi bi-info-circle-fill"></i>

                                        <div>
                                            {searchSource === "zotero" && (
                                                <>
                                                    <strong>Zotero:</strong>{" "}
                                                    Available PDF full texts are retrieved and analyzed.
                                                    Papers without readable PDF attachments are excluded.
                                                </>
                                            )}

                                            {searchSource === "pubmed" && (
                                                <>
                                                    <strong>PubMed:</strong>{" "}
                                                    Analysis is based on abstracts and bibliographic
                                                    metadata, not full-text articles.
                                                </>
                                            )}

                                            {searchSource === "both" && (
                                                <>
                                                    <strong>Zotero + PubMed:</strong>{" "}
                                                    Available Zotero PDF full texts are retrieved and
                                                    analyzed; PubMed contributes abstracts and
                                                    bibliographic metadata.
                                                    Zotero papers without readable PDF attachments
                                                    are excluded.
                                                </>
                                            )}
                                        </div>
                                    </div>

                                </section>
                            )}

                        <style>{`
                            .task-module-card { margin-bottom: 24px; }
                            .task-module-title { margin: 0 0 14px !important; padding: 0 !important; border: 0 !important; color: #183b63; font-size: 22px; line-height: 1.35; font-weight: 600; }
                            .task-module-card > p { margin: 0 0 16px; color: #334155; line-height: 1.55; }
                            .task-field-label { display: block; margin: 0 0 7px; color: #183b63; font-size: 14px; font-weight: 600; }
                            .task-field-control { display: block; width: 100%; box-sizing: border-box; min-width: 0; padding: 11px 13px; border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; color: #0f172a; font: inherit; line-height: 1.45; }
                            .task-field-control:focus { outline: none; border-color: #2563eb; box-shadow: 0 0 0 3px rgba(37,99,235,.13); }
                            textarea.task-field-control { min-height: 80px; resize: vertical; margin-bottom: 17px; }
                            .task-file-panel, .task-subpanel { padding: 16px; border: 1px solid #d7e1ef; border-radius: 9px; background: #f8fafc; }
                            .task-file-panel { display: grid; gap: 16px; margin: 0 0 18px; }
                            .task-file-field { min-width: 0; }
                            .task-file-input { display: block; width: 100%; box-sizing: border-box; padding: 9px 10px; border: 1px solid #cbd5e1; border-radius: 7px; background: white; color: #334155; }
                            .task-file-input::file-selector-button { margin-right: 10px; padding: 7px 12px; border: 1px solid #cbd5e1; border-radius: 6px; background: #e8eef7; color: #183b63; font: inherit; font-weight: 600; cursor: pointer; }
                            .task-subpanel { margin-bottom: 18px; }
                            .task-subpanel h3 { margin: 0 0 7px; color: #183b63; font-size: 16px; }
                            .task-subpanel p { margin: 0 0 12px; color: #475569; font-size: 13px; line-height: 1.5; }
                            .task-login-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
                            .task-login-row .task-field-control { flex: 1 1 360px; }
                            .task-login-row button { white-space: nowrap; }
                            .task-export-label { margin-top: 2px; }
                            .task-upload-panel { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 11px; border: 1px solid #cbd8ea; border-radius: 8px; background: #f8fafc; margin-bottom: 10px; }
                            .task-browse-button { display: inline-block; cursor: pointer; padding: 8px 14px; border-radius: 7px; background: #e8eef7; color: #183b63; border: 1px solid #cbd5e1; font-weight: 600; margin: 0; }
                            .task-browse-button:hover { background: #dce7f6; }
                            .task-browse-button.is-disabled { cursor: not-allowed; opacity: .6; }
                            @media (max-width: 640px) { .task-module-card { padding: 20px !important; } .task-login-row button { width: 100%; } }
                            .search-source-info {
                                display: flex;
                                align-items: center;
                                gap: 12px;

                                margin-top: 16px;
                                padding: 12px 15px;

                                background: #edf5fd;
                                border: 1px solid #d5e6f7;
                                border-radius: 8px;

                                color: #315777;
                                font-size: 13px;
                                line-height: 1.55;
                            }

                            .search-source-info i {
                                display: flex;
                                align-items: center;
                                justify-content: center;

                                width: 24px;
                                min-width: 24px;

                                color: #3478b8;
                                font-size: 18px;
                            }

                            .search-source-info strong {
                                color: #214e75;
                                font-weight: 600;
                            }
                        `}</style>

                        {/* Additional research task forms */}
                        {analysisMode === "pdf" && (
                            <section className="research-card research-form task-module-card">
                                <h2 className="task-module-title">Local PDF Literature Review</h2>
                                <p>Select a folder of research articles or choose individual PDF files. The application extracts available text, summarizes each article, and synthesizes a literature overview. Scanned/image-only PDFs require OCR.</p>
                                <label className="task-field-label" htmlFor="pdf-review-question">Research question or topic</label>
                                <textarea className="task-field-control" id="pdf-review-question" rows={3} value={pdfReviewQuestion} onChange={e => setPdfReviewQuestion(e.target.value)} placeholder="e.g. What are the immunological effects of chronic exposure to air pollutants?" />
                                <div className="task-file-panel">
                                    <div className="task-file-field">
                                        <label className="task-field-label" htmlFor="pdf-review-folder">Select a folder containing PDFs</label>
                                        <input className="task-file-input" id="pdf-review-folder" type="file" accept="application/pdf,.pdf" multiple webkitdirectory="" disabled={pdfReviewLoading} onChange={e => setPdfReviewFiles(Array.from(e.target.files || []).filter(f => f.name.toLowerCase().endsWith(".pdf")))} />
                                    </div>
                                    <div className="task-file-field">
                                        <label className="task-field-label" htmlFor="pdf-review-files">Or select individual PDF files</label>
                                        <input className="task-file-input" id="pdf-review-files" aria-label="Select individual PDF files" type="file" accept="application/pdf,.pdf" multiple disabled={pdfReviewLoading} onChange={e => setPdfReviewFiles(Array.from(e.target.files || []))} />
                                    </div>
                                </div>
                                <p>{pdfReviewFiles.length} PDF file(s) selected{pdfReviewFiles.length ? `: ${pdfReviewFiles.slice(0, 5).map(f => f.name).join(", ")}${pdfReviewFiles.length > 5 ? " …" : ""}` : "."}</p>
                                <div className="pdf-writing-settings">
                                    <h3>Literature overview settings</h3>

                                    <p className="pdf-settings-description">
                                        Configure the desired length and structure of the final literature overview.
                                    </p>

                                    <div className="pdf-settings-grid">
                                        <div className="task-file-field">
                                            <label
                                                className="task-field-label"
                                                htmlFor="pdf-target-words"
                                            >
                                                Target words
                                            </label>

                                            <input
                                                className="task-field-control"
                                                id="pdf-target-words"
                                                type="number"
                                                min="1"
                                                value={pdfTargetWords}
                                                onChange={event => setPdfTargetWords(event.target.value)}
                                                placeholder="Optional"
                                                disabled={pdfReviewLoading}
                                            />
                                        </div>

                                        <div className="task-file-field">
                                            <label
                                                className="task-field-label"
                                                htmlFor="pdf-target-pages"
                                            >
                                                Target pages
                                            </label>

                                            <input
                                                className="task-field-control"
                                                id="pdf-target-pages"
                                                type="number"
                                                min="1"
                                                value={pdfTargetPages}
                                                onChange={event => setPdfTargetPages(event.target.value)}
                                                placeholder="Optional"
                                                disabled={pdfReviewLoading}
                                            />
                                        </div>
                                    </div>

                                    <div className="task-file-field pdf-required-sections">
                                        <label
                                            className="task-field-label"
                                            htmlFor="pdf-required-sections"
                                        >
                                            Required sections
                                        </label>

                                        <textarea
                                            className="task-field-control"
                                            id="pdf-required-sections"
                                            rows={4}
                                            value={pdfRequiredSections}
                                            onChange={event => setPdfRequiredSections(event.target.value)}
                                            disabled={pdfReviewLoading}
                                        />

                                        <small>Enter each section on a separate line.</small>
                                    </div>
                                </div>
                                <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginTop: 18 }}>
                                    <button type="button" onClick={runPdfLiteratureReview} disabled={pdfReviewLoading}>{pdfReviewLoading ? "Analyzing PDFs…" : "Generate literature overview"}</button>
                                    {pdfReviewLoading && <button type="button" onClick={stopPdfLiteratureReview} style={{ background: "#b91c1c", color: "white", border: "none", borderRadius: 6, padding: "10px 16px", cursor: "pointer" }}>Stop analysis</button>}
                                </div>
                                {pdfReviewLoading && pdfReviewProgress && <div aria-live="polite" style={{ marginTop: 14 }}><p style={{ marginBottom: 8 }}>{pdfReviewProgress.message}</p><progress value={pdfReviewProgress.percent || 0} max="100" style={{ width: "100%", height: 12 }} /> <small>{pdfReviewProgress.percent || 0}%</small></div>}
                                {pdfReviewError && <p className="error" role="alert">{pdfReviewError}</p>}
                                {pdfReviewResult && <div className="results" style={{ marginTop: 24 }}>
                                    <h3>Literature overview</h3>
                                    <ReactMarkdown>{linkifyPdfCitations(pdfReviewResult.overview || "No overview was returned.", pdfReviewResult.articles || [])}</ReactMarkdown>
                                    {pdfReviewResult.articles?.length > 0 && <>
                                        <h3 id="pdf-references" style={{ marginTop: 28, marginBottom: 14 }}>References</h3>
                                        <ol style={{ paddingLeft: 28, margin: 0 }}>
                                            {pdfReviewResult.articles.map((a, i) => {
                                                const details = getPdfBibliographicDetails(a);
                                                const filename = a.filename || `Source PDF ${i + 1}`;
                                                const fullReference = details.reference || filename;
                                                return <li id={`pdf-reference-${i + 1}`} key={`${filename}-${i}`} style={{ scrollMarginTop: 24, marginBottom: 14, padding: "12px 14px", border: "1px solid #dbe3ee", borderRadius: 8, background: "#f8fafc", lineHeight: 1.5 }}>
                                                    <div style={{
                                                        color: "#172033",
                                                        fontWeight: 500,
                                                        lineHeight: 1.6
                                                    }}>
                                                        {fullReference}
                                                    </div>

                                                    {details.url && (
                                                        <div style={{ marginTop: 5 }}>
                                                            <a
                                                                href={details.url}
                                                                target="_blank"
                                                                rel="noopener noreferrer"
                                                                style={{
                                                                    color: "#075fc7",
                                                                    textDecoration: "underline",
                                                                    overflowWrap: "anywhere"
                                                                }}
                                                            >
                                                                {details.doi
                                                                    ? `https://doi.org/${details.doi}`
                                                                    : details.url}
                                                            </a>
                                                        </div>
                                                    )}

                                                    <div style={{
                                                        color: "#64748b",
                                                        fontSize: 13,
                                                        marginTop: 8,
                                                        paddingTop: 6,
                                                        borderTop: "1px solid #e2e8f0",
                                                        overflowWrap: "anywhere"
                                                    }}>
                                                        <strong>Source PDF:</strong> {filename}
                                                        {a.pages ? ` (${a.pages} pages)` : ""}
                                                    </div>

                                                    {a.warning && (
                                                        <div style={{
                                                            color: "#92400e",
                                                            fontSize: 13,
                                                            marginTop: 4
                                                        }}>
                                                            {a.warning}
                                                        </div>
                                                    )}
                                                </li>;
                                            })}
                                        </ol>
                                    </>}
                                    <button type="button" onClick={() => downloadOverviewDocx(`pdf-literature-overview-${new Date().toISOString().slice(0, 10)}.docx`, pdfReviewResult.overview, "Local PDF Literature Review", [`Research question: ${pdfReviewQuestion.trim()}`, `PDF files processed: ${pdfReviewResult.articles?.length ?? 0}`], (pdfReviewResult.articles || []).map((article, index) => ({ ...article, sourceKind: "pdf", referenceNumber: index + 1 })))}>Export overview to Word (.docx)</button>
                                </div>}
                            </section>
                        )}

                        {analysisMode === "wos" && (
                            <section className="research-card research-form task-module-card">
                                <h2 className="task-module-title">Web of Science Literature Review</h2>
                                <div style={{ marginBottom: 20, padding: 16, border: "1px solid #d7dee8", borderRadius: 10, background: "#f8fafc" }}>
                                    <h3 style={{ margin: "0 0 8px" }}>Institutional Web of Science access</h3>
                                    <p style={{ margin: "0 0 12px", color: "#475569" }}>Enter your institution's login/proxy URL. It is saved in this browser for convenience; your password is never requested or stored by Research Agent.</p>
                                    <label htmlFor="wos-login-url" style={{ display: "block", marginBottom: 6, fontWeight: 600 }}>Institutional login URL</label>
                                    <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                                        <input id="wos-login-url" type="url" value={wosLoginUrl} onChange={e => setWosLoginUrl(e.target.value)} placeholder="https://your-institution-proxy.example/login…" style={{ flex: "1 1 360px", minWidth: 0, boxSizing: "border-box", padding: "10px 12px", border: "1px solid #cbd5e1", borderRadius: 7, background: "white" }} />
                                        <button type="button" onClick={openWosInstitutionalLogin} style={{ whiteSpace: "nowrap" }}>Save and open login</button>
                                    </div>
                                </div>
                                <label htmlFor="wos-question">Research question or topic</label>
                                <textarea id="wos-question" rows={3} value={wosQuestion} onChange={e => setWosQuestion(e.target.value)} placeholder="Enter the question you want the Web of Science records to address" />
                                <label htmlFor="wos-export-file" style={{ display: "block", marginTop: 16, marginBottom: 8 }}>Import Web of Science export (RIS, CSV, TXT or TSV)</label>
                                <div className="task-upload-panel">
                                    <input id="wos-export-file" type="file" accept=".ris,.csv,.txt,.tsv" disabled={wosLoading} onChange={e => setWosExportFile(e.target.files?.[0] || null)} style={{ position: "absolute", width: 1, height: 1, opacity: 0, overflow: "hidden", clip: "rect(0,0,0,0)" }} />
                                    <label htmlFor="wos-export-file" className={`task-browse-button${wosLoading ? " is-disabled" : ""}`}>Browse files</label>
                                    <span style={{ color: wosExportFile ? "#0f172a" : "#64748b", overflowWrap: "anywhere" }}>{wosExportFile ? `${wosExportFile.name} (${(wosExportFile.size / 1024).toFixed(1)} KB)` : "No file selected"}</span>
                                </div>
                                <p>Export records from the Web of Science website, ideally including full record and abstract fields.</p>
                                <button type="button" onClick={runWosImportReview} disabled={wosLoading}>{wosLoading ? "Analyzing export…" : "Generate abstract-based overview"}</button>
                                {wosLoading && <div aria-live="polite" style={{ marginTop: 16, padding: 12, border: "1px solid #dbeafe", borderRadius: 8, background: "#eff6ff" }}>
                                    <div style={{ display: "flex", justifyContent: "space-between", gap: 12, marginBottom: 8 }}><strong>{wosProgressMessage || "Processing…"}</strong><strong>{wosProgress}%</strong></div>
                                    <div role="progressbar" aria-label="Web of Science export upload progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={wosProgress} style={{ height: 12, borderRadius: 999, overflow: "hidden", background: "#dbeafe" }}><div style={{ width: `${wosProgress}%`, height: "100%", background: "#2563eb", transition: "width 150ms linear" }} /></div>
                                    {wosProgress >= 100 && <small style={{ display: "block", marginTop: 7, color: "#475569" }}>The percentage indicates file upload completion. The server-side analysis may continue after upload reaches 100%.</small>}
                                </div>}
                                {wosError && <p className="error" role="alert">{wosError}</p>}
                                {wosResult && <div className="results" style={{ marginTop: 24 }}>
                                    <h3>Literature overview</h3>
                                    <p>Records imported: {wosResult.recordCount}; records with abstracts: {wosResult.abstractCount}.</p>
                                    <p>{wosResult.note}</p>
                                    <ReactMarkdown
                                        remarkPlugins={[remarkGfm]}
                                    >
                                        {linkifyWosCitations(
                                            wosResult.overview || "No overview was returned.",
                                            wosResult.records || []
                                        )}
                                    </ReactMarkdown>
                                    {wosResult.records?.length > 0 && <><h3 id="wos-references">References</h3><ol>{wosResult.records.map((r, i) => <li id={`wos-reference-${i + 1}`} key={`${r.doi || r.title}-${i}`} style={{ marginBottom: 8 }}><span>{[r.authors, r.year ? `(${r.year})` : "", r.title, r.journal].filter(Boolean).join(". ")}</span>{r.doi ? <>. <a href={`https://doi.org/${normalizeDoi(r.doi)}`} target="_blank" rel="noreferrer">https://doi.org/{normalizeDoi(r.doi)}</a></> : r.url ? <>. <a href={r.url} target="_blank" rel="noreferrer">{r.url}</a></> : "."}</li>)}</ol></>}
                                    <button type="button" onClick={() => downloadOverviewDocx(`wos-literature-overview-${new Date().toISOString().slice(0, 10)}.docx`, wosResult.overview, "Web of Science Literature Review", [`Research question: ${wosQuestion.trim()}`, `Records imported: ${wosResult.recordCount ?? 0}`, `Records with abstracts: ${wosResult.abstractCount ?? 0}`], wosResult.records || [])}>Export overview to Word (.docx)</button>
                                </div>}
                            </section>
                        )}


                        {/* =========================================================
                    RESEARCH TASK / ACTION
                    Visible for all four modules
                ========================================================= */}

                        <div className="analyze-section">

                            {/* ANALYZE / GENERATE BUTTON */}

                            {!["grant", "pdf", "wos"].includes(analysisMode) && (

                                <button
                                    type="button"
                                    className="analyze-button"
                                    onClick={
                                        analysisMode === "writing"
                                            ? generateResearchSummary
                                            : analyzeResearch
                                    }
                                >

                                    <span className="button-icon">
                                        <i className="bi bi-search" aria-hidden="true"></i>
                                    </span>

                                    {analysisMode === "writing"
                                        ? "Generate Research Summary"
                                        : analysisMode === "summary"
                                            ? "Summarize Scientific Literature"
                                            : "Analyze Scientific Evidence"
                                    }
                                </button>
                            )}

                            {error && analysisMode !== "writing" && (
                                <div
                                    className="research-summary-error"
                                    role="alert"
                                    style={{ marginTop: "14px" }}
                                >
                                    <span className="research-summary-error-icon">
                                        ⚠
                                    </span>

                                    <div className="research-summary-error-message">
                                        {error}
                                    </div>
                                </div>
                            )}

                            {/* SCIENTIFIC WRITING PROGRESS */}

                            {researchSummaryError && (
                                <div className="research-summary-error" role="alert">
                                    <span className="research-summary-error-icon">⚠</span>

                                    <div>
                                        <strong>Research summary could not be completed</strong>

                                        <div className="research-summary-error-message">
                                            {researchSummaryError}
                                        </div>
                                    </div>
                                </div>
                            )}

                            {analysisMode === "writing" &&
                                researchSummaryLoading && (

                                    <div
                                        style={{
                                            marginTop: "18px",
                                            padding: "18px 20px",
                                            background: "#f8fafc",
                                            border: "1px solid #d8e0ea",
                                            borderRadius: "8px"
                                        }}
                                    >

                                        <div
                                            style={{
                                                fontSize: "16px",
                                                fontWeight: 600,
                                                marginBottom: "16px"
                                            }}
                                        >
                                            Generating Scientific Research Summary
                                        </div>


                                        <div
                                            style={{
                                                display: "flex",
                                                justifyContent: "space-between",
                                                alignItems: "center",
                                                marginBottom: "8px",
                                                fontSize: "14px"
                                            }}
                                        >

                                            <span>
                                                {researchSummaryProgress?.message ||
                                                    "Preparing research summary..."}
                                            </span>

                                            <strong>
                                                {researchSummaryProgress?.percent || 0}%
                                            </strong>

                                        </div>


                                        <div
                                            style={{
                                                width: "100%",
                                                height: "10px",
                                                background: "#e2e8f0",
                                                borderRadius: "5px",
                                                overflow: "hidden"
                                            }}
                                        >

                                            <div
                                                style={{
                                                    width: `${researchSummaryProgress?.percent || 0
                                                        }%`,
                                                    height: "100%",
                                                    background: "#2468d7",
                                                    borderRadius: "5px",
                                                    transition: "width 0.4s ease"
                                                }}
                                            />

                                        </div>

                                    </div>
                                )}


                            {/* SCIENTIFIC WRITING NOTE */}

                            {analysisMode === "writing" &&
                                !researchSummaryLoading && (

                                    <div className="analysis-note">

                                        <span>
                                            The system will read the complete selected
                                            Zotero papers, analyze their scientific
                                            content, and synthesize the findings into a
                                            coherent research summary.
                                        </span>

                                    </div>
                                )}

                        </div>

                        {/* LOADING */}
                        {loading && (
                            <div className="loading">
                                <h2>
                                    <span className="app-logo" aria-hidden="true">
                                        <i className="bi bi-journal-text"></i>
                                    </span>
                                    Scientific analysis in progress
                                </h2>

                                {analysisProgress ? (
                                    <div className="analysis-progress">
                                        <p className="progress-message">
                                            {analysisProgress.message}
                                        </p>

                                        {analysisProgress.current &&
                                            analysisProgress.total && (
                                                <p className="progress-detail">
                                                    Step{" "}
                                                    {analysisProgress.current}
                                                    {" "}
                                                    of{" "}
                                                    {analysisProgress.total}
                                                </p>
                                            )
                                        }

                                        <div className="progress-bar-container">
                                            <div
                                                className="progress-bar"
                                                style={{
                                                    width:
                                                        `${analysisProgress.percent || 0
                                                        }%`
                                                }}
                                            />
                                        </div>

                                        <div className="progress-percent">
                                            {analysisProgress.percent || 0}%
                                        </div>
                                    </div>
                                ) : (
                                    <>
                                        <p>
                                            Starting scientific analysis...
                                        </p>

                                        <div className="spinner" />
                                    </>
                                )}
                            </div>
                        )}

                        {loading && currentJobId && (
                            <div className="stop-analysis-container">
                                <button
                                    type="button"
                                    className="stop-analysis-button"
                                    onClick={stopAnalysis}
                                >
                                    {analysisType === "reanalysis"
                                        ? "Stop Re-analysis"
                                        : "Stop Analysis"}
                                </button>
                            </div>
                        )}


                        {/* RESULTS */}
                        {/* Scientific Writing result */}
                        {analysisMode === "writing" &&
                            researchSummary &&
                            renderResearchSummaryResult()}

                        {analysisMode === "grant" && (
                            <div className="grant-proposal-module">
                                {/* ===================================================== */}
                                {/* GRANT PROPOSAL GENERATOR */}
                                {/* ===================================================== */}
                                <section className="grant-generator-card">

                                    {/* HEADER */}
                                    <div className="grant-generator-header">
                                        <div className="grant-generator-header-main">
                                            <div className="grant-generator-icon">
                                                <i className="bi bi-stars" aria-hidden="true"></i>
                                            </div>
                                            <div>
                                                <h2
                                                    style={{
                                                        margin: "0 0 4px 0",
                                                        color: "#183b63",
                                                        fontSize: "22px",
                                                        fontWeight: "600"
                                                    }}
                                                >
                                                    Grant Writing Support
                                                </h2>
                                                <p>
                                                    Transform your scientific background and central hypothesis
                                                    into a concise, hypothesis-driven grant proposal.
                                                </p>
                                            </div>
                                        </div>

                                        <div className="grant-generator-actions">
                                            <button
                                                type="button"
                                                className="app-button app-button-clear"
                                                onClick={clearCurrentModule}
                                            >
                                                ↺
                                                <span>
                                                    Clear
                                                </span>
                                            </button>
                                        </div>
                                    </div>

                                    {/* ================================================= */}
                                    {/* STEP 1 — SCIENTIFIC FOUNDATION */}
                                    {/* ================================================= */}
                                    <div className="grant-step">
                                        <div className="grant-step-header">
                                            <div className="grant-step-number">
                                                1
                                            </div>
                                            <div className="grant-step-title">
                                                Scientific foundation
                                            </div>
                                        </div>


                                        {/* CENTRAL HYPOTHESIS */}
                                        <div className="grant-hypothesis-box">
                                            <div className="grant-hypothesis-label">
                                                <span className="grant-lightbulb">
                                                    <i className="bi bi-lightbulb" aria-hidden="true"></i>
                                                </span>

                                                <span>
                                                    Central hypothesis
                                                </span>

                                            </div>

                                            <textarea
                                                id="grant-hypothesis"
                                                className="grant-hypothesis-input"
                                                value={grantHypothesis}
                                                onChange={(event) =>
                                                    setGrantHypothesis(
                                                        event.target.value
                                                    )
                                                }
                                                placeholder="Enter the central hypothesis that the proposal should address..."
                                                rows="4"
                                            />

                                            <div className="grant-field-help">
                                                The hypothesis will serve as the conceptual anchor
                                                for the aims and research strategy.
                                            </div>
                                        </div>


                                        {/* SOURCE MATERIAL */}
                                        <div className="grant-field grant-source-field">

                                            <label htmlFor="grant-source-text">
                                                Source material
                                            </label>

                                            <textarea
                                                id="grant-source-text"
                                                className="grant-source-input"
                                                value={grantSourceText}
                                                onChange={(event) =>
                                                    setGrantSourceText(
                                                        event.target.value
                                                    )
                                                }
                                                placeholder="Paste the scientific background, literature review, preliminary information, or other source material here..."
                                                rows="10"
                                            />

                                            <div className="grant-field-help">
                                                Use the scientific text that should form the factual
                                                basis of the proposal. The generator will not invent
                                                unsupported findings or references.
                                            </div>
                                        </div>
                                    </div>


                                    {/* ================================================= */}
                                    {/* STEP 2 — GRANT REQUIREMENTS */}
                                    {/* ================================================= */}
                                    <div className="grant-step">
                                        <div className="grant-step-header">
                                            <div className="grant-step-number">                                2
                                            </div>

                                            <div className="grant-step-title">
                                                Grant requirements
                                            </div>

                                            <div className="grant-step-optional">
                                                Optional
                                            </div>
                                        </div>


                                        <div className="grant-requirements-grid">
                                            {/* MAXIMUM WORDS */}

                                            <div className="grant-field">

                                                <label htmlFor="grant-max-words">
                                                    Target words
                                                </label>

                                                <input
                                                    id="grant-max-words"
                                                    type="number"
                                                    min="1"
                                                    value={grantTargetWords}
                                                    onChange={(event) =>
                                                        setGrantTargetWords(
                                                            event.target.value
                                                        )
                                                    }
                                                    placeholder="Optional"
                                                />

                                            </div>

                                            {/* TARGET PAGES */}
                                            <div className="grant-field">

                                                <label htmlFor="grant-max-pages">
                                                    Target pages
                                                </label>

                                                <input
                                                    id="grant-max-pages"
                                                    type="number"
                                                    min="1"
                                                    value={grantMaxPages}
                                                    onChange={(event) =>
                                                        setGrantMaxPages(
                                                            event.target.value
                                                        )
                                                    }
                                                    placeholder="Optional"
                                                />
                                            </div>
                                        </div>


                                        {/* REQUIRED SECTIONS */}
                                        <div className="grant-field grant-required-sections">

                                            <label htmlFor="grant-required-sections">
                                                Required sections
                                            </label>

                                            <textarea
                                                id="grant-required-sections"
                                                value={grantRequiredSections}
                                                onChange={(event) =>
                                                    setGrantRequiredSections(
                                                        event.target.value
                                                    )
                                                }
                                                placeholder={
                                                    "Optional. Enter the sections required by the grant call, one per line..."
                                                }
                                                rows="5"
                                            />

                                            <div className="grant-field-help">
                                                For example: Background, Specific aims,
                                                Research strategy, Expected outcomes, Significance.
                                            </div>
                                        </div>
                                    </div>


                                    {/* ================================================= */}
                                    {/* STEP 3 — GENERATION */}
                                    {/* ================================================= */}
                                    <div className="grant-step">
                                        <div className="grant-step-header">
                                            <div className="grant-step-number">
                                                3
                                            </div>

                                            <div className="grant-step-title">
                                                Proposal generation
                                            </div>

                                        </div>


                                        <div className="grant-generation-panel">
                                            <div className="grant-length-control">

                                                <label htmlFor="grant-proposal-length">
                                                    Proposal length
                                                </label>

                                                <select
                                                    id="grant-proposal-length"
                                                    value={grantProposalLength}
                                                    onChange={(event) =>
                                                        setGrantProposalLength(
                                                            event.target.value
                                                        )
                                                    }
                                                >

                                                    <option value="concise">
                                                        Concise
                                                    </option>

                                                    <option value="standard">
                                                        Standard
                                                    </option>

                                                    <option value="detailed">
                                                        Detailed
                                                    </option>

                                                </select>
                                            </div>


                                            {grantLoading && grantProposalProgress && (
                                                <div className="grant-proposal-progress"
                                                    style={{
                                                        paddingBottom: "18px"
                                                    }}>

                                                    <div className="grant-proposal-progress-header">
                                                        <span>
                                                            {grantProposalProgress.message ||
                                                                "Generating grant proposal..."}
                                                        </span>

                                                        <span>
                                                            {grantProposalProgress.percent ?? 0}%
                                                        </span>
                                                    </div>

                                                    <div className="grant-proposal-progress-track">
                                                        <div
                                                            className="grant-proposal-progress-bar"
                                                            style={{
                                                                width: `${grantProposalProgress.percent ?? 0}%`
                                                            }}
                                                        />
                                                    </div>

                                                </div>
                                            )}

                                            <button
                                                type="button"
                                                className="grant-generate-button"
                                                onClick={generateGrantProposal}
                                                disabled={grantLoading}
                                            >

                                                {grantLoading ? (
                                                    <>
                                                        <span className="grant-button-spinner" />
                                                        Generating proposal...
                                                    </>
                                                ) : (
                                                    <>
                                                        <span className="grant-button-icon">
                                                            <i className="bi bi-stars" aria-hidden="true"></i>
                                                        </span>

                                                        Generate Grant Text
                                                    </>
                                                )}

                                            </button>

                                            <div className="grant-generation-note">
                                                <span className="grant-note-icon">
                                                    ✓
                                                </span>
                                                <span>
                                                    The proposal will be generated from the supplied
                                                    scientific material and central hypothesis.
                                                </span>

                                            </div>
                                        </div>
                                    </div>
                                </section>
                            </div>
                        )}

                        {/* Existing Evidence / Literature result */}
                        {analysisMode !== "writing" &&
                            result && (
                                <div
                                    id="research-results"
                                    className="results">
                                    {/* STATISTICS */}
                                    <div className="statistics">
                                        <div className="stat-card">
                                            <h3>
                                                Zotero Papers
                                            </h3>

                                            <div className="stat-number">
                                                {result.zotero_papers?.length || 0}
                                            </div>
                                        </div>

                                        <div className="stat-card">
                                            <h3>
                                                PubMed Papers
                                            </h3>
                                            <div className="stat-number">
                                                {result.pubmed_papers?.length || 0}
                                            </div>
                                        </div>

                                        <div className="stat-card">
                                            <h3>
                                                Evidence Sources
                                            </h3>
                                            <div className="stat-number">
                                                {result.evidence_package?.length || 0}
                                            </div>
                                        </div>
                                    </div>

                                    <h2 className="results-title">
                                        Research Results
                                    </h2>

                                    <div className="results-question">
                                        <span className="results-question-label">
                                            Research question
                                        </span>

                                        <p>
                                            {result.question || question}
                                        </p>
                                    </div>

                                    <div className="papers-toolbar">
                                        {/* TABS */}
                                        <div className="tabs">
                                            <button
                                                className={
                                                    activeTab === "overview"
                                                        ? "active"
                                                        : ""
                                                }
                                                onClick={() =>
                                                    setActiveTab("overview")
                                                }
                                            >
                                                {result.analysis_mode === "summary"
                                                    ? "Literature Overview"
                                                    : "Overview"}
                                            </button>

                                            {result.analysis_mode !== "summary" && (
                                                <button
                                                    className={
                                                        activeTab === "evidence"
                                                            ? "active"
                                                            : ""
                                                    }
                                                    onClick={() =>
                                                        setActiveTab("evidence")
                                                    }
                                                >
                                                    Evidence
                                                </button>
                                            )}

                                            <button
                                                className={
                                                    activeTab === "papers"
                                                        ? "active"
                                                        : ""
                                                }
                                                onClick={() =>
                                                    setActiveTab("papers")
                                                }
                                            >
                                                Papers
                                            </button>

                                            {result.analysis_mode !== "summary" && (
                                                <button
                                                    className={
                                                        activeTab === "gaps"
                                                            ? "active"
                                                            : ""
                                                    }
                                                    onClick={() =>
                                                        setActiveTab("gaps")
                                                    }
                                                >
                                                    Gaps & Interpretations
                                                </button>
                                            )}
                                        </div>

                                        {/* LITERATURE OVERVIEW EXPORT */}
                                        {result?.analysis_mode === "summary" && (
                                            <button
                                                type="button"
                                                className="btn btn-primary"
                                                onClick={exportLiteratureOverviewDocx}
                                            >
                                                Export to DOCX
                                            </button>
                                        )}

                                        {result?.analysis_mode === "evidence" && (
                                            <button
                                                type="button"
                                                className="btn btn-primary"
                                                onClick={exportEvidenceAssessmentDocx}
                                            >
                                                Export to DOCX
                                            </button>
                                        )}

                                    </div>

                                    {/* ================================= */}
                                    {/* OVERVIEW */}
                                    {/* ================================= */}
                                    {activeTab === "overview" && (

                                        <section className="tab-content">

                                            {result.analysis_mode === "summary"
                                                ? (
                                                    <>
                                                        {/* LITERATURE OVERVIEW */}
                                                        <section className="review-section">
                                                            <h2>
                                                                Literature Overview
                                                            </h2>
                                                            <p>
                                                                {result.review?.literature_overview ? renderTextWithCitations(
                                                                    result.review.literature_overview
                                                                ) :
                                                                    "No literature overview available."}
                                                            </p>
                                                        </section>


                                                        {/* BACKGROUND */}
                                                        <section className="review-section">
                                                            <h2>
                                                                Background
                                                            </h2>
                                                            <p>
                                                                {result.review?.background
                                                                    ? renderTextWithCitations(
                                                                        result.review.background
                                                                    )
                                                                    : "No background available."}
                                                            </p>
                                                        </section>

                                                        {/* CURRENT KNOWLEDGE */}
                                                        <section className="review-section">
                                                            <h2>
                                                                Current State of Knowledge
                                                            </h2>
                                                            <p>
                                                                {result.review?.current_state_of_knowledge
                                                                    ? renderTextWithCitations(
                                                                        result.review.current_state_of_knowledge
                                                                    )
                                                                    : "No summary available."}
                                                            </p>
                                                        </section>


                                                        {/* RESEARCH THEMES */}
                                                        <section className="review-section">
                                                            <h2>
                                                                Major Research Themes
                                                            </h2>
                                                            {result.review?.major_research_themes?.map(
                                                                (theme, index) => (
                                                                    <div
                                                                        className="research-theme"
                                                                        key={index}
                                                                    >
                                                                        <h3>
                                                                            {theme.theme}
                                                                        </h3>
                                                                        <p>
                                                                            {renderTextWithCitations(theme.summary)}
                                                                        </p>
                                                                    </div>
                                                                )
                                                            )}
                                                        </section>
                                                        {/* KNOWLEDGE GAPS */}
                                                        <section className="review-section">
                                                            <h2>
                                                                Areas of Uncertainty and Knowledge Gaps
                                                            </h2>

                                                            <ul>
                                                                {Array.isArray(result.review?.knowledge_gaps) &&
                                                                    result.review.knowledge_gaps.length > 0 ? (
                                                                    result.review.knowledge_gaps.map(
                                                                        (gap, index) => (
                                                                            <li key={index}>
                                                                                {renderTextWithCitations(gap)}
                                                                            </li>
                                                                        )
                                                                    )
                                                                ) : (
                                                                    <li>
                                                                        No knowledge gaps available.
                                                                    </li>
                                                                )}
                                                            </ul>
                                                        </section>

                                                        {/* OVERALL PERSPECTIVE */}
                                                        <section className="review-section">
                                                            <h2>
                                                                Overall Literature Perspective
                                                            </h2>
                                                            <p>
                                                                {result.review?.overall_literature_perspective ? renderTextWithCitations(
                                                                    result.review.overall_literature_perspective
                                                                ) :
                                                                    "No overall perspective available."}
                                                            </p>
                                                        </section>

                                                        {/* REFERENCES */}
                                                        {result.review?.references?.length > 0 && (
                                                            <section className="review-section references-section">
                                                                <h2>
                                                                    References
                                                                </h2>
                                                                {result.review?.references?.length > 0
                                                                    ? (
                                                                        <ol className="reference-list">
                                                                            {result.review.references.map(
                                                                                (reference, index) => {
                                                                                    const paper =
                                                                                        reference.paper ||
                                                                                        reference;

                                                                                    const referenceNumber =
                                                                                        index + 1;

                                                                                    return (
                                                                                        <li
                                                                                            key={referenceNumber}
                                                                                            id={`reference-${referenceNumber}`}
                                                                                            className="reference-item"
                                                                                        >
                                                                                            {renderCitationWithLinks(
                                                                                                formatCitation(paper)
                                                                                            )}
                                                                                        </li>
                                                                                    );
                                                                                }
                                                                            )}
                                                                        </ol>
                                                                    )
                                                                    : (
                                                                        <p>
                                                                            No references available.
                                                                        </p>
                                                                    )
                                                                }

                                                            </section>
                                                        )}
                                                    </>
                                                )
                                                : (

                                                    <section className="tab-content">
                                                        <section className="review-section">
                                                            <h2>
                                                                Answer Summary
                                                            </h2>

                                                            <p>
                                                                {result.review?.answer_summary ||
                                                                    "No summary available."}

                                                            </p>
                                                        </section>

                                                        {/* ================================= */}
                                                        {/* SEARCH STRATEGY */}
                                                        {/* ================================= */}
                                                        {result.query_analysis?.search_queries?.length > 0 && (
                                                            <section className="review-section search-strategy-section">
                                                                <h2>
                                                                    Search Strategy
                                                                </h2>

                                                                <p className="search-strategy-description">
                                                                    The research question was translated into targeted
                                                                    search queries used to identify relevant scientific papers.
                                                                </p>

                                                                <ol className="search-query-list">
                                                                    {result.query_analysis.search_queries.map(
                                                                        (query, index) => (

                                                                            <li key={index}>
                                                                                {query}
                                                                            </li>

                                                                        )
                                                                    )}

                                                                </ol>
                                                            </section>
                                                        )}


                                                        <div className="overview-grid">
                                                            <section className="review-section">
                                                                <h2>
                                                                    Overall Confidence
                                                                </h2>

                                                                <div className="confidence-box">

                                                                    {result.review?.overall_confidence ||
                                                                        "Not available"}

                                                                </div>
                                                            </section>

                                                            <section className="review-section">
                                                                <h2>
                                                                    Conclusion
                                                                </h2>
                                                                <p>
                                                                    {result.review?.conclusion ||
                                                                        "No conclusion available."}
                                                                </p>
                                                            </section>
                                                        </div>
                                                    </section>
                                                )}
                                        </section>
                                    )}


                                    {/* ================================= */}
                                    {/* EVIDENCE */}
                                    {/* ================================= */}
                                    {activeTab === "evidence" && (
                                        <section className="tab-content">
                                            <section className="evidence-section">
                                                <h2>
                                                    Evidence Assessment
                                                </h2>

                                                {getValidEvidenceAssessment(result).length > 0
                                                    ? (
                                                        [...getValidEvidenceAssessment(result)]
                                                            .sort(
                                                                (a, b) => {

                                                                    const relevanceOrder = {
                                                                        Direct: 1,
                                                                        Indirect: 2,
                                                                        Partial: 3,
                                                                        "Not Relevant": 4
                                                                    };

                                                                    const relevanceA =
                                                                        relevanceOrder[
                                                                        String(a.relevance)
                                                                            .trim()
                                                                            .toLowerCase()
                                                                            .replace(
                                                                                /^./,
                                                                                character => character.toUpperCase()
                                                                            )
                                                                        ] ?? 999;

                                                                    const relevanceB =
                                                                        relevanceOrder[
                                                                        String(b.relevance)
                                                                            .trim()
                                                                            .toLowerCase()
                                                                            .replace(
                                                                                /^./,
                                                                                character => character.toUpperCase()
                                                                            )
                                                                        ] ?? 999;

                                                                    // ------------------------------------------
                                                                    // PRIMARY SORT:
                                                                    // RELEVANCE
                                                                    // ------------------------------------------
                                                                    if (relevanceA !== relevanceB) {

                                                                        return relevanceA - relevanceB;

                                                                    }

                                                                    // ------------------------------------------
                                                                    // SECONDARY SORT:
                                                                    // PUBLICATION YEAR
                                                                    // ------------------------------------------

                                                                    const allPapers =
                                                                        getAllPapersIncludingManual(result);

                                                                    const paperA =
                                                                        allPapers.find(
                                                                            paper =>
                                                                                normalizeTitle(
                                                                                    paper.title
                                                                                ) ===
                                                                                normalizeTitle(
                                                                                    a.paper
                                                                                )
                                                                        );

                                                                    const paperB =
                                                                        allPapers.find(
                                                                            paper =>
                                                                                normalizeTitle(
                                                                                    paper.title
                                                                                ) ===
                                                                                normalizeTitle(
                                                                                    b.paper
                                                                                )
                                                                        );

                                                                    const yearA =
                                                                        Number(paperA?.year) || 0;

                                                                    const yearB =
                                                                        Number(paperB?.year) || 0;

                                                                    return yearA - yearB;

                                                                }
                                                            )
                                                            .map(
                                                                (evidence, index) => {

                                                                    const allPapers =
                                                                        getAllPapersIncludingManual(result);

                                                                    const matchingPaper =
                                                                        allPapers.find(
                                                                            paper =>
                                                                                normalizeTitle(
                                                                                    paper.title
                                                                                ) ===
                                                                                normalizeTitle(
                                                                                    evidence.paper
                                                                                )
                                                                        );

                                                                    const paperId =
                                                                        matchingPaper
                                                                            ? getPaperId(matchingPaper)
                                                                            : null;

                                                                    const isExcludedFromReview =
                                                                        paperId &&
                                                                        reviewExcludedPapers.includes(
                                                                            paperId
                                                                        );

                                                                    const isRemovedFromReanalysis =
                                                                        paperId &&
                                                                        removedPaperIds.includes(
                                                                            paperId
                                                                        );

                                                                    return (

                                                                        <details
                                                                            className="evidence-card"
                                                                            key={index}
                                                                        >
                                                                            <summary>

                                                                                <div className="evidence-header">
                                                                                    <span className="paper-number">
                                                                                        {index + 1}
                                                                                    </span>

                                                                                    <span className="paper-title">
                                                                                        {evidence.paper}
                                                                                    </span>


                                                                                    <span
                                                                                        className={
                                                                                            `relevance relevance-${evidence.relevance}`
                                                                                        }
                                                                                    >
                                                                                        {evidence.relevance}
                                                                                    </span>
                                                                                </div>
                                                                            </summary>

                                                                            <div className="evidence-content">
                                                                                <div className="citation">
                                                                                    <h4>
                                                                                        Citation
                                                                                    </h4>
                                                                                    <p>
                                                                                        {renderCitationWithLinks(
                                                                                            formatCitation(
                                                                                                matchingPaper
                                                                                            )
                                                                                        )}
                                                                                    </p>
                                                                                </div>

                                                                                {/* PAPER CONTROLS */}

                                                                                {matchingPaper && (

                                                                                    <div className="evidence-actions">

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                isExcludedFromReview
                                                                                                    ? "restore-to-review-button"
                                                                                                    : "remove-from-review-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReviewExclusion(
                                                                                                    matchingPaper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {isExcludedFromReview
                                                                                                ? "Restore to review"
                                                                                                : "Remove from review"}
                                                                                        </button>

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                isRemovedFromReanalysis
                                                                                                    ? "restore-to-reanalysis-button"
                                                                                                    : "remove-from-reanalysis-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReanalysisRemoval(
                                                                                                    matchingPaper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {isRemovedFromReanalysis
                                                                                                ? "Restore to re-analysis"
                                                                                                : "Remove from re-analysis"}
                                                                                        </button>
                                                                                    </div>
                                                                                )}

                                                                                <h4>
                                                                                    What this paper supports
                                                                                </h4>
                                                                                <p>
                                                                                    {evidence.supports ||
                                                                                        "Not specified."}
                                                                                </p>

                                                                                <h4>
                                                                                    What this paper does not support
                                                                                </h4>
                                                                                <p>

                                                                                    {evidence.does_not_support ||
                                                                                        "Not specified."}
                                                                                </p>

                                                                                <h4>
                                                                                    Limitations
                                                                                </h4>
                                                                                <p>

                                                                                    {evidence.limitations ||
                                                                                        "Not specified."}
                                                                                </p>

                                                                            </div>
                                                                        </details>
                                                                    );
                                                                }
                                                            )
                                                    )

                                                    : (

                                                        <p>
                                                            No evidence assessment available.
                                                        </p>
                                                    )
                                                }
                                            </section>
                                        </section>
                                    )}

                                    {/* ================================= */}
                                    {/* PAPERS */}
                                    {/* ================================= */}
                                    {activeTab === "papers" && (

                                        <section className="tab-content">

                                            <section className="papers-section">
                                                <div className="papers-heading">
                                                    <div>
                                                        <h2>
                                                            Scientific Papers
                                                        </h2>
                                                        <p>
                                                            Papers identified during the literature search.
                                                        </p>
                                                    </div>
                                                    <button
                                                        type="button"
                                                        className="add-paper-button"
                                                        onClick={() => setShowAddPaper(true)}
                                                    >
                                                        + Add paper
                                                    </button>
                                                </div>

                                                {/* ADD PAPER */}
                                                {showAddPaper && (

                                                    <div className="add-paper-overlay">

                                                        <div className="add-paper-modal">

                                                            <div className="add-paper-modal-header">

                                                                <div>

                                                                    <h3>
                                                                        Add paper
                                                                    </h3>

                                                                    <p>
                                                                        Search for a paper to include in the next re-analysis.
                                                                    </p>

                                                                </div>

                                                                <button
                                                                    type="button"
                                                                    className="add-paper-close-button"
                                                                    onClick={() => setShowAddPaper(false)}
                                                                >
                                                                    ×
                                                                </button>

                                                            </div>


                                                            <div className="add-paper-search">

                                                                <label htmlFor="paper-search">
                                                                    Search PubMed
                                                                </label>

                                                                <div className="add-paper-search-row">

                                                                    <input
                                                                        id="paper-search"
                                                                        type="text"
                                                                        value={paperSearchQuery}
                                                                        onChange={event =>
                                                                            setPaperSearchQuery(
                                                                                event.target.value
                                                                            )
                                                                        }
                                                                        onKeyDown={event => {

                                                                            if (
                                                                                event.key === "Enter" &&
                                                                                !paperSearchLoading
                                                                            ) {
                                                                                searchPubMedForPaper();
                                                                            }

                                                                        }}
                                                                        placeholder="Title, PMID, DOI, or keywords"
                                                                    />

                                                                    <button
                                                                        type="button"
                                                                        className="add-paper-search-button"
                                                                        onClick={searchPubMedForPaper}
                                                                        disabled={
                                                                            paperSearchLoading ||
                                                                            !paperSearchQuery.trim()
                                                                        }
                                                                    >
                                                                        {paperSearchLoading
                                                                            ? "Searching..."
                                                                            : "Search"
                                                                        }
                                                                    </button>

                                                                </div>

                                                                <p className="add-paper-search-hint">
                                                                    You can search by paper title, PMID, DOI, or scientific keywords.
                                                                </p>

                                                            </div>


                                                            <div className="add-paper-results">

                                                                {paperSearchLoading && (

                                                                    <p className="add-paper-empty">
                                                                        Searching PubMed...
                                                                    </p>

                                                                )}

                                                                {!paperSearchLoading &&
                                                                    paperSearchError && (

                                                                        <p className="add-paper-search-error">
                                                                            {paperSearchError}
                                                                        </p>

                                                                    )}

                                                                {!paperSearchLoading &&
                                                                    !paperSearchError &&
                                                                    paperSearchResults.length === 0 &&
                                                                    paperSearchQuery.trim() && (

                                                                        <p className="add-paper-empty">
                                                                            No PubMed papers found.
                                                                        </p>

                                                                    )}

                                                                {!paperSearchLoading &&
                                                                    paperSearchResults.length > 0 && (

                                                                        <div className="add-paper-result-list">

                                                                            {paperSearchResults.map(
                                                                                paper => {

                                                                                    const paperId =
                                                                                        getPaperId(
                                                                                            paper
                                                                                        );

                                                                                    const isManuallyAdded =
                                                                                        manuallyAddedPapers.some(
                                                                                            addedPaper =>
                                                                                                getPaperId(
                                                                                                    addedPaper
                                                                                                ) === paperId
                                                                                        );

                                                                                    const isRemovedFromReanalysis =
                                                                                        removedPaperIds.includes(
                                                                                            paperId
                                                                                        );

                                                                                    return (

                                                                                        <div
                                                                                            key={paper.pmid}
                                                                                            className="add-paper-result"
                                                                                        >

                                                                                            <div className="add-paper-result-content">

                                                                                                <h4>
                                                                                                    {paper.title}
                                                                                                </h4>

                                                                                                <div className="add-paper-result-meta">

                                                                                                    {paper.authors?.length > 0 && (
                                                                                                        <span>
                                                                                                            {paper.authors.join(", ")}
                                                                                                        </span>
                                                                                                    )}

                                                                                                    {paper.year && (
                                                                                                        <span>
                                                                                                            {paper.year}
                                                                                                        </span>
                                                                                                    )}

                                                                                                    {paper.journal && (
                                                                                                        <span>
                                                                                                            {paper.journal}
                                                                                                        </span>
                                                                                                    )}

                                                                                                </div>

                                                                                                <div className="add-paper-result-identifiers">

                                                                                                    <span>
                                                                                                        PMID: {paper.pmid}
                                                                                                    </span>

                                                                                                    {paper.doi && (
                                                                                                        <span>
                                                                                                            DOI: {paper.doi}
                                                                                                        </span>
                                                                                                    )}

                                                                                                </div>
                                                                                            </div>

                                                                                            {/* ADD TO RE-ANALYSIS */}
                                                                                            <div className="add-paper-result-action">

                                                                                                {isManuallyAdded ? (

                                                                                                    isRemovedFromReanalysis ? (

                                                                                                        <button
                                                                                                            type="button"
                                                                                                            className="paper-add-button"
                                                                                                            onClick={() =>
                                                                                                                togglePaperReanalysisRemoval(
                                                                                                                    paper
                                                                                                                )
                                                                                                            }
                                                                                                        >
                                                                                                            Restore
                                                                                                        </button>

                                                                                                    ) : (

                                                                                                        <button
                                                                                                            type="button"
                                                                                                            className="paper-added-button"
                                                                                                            disabled
                                                                                                        >
                                                                                                            ✓ Added
                                                                                                        </button>

                                                                                                    )

                                                                                                ) : (

                                                                                                    <button
                                                                                                        type="button"
                                                                                                        className="paper-add-button"
                                                                                                        onClick={() =>
                                                                                                            addPaperToReanalysis(
                                                                                                                paper
                                                                                                            )
                                                                                                        }
                                                                                                    >
                                                                                                        + Add to re-analysis
                                                                                                    </button>

                                                                                                )}
                                                                                            </div>
                                                                                        </div>
                                                                                    );
                                                                                }
                                                                            )}
                                                                        </div>
                                                                    )}
                                                            </div>

                                                            <div className="add-paper-modal-footer">

                                                                <button
                                                                    type="button"
                                                                    className="add-paper-cancel-button"
                                                                    onClick={() => setShowAddPaper(false)}
                                                                >
                                                                    Cancel
                                                                </button>
                                                            </div>
                                                        </div>
                                                    </div>
                                                )}

                                                {/* RE-ANALYSIS CONTROL */}
                                                <div className="reanalysis-panel">

                                                    <div className="reanalysis-panel-header">
                                                        <div>

                                                            <h3>
                                                                Re-analysis paper selection
                                                            </h3>

                                                            <p>
                                                                Choose which papers should be included
                                                                in the next re-analysis.
                                                            </p>
                                                        </div>
                                                    </div>

                                                    <div className="reanalysis-panel-content">

                                                        <div className="reanalysis-summary">

                                                            <div className="reanalysis-summary-title">
                                                                Papers selected for re-analysis:
                                                                {" "}
                                                                <strong>
                                                                    {reanalysisSummary.total}
                                                                </strong>
                                                            </div>

                                                            <div className="reanalysis-summary-details">

                                                                <span>
                                                                    Automatically selected:
                                                                    {" "}
                                                                    {reanalysisSummary.automatic}
                                                                </span>

                                                                <span>
                                                                    Manually added:
                                                                    {" "}
                                                                    {reanalysisSummary.manual}
                                                                </span>

                                                                <span>
                                                                    Manually removed:
                                                                    {" "}
                                                                    {reanalysisSummary.removed}
                                                                </span>
                                                            </div>
                                                        </div>

                                                        <div className="review-summary">

                                                            <div className="review-summary-title">
                                                                Papers selected for the next critical review:
                                                                {" "}
                                                                <strong>
                                                                    {reviewSelectionSummary.total}
                                                                </strong>
                                                            </div>

                                                            <div className="review-summary-details">

                                                                <span>
                                                                    Automatically selected:
                                                                    {" "}
                                                                    {reviewSelectionSummary.automatic}
                                                                </span>

                                                                <span>
                                                                    Manually added:
                                                                    {" "}
                                                                    {reviewSelectionSummary.manual}
                                                                </span>

                                                                <span>
                                                                    Manually removed:
                                                                    {" "}
                                                                    {reviewSelectionSummary.removed}
                                                                </span>
                                                            </div>
                                                        </div>


                                                        <button
                                                            type="button"
                                                            className="reanalyze-button"
                                                            disabled={
                                                                loading ||
                                                                reanalysisSummary.total === 0
                                                            }
                                                            onClick={() =>
                                                                setShowReanalysisConfirmation(
                                                                    true
                                                                )
                                                            }
                                                        >
                                                            <span className="app-logo" aria-hidden="true">
                                                                <i className="bi bi-journal-text"></i>
                                                            </span>
                                                            Re-analyze Evidence
                                                        </button>
                                                    </div>
                                                </div>

                                                {showReanalysisConfirmation && (

                                                    <div className="reanalysis-confirmation">

                                                        <div className="reanalysis-confirmation-header">
                                                            <h3>
                                                                Ready to re-analyze
                                                            </h3>

                                                            <p>
                                                                The following papers will be used
                                                                for the re-analysis.
                                                            </p>
                                                        </div>

                                                        <div className="reanalysis-confirmation-counts">

                                                            <div className="reanalysis-count">
                                                                <span>
                                                                    Zotero papers
                                                                </span>
                                                                <strong>
                                                                    {
                                                                        getReanalysisPaperCounts(
                                                                            result
                                                                        ).zotero
                                                                    }
                                                                </strong>
                                                            </div>


                                                            <div className="reanalysis-count">
                                                                <span>
                                                                    PubMed papers
                                                                </span>
                                                                <strong>
                                                                    {
                                                                        getReanalysisPaperCounts(
                                                                            result
                                                                        ).pubmed
                                                                    }
                                                                </strong>
                                                            </div>

                                                            <div className="reanalysis-count total">

                                                                <span>
                                                                    Total papers
                                                                </span>
                                                                <strong>
                                                                    {
                                                                        getReanalysisPaperCounts(
                                                                            result
                                                                        ).total
                                                                    }
                                                                </strong>
                                                            </div>
                                                        </div>

                                                        <p className="reanalysis-confirmation-message">
                                                            {
                                                                getReanalysisPaperCounts(
                                                                    result
                                                                ).total
                                                            }
                                                            {" "}
                                                            papers will be sent for re-analysis.
                                                        </p>

                                                        <div className="reanalysis-confirmation-actions">
                                                            <button
                                                                type="button"
                                                                className="cancel-reanalysis-button"
                                                                onClick={() =>
                                                                    setShowReanalysisConfirmation(
                                                                        false
                                                                    )
                                                                }
                                                            >
                                                                Cancel
                                                            </button>

                                                            <button
                                                                type="button"
                                                                className="confirm-reanalysis-button"
                                                                disabled={
                                                                    loading ||
                                                                    getReanalysisPaperCounts(
                                                                        result
                                                                    ).total === 0
                                                                }
                                                                onClick={() => {

                                                                    setShowReanalysisConfirmation(
                                                                        false
                                                                    );

                                                                    reanalyzeEvidence();

                                                                }}
                                                            >
                                                                <span className="app-logo" aria-hidden="true">
                                                                    <i className="bi bi-journal-text"></i>
                                                                </span>
                                                                Re-analyze{" "}
                                                                {
                                                                    getReanalysisPaperCounts(
                                                                        result
                                                                    ).total
                                                                }{" "}
                                                                Papers
                                                            </button>
                                                        </div>
                                                    </div>
                                                )}

                                                {/* SORTING */}
                                                <div className="sort-control">

                                                    <label htmlFor="paper-sort">
                                                        Sort by
                                                    </label>

                                                    <select
                                                        id="paper-sort"
                                                        value={paperSort}
                                                        onChange={
                                                            event =>
                                                                setPaperSort(
                                                                    event.target.value
                                                                )
                                                        }
                                                    >

                                                        <option value="evidence">
                                                            Evidence relevance
                                                        </option>

                                                        {manuallyAddedPapers.length > 0 && (
                                                            <option value="manual">
                                                                Manually added
                                                            </option>
                                                        )}

                                                        <option value="search-relevance">
                                                            Search relevance
                                                        </option>

                                                        <option value="year-desc">
                                                            Publication year — newest
                                                        </option>

                                                        <option value="year-asc">
                                                            Publication year — oldest
                                                        </option>

                                                        <option value="title">
                                                            Title — A to Z
                                                        </option>

                                                    </select>

                                                </div>

                                                {/* ZOTERO */}
                                                <section className="papers-section">
                                                    <h3>
                                                        <i className="bi bi-library" aria-hidden="true"></i>
                                                        Zotero Papers
                                                        {" "}
                                                        ({result.zotero_papers?.length || 0})
                                                    </h3>
                                                    {result.zotero_papers?.length > 0
                                                        ? (
                                                            sortPapers(
                                                                result.zotero_papers || [],
                                                                result,
                                                                paperSort
                                                            ).map(
                                                                (item, index) => {

                                                                    const paper =
                                                                        item.paper || item;

                                                                    // ------------------------------------------
                                                                    // PAPER STATUS
                                                                    // ------------------------------------------

                                                                    const paperStatus =
                                                                        getPaperStatus(
                                                                            paper,
                                                                            result
                                                                        );

                                                                    // ------------------------------------------
                                                                    // RE-ANALYSIS STATUS
                                                                    // ------------------------------------------

                                                                    const paperId =
                                                                        getPaperId(
                                                                            paper
                                                                        );

                                                                    const automaticallySelected =
                                                                        isPaperAutomaticallySelected(
                                                                            paper,
                                                                            result
                                                                        );

                                                                    const manuallyIncluded =
                                                                        includedPapers.includes(
                                                                            paperId
                                                                        );

                                                                    const paperRemovedFromReanalysis =
                                                                        removedPaperIds.includes(
                                                                            paperId
                                                                        );

                                                                    const manuallyExcludedFromReview =
                                                                        reviewExcludedPapers.includes(
                                                                            paperId
                                                                        );

                                                                    const automaticallyUsedInReview =
                                                                        result.review_paper_ids?.includes(
                                                                            paperId
                                                                        )
                                                                        ||
                                                                        result.review?.evidence_assessment?.some(
                                                                            evidence =>
                                                                                normalizeTitle(
                                                                                    evidence.paper
                                                                                ) ===
                                                                                normalizeTitle(
                                                                                    paper.title
                                                                                )
                                                                        );

                                                                    return (

                                                                        <div
                                                                            className={
                                                                                isPaperExcluded(paper)
                                                                                    ? "paper-card paper-excluded"
                                                                                    : "paper-card"
                                                                            }
                                                                            key={index}
                                                                        >

                                                                            <div className="paper-card-header">

                                                                                <div className="paper-number">
                                                                                    {index + 1}
                                                                                </div>

                                                                                <div className="paper-title-area">
                                                                                    <h4>
                                                                                        {paper.title || "Unknown title"}
                                                                                    </h4>

                                                                                    {isPaperExcluded(paper) && (

                                                                                        <span className="excluded-label">
                                                                                            Excluded from analysis
                                                                                        </span>
                                                                                    )}
                                                                                </div>

                                                                                <div className="paper-actions">
                                                                                    <span className={paperStatus.className}>
                                                                                        {paperStatus.text}
                                                                                    </span>

                                                                                    {/* ------------------------------------------
                                                                                CRITICAL REVIEW STATUS / CONTROL
                                                                            ------------------------------------------ */}
                                                                                    {automaticallyUsedInReview && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                manuallyExcludedFromReview
                                                                                                    ? "restore-to-review-button"
                                                                                                    : "remove-from-review-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReviewExclusion(
                                                                                                    paper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {manuallyExcludedFromReview
                                                                                                ? "Restore to review"
                                                                                                : "Remove from review"
                                                                                            }
                                                                                        </button>

                                                                                    )}

                                                                                    {!automaticallyUsedInReview && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                reviewIncludedPapers.includes(
                                                                                                    paperId
                                                                                                )
                                                                                                    ? "remove-from-review-button"
                                                                                                    : "add-to-review-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReviewInclusion(
                                                                                                    paper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {reviewIncludedPapers.includes(
                                                                                                paperId
                                                                                            )
                                                                                                ? "Remove from review"
                                                                                                : "Add to review"
                                                                                            }
                                                                                        </button>

                                                                                    )}
                                                                                    {automaticallySelected && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                paperRemovedFromReanalysis
                                                                                                    ? "restore-to-reanalysis-button"
                                                                                                    : "remove-from-reanalysis-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReanalysisRemoval(
                                                                                                    paper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {paperRemovedFromReanalysis
                                                                                                ? "Restore to re-analysis"
                                                                                                : "Remove from re-analysis"}
                                                                                        </button>

                                                                                    )}

                                                                                    {!automaticallySelected && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                manuallyIncluded
                                                                                                    ? "remove-from-reanalysis-button"
                                                                                                    : "add-to-reanalysis-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperInclusion(
                                                                                                    paper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {manuallyIncluded
                                                                                                ? "Remove"
                                                                                                : "Add to re-analysis"}
                                                                                        </button>

                                                                                    )}
                                                                                </div>
                                                                            </div>

                                                                            {/* METADATA */}
                                                                            <div className="paper-metadata">

                                                                                {paper.year && (
                                                                                    <span className="paper-metadata-item">
                                                                                        <i className="bi bi-calendar3" aria-hidden="true"></i>
                                                                                        {paper.year}
                                                                                    </span>
                                                                                )}

                                                                                {(paper.journal || paper.publication) && (
                                                                                    <span className="paper-metadata-item paper-metadata-journal">
                                                                                        <i className="bi bi-book" aria-hidden="true"></i>
                                                                                        {paper.journal || paper.publication}
                                                                                    </span>
                                                                                )}

                                                                                {paper.pmid && (
                                                                                    <span className="paper-metadata-item">
                                                                                        PMID: {paper.pmid}
                                                                                    </span>
                                                                                )}

                                                                            </div>

                                                                            {/* CITATION */}
                                                                            <p className="paper-citation">

                                                                                {renderCitationWithLinks(
                                                                                    formatCitation(
                                                                                        paper)
                                                                                )}

                                                                            </p>


                                                                            {/* MATCHED QUERIES */}
                                                                            {paper.found_by?.length > 0 && (

                                                                                <div className="matched-queries">

                                                                                    <strong>
                                                                                        Found by:
                                                                                    </strong>

                                                                                    <div className="query-tags">

                                                                                        {paper.found_by.map(
                                                                                            (
                                                                                                query,
                                                                                                queryIndex
                                                                                            ) => (

                                                                                                <span
                                                                                                    className="query-tag"
                                                                                                    key={queryIndex}
                                                                                                >
                                                                                                    {query}
                                                                                                </span>

                                                                                            )
                                                                                        )}
                                                                                    </div>
                                                                                </div>
                                                                            )}

                                                                            {paper.abstract && (

                                                                                <details
                                                                                    className="abstract-details"
                                                                                >
                                                                                    <summary>
                                                                                        Abstract
                                                                                    </summary>

                                                                                    <p>

                                                                                        {paper.abstract}

                                                                                    </p>

                                                                                </details>
                                                                            )}
                                                                        </div>
                                                                    );
                                                                }
                                                            )
                                                        )

                                                        : (
                                                            <p>
                                                                No Zotero papers found.
                                                            </p>
                                                        )
                                                    }
                                                </section>


                                                {/* PUBMED */}

                                                <section className="papers-section">

                                                    <h3>
                                                        PubMed Papers
                                                        {" "}
                                                        ({result.pubmed_papers?.length || 0})
                                                    </h3>

                                                    {(
                                                        result.pubmed_papers?.length > 0 ||
                                                        manuallyAddedPapers.length > 0
                                                    )
                                                        ? (
                                                            sortPapers(
                                                                papersForDisplay,
                                                                result,
                                                                paperSort,
                                                                manuallyAddedPapers
                                                            ).map(
                                                                (item, index) => {

                                                                    const paper =
                                                                        item.paper || item;

                                                                    const paperStatus =
                                                                        getPaperStatus(
                                                                            paper,
                                                                            result
                                                                        );

                                                                    // ------------------------------------------
                                                                    // RE-ANALYSIS STATUS
                                                                    // ------------------------------------------

                                                                    const paperId =
                                                                        getPaperId(
                                                                            paper
                                                                        );

                                                                    const isManuallyAdded =
                                                                        manuallyAddedPapers.some(
                                                                            addedPaper =>
                                                                                getPaperId(addedPaper) === paperId
                                                                        );

                                                                    const automaticallySelected =
                                                                        isPaperAutomaticallySelected(
                                                                            paper,
                                                                            result
                                                                        );

                                                                    const manuallyIncluded =
                                                                        includedPapers.includes(
                                                                            paperId
                                                                        ) ||
                                                                        (
                                                                            isManuallyAdded &&
                                                                            !removedPaperIds.includes(
                                                                                paperId
                                                                            )
                                                                        );

                                                                    const paperRemovedFromReanalysis =
                                                                        removedPaperIds.includes(
                                                                            paperId
                                                                        );

                                                                    const manuallyExcludedFromReview =
                                                                        reviewExcludedPapers.includes(
                                                                            paperId
                                                                        );

                                                                    const automaticallyUsedInReview =
                                                                        result.review_paper_ids?.includes(
                                                                            paperId
                                                                        )
                                                                        ||
                                                                        result.review?.evidence_assessment?.some(
                                                                            evidence =>
                                                                                normalizeTitle(
                                                                                    evidence.paper
                                                                                ) ===
                                                                                normalizeTitle(
                                                                                    paper.title
                                                                                )
                                                                        );

                                                                    return (

                                                                        <div
                                                                            className={
                                                                                isPaperExcluded(paper)
                                                                                    ? "paper-card paper-excluded"
                                                                                    : "paper-card"
                                                                            }
                                                                            key={index}
                                                                        >

                                                                            <div className="paper-card-header">

                                                                                <div className="paper-number">
                                                                                    {index + 1}
                                                                                </div>

                                                                                <div className="paper-title-area">

                                                                                    <h4>
                                                                                        {paper.title || "Unknown title"}
                                                                                    </h4>

                                                                                    {isPaperExcluded(paper) && (

                                                                                        <span className="excluded-label">
                                                                                            Excluded from analysis
                                                                                        </span>

                                                                                    )}

                                                                                </div>

                                                                                <div className="paper-actions">
                                                                                    <span className={paperStatus.className}>
                                                                                        {paperStatus.text}
                                                                                    </span>

                                                                                    {isManuallyAdded && (
                                                                                        <span className="status-manual">
                                                                                            Manually added
                                                                                        </span>
                                                                                    )}

                                                                                    {automaticallyUsedInReview && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                manuallyExcludedFromReview
                                                                                                    ? "restore-to-review-button"
                                                                                                    : "remove-from-review-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReviewExclusion(
                                                                                                    paper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {manuallyExcludedFromReview
                                                                                                ? "Restore to review"
                                                                                                : "Remove from review"
                                                                                            }
                                                                                        </button>

                                                                                    )}


                                                                                    {!automaticallyUsedInReview && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                reviewIncludedPapers.includes(
                                                                                                    paperId
                                                                                                )
                                                                                                    ? "remove-from-review-button"
                                                                                                    : "add-to-review-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReviewInclusion(
                                                                                                    paper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {reviewIncludedPapers.includes(
                                                                                                paperId
                                                                                            )
                                                                                                ? "Remove from review"
                                                                                                : "Add to review"
                                                                                            }
                                                                                        </button>

                                                                                    )}

                                                                                    {automaticallySelected && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                paperRemovedFromReanalysis
                                                                                                    ? "restore-to-reanalysis-button"
                                                                                                    : "remove-from-reanalysis-button"
                                                                                            }
                                                                                            onClick={() =>
                                                                                                togglePaperReanalysisRemoval(
                                                                                                    paper
                                                                                                )
                                                                                            }
                                                                                        >
                                                                                            {paperRemovedFromReanalysis
                                                                                                ? "Restore to re-analysis"
                                                                                                : "Remove from re-analysis"}
                                                                                        </button>

                                                                                    )}
                                                                                    {!automaticallySelected && (

                                                                                        <button
                                                                                            type="button"
                                                                                            className={
                                                                                                manuallyIncluded
                                                                                                    ? "remove-from-reanalysis-button"
                                                                                                    : "add-to-reanalysis-button"
                                                                                            }
                                                                                            onClick={() => {

                                                                                                if (isManuallyAdded) {

                                                                                                    togglePaperReanalysisRemoval(
                                                                                                        paper
                                                                                                    );

                                                                                                } else {

                                                                                                    togglePaperInclusion(
                                                                                                        paper
                                                                                                    );

                                                                                                }

                                                                                            }}
                                                                                        >
                                                                                            {manuallyIncluded
                                                                                                ? "Remove"
                                                                                                : isManuallyAdded
                                                                                                    ? "Restore"
                                                                                                    : "Add to re-analysis"
                                                                                            }
                                                                                        </button>

                                                                                    )}

                                                                                </div>
                                                                            </div>

                                                                            {/* METADATA */}
                                                                            <div className="paper-metadata">

                                                                                {paper.year && (
                                                                                    <span className="paper-metadata-item">
                                                                                        <i className="bi bi-calendar3" aria-hidden="true"></i>
                                                                                        {paper.year}
                                                                                    </span>
                                                                                )}

                                                                                {paper.journal && (

                                                                                    <span className="paper-metadata-item paper-metadata-journal">
                                                                                        <i className="bi bi-book" aria-hidden="true"></i>
                                                                                        {paper.journal}
                                                                                    </span>

                                                                                )}

                                                                                {paper.pmid && (
                                                                                    <span className="paper-metadata-item">
                                                                                        PMID: {paper.pmid}
                                                                                    </span>
                                                                                )}

                                                                            </div>

                                                                            {/* CITATION */}
                                                                            <p className="paper-citation">

                                                                                {renderCitationWithLinks(
                                                                                    formatCitation(
                                                                                        paper)
                                                                                )}
                                                                            </p>

                                                                            {/* MATCHED QUERIES */}
                                                                            {paper.found_by?.length > 0 && (

                                                                                <div className="matched-queries">

                                                                                    <strong>
                                                                                        Found by:
                                                                                    </strong>

                                                                                    <div className="query-tags">

                                                                                        {paper.found_by.map(
                                                                                            (
                                                                                                query,
                                                                                                queryIndex
                                                                                            ) => (

                                                                                                <span
                                                                                                    className="query-tag"
                                                                                                    key={queryIndex}
                                                                                                >
                                                                                                    {query}
                                                                                                </span>
                                                                                            )
                                                                                        )}
                                                                                    </div>
                                                                                </div>
                                                                            )}


                                                                            {/* ABSTRACT */}
                                                                            {paper.abstract && (

                                                                                <details
                                                                                    className="abstract-details"
                                                                                >

                                                                                    <summary>
                                                                                        Abstract
                                                                                    </summary>

                                                                                    <p>

                                                                                        {paper.abstract}

                                                                                    </p>
                                                                                </details>
                                                                            )}
                                                                        </div>
                                                                    );
                                                                }
                                                            )
                                                        )

                                                        : (

                                                            <p>
                                                                No PubMed papers found.
                                                            </p>
                                                        )
                                                    }

                                                </section>
                                            </section>
                                        </section>
                                    )}


                                    {/* ================================= */}
                                    {/* GAPS AND INTERPRETATIONS */}
                                    {/* ================================= */}
                                    {activeTab === "gaps" && (

                                        <section className="tab-content">

                                            <section className="review-section">
                                                <h2>
                                                    Alternative Interpretations
                                                </h2>

                                                {result.review?.alternative_interpretations?.length > 0
                                                    ? (

                                                        <ul className="review-list">

                                                            {result.review
                                                                .alternative_interpretations
                                                                .map(
                                                                    (interpretation, index) => (

                                                                        <li key={index}>

                                                                            {interpretation}

                                                                        </li>
                                                                    )
                                                                )}
                                                        </ul>
                                                    )

                                                    : (
                                                        <p>
                                                            No alternative interpretations identified.
                                                        </p>
                                                    )
                                                }
                                            </section>

                                            <section className="review-section">
                                                <h2>
                                                    Evidence Gaps
                                                </h2>

                                                {result.review?.evidence_gaps?.length > 0
                                                    ? (

                                                        <ul className="review-list">

                                                            {result.review
                                                                .evidence_gaps
                                                                .map(
                                                                    (gap, index) => (

                                                                        <li key={index}>

                                                                            {gap}

                                                                        </li>
                                                                    )
                                                                )}
                                                        </ul>
                                                    )

                                                    : (
                                                        <p>
                                                            No major evidence gaps identified.
                                                        </p>
                                                    )
                                                }

                                            </section>
                                        </section>
                                    )}
                                </div>
                            )
                        }



                        {/* ========================================== */}
                        {/* GRANT PROPOSAL RESULTS */}
                        {/* ========================================== */}
                        {grantProposal && (
                            <section className="grant-result-card">

                                {/* ========================================= */}
                                {/* RESULT HEADER */}
                                {/* ========================================= */}
                                <div className="grant-result-header">
                                    <div>
                                        <div className="grant-result-title-row">
                                            <div className="grant-result-icon">
                                                ✓
                                            </div>

                                            <div>

                                                <h2>
                                                    Grant Writing Support
                                                </h2>

                                                <p>
                                                    Generated proposal based on the supplied
                                                    hypothesis and scientific source material.
                                                </p>
                                            </div>
                                        </div>
                                    </div>

                                    <button
                                        type="button"
                                        className="app-button app-button-export"
                                        onClick={exportGrantProposalDocx}
                                    >
                                        ↓
                                        <span>
                                            Export DOCX
                                        </span>
                                    </button>
                                </div>

                                {/* ========================================= */}
                                {/* PROPOSAL DOCUMENT */}
                                {/* ========================================= */}
                                <div className="grant-proposal-document">

                                    {/* TITLE */}
                                    {grantProposal.title && (
                                        <section className="grant-proposal-section grant-proposal-title-section">

                                            <h1>
                                                {grantProposal.title}
                                            </h1>
                                        </section>
                                    )}

                                    {/* CUSTOM REQUIRED SECTIONS */}
                                    {grantRequiredSections?.trim() ? (

                                        <section className="grant-proposal-section">

                                            <div className="grant-proposal-text">

                                                {Array.isArray(
                                                    grantProposal.custom_sections
                                                ) &&
                                                    grantProposal.custom_sections.map(
                                                        (section, index) => (

                                                            <section
                                                                key={index}
                                                                className="grant-custom-section"
                                                            >

                                                                <h2 className="grant-custom-section-heading">
                                                                    {section.title}
                                                                </h2>

                                                                {section.content
                                                                    ?.split(/\n\s*\n/)
                                                                    .map(
                                                                        (
                                                                            paragraph,
                                                                            paragraphIndex
                                                                        ) => {

                                                                            const text =
                                                                                paragraph.trim();

                                                                            if (!text) {
                                                                                return null;
                                                                            }

                                                                            return (
                                                                                <p
                                                                                    key={
                                                                                        paragraphIndex
                                                                                    }
                                                                                    className="grant-custom-section-text"
                                                                                >
                                                                                    {renderTextWithCitations(text)}
                                                                                </p>
                                                                            );
                                                                        }
                                                                    )}

                                                            </section>
                                                        )
                                                    )}

                                            </div>

                                        </section>

                                    ) : (

                                        /* -------------------------------------------------
                                           STANDARD GRANT PROPOSAL STRUCTURE
                                           ------------------------------------------------- */

                                        <>

                                            {/* KNOWLEDGE GAP */}
                                            {grantProposal.knowledge_gap && (
                                                <section className="grant-proposal-section">

                                                    <h2>
                                                        Knowledge Gap
                                                    </h2>
                                                    <p>
                                                        {renderTextWithCitations(
                                                            grantProposal.knowledge_gap
                                                        )}
                                                    </p>
                                                </section>
                                            )}


                                            {/* CENTRAL HYPOTHESIS */}
                                            {(grantProposal.central_hypothesis ||
                                                grantHypothesis) && (

                                                    <section className="grant-proposal-section">

                                                        <h2>
                                                            Central Hypothesis
                                                        </h2>

                                                        <p className="grant-hypothesis-result">
                                                            {renderTextWithCitations(
                                                                grantProposal.central_hypothesis ||
                                                                grantHypothesis
                                                            )}
                                                        </p>

                                                    </section>
                                                )}


                                            {/* SPECIFIC AIMS */}
                                            {Array.isArray(
                                                grantProposal.specific_aims
                                            ) &&
                                                grantProposal.specific_aims.length > 0 && (

                                                    <section className="grant-proposal-section">

                                                        <h2>
                                                            Specific Aims
                                                        </h2>

                                                        <div className="grant-aims">

                                                            {grantProposal.specific_aims.map(
                                                                (aim, index) => {

                                                                    const aimTitle =
                                                                        typeof aim === "string"
                                                                            ? ""
                                                                            : (
                                                                                aim.title ||
                                                                                aim.aim ||
                                                                                `Aim ${index + 1}`
                                                                            );

                                                                    const aimDescription =
                                                                        typeof aim === "string"
                                                                            ? aim
                                                                            : (
                                                                                aim.description ||
                                                                                aim.rationale ||
                                                                                aim.text ||
                                                                                ""
                                                                            );

                                                                    return (
                                                                        <div
                                                                            key={index}
                                                                            className="grant-aim"
                                                                        >

                                                                            <h3>
                                                                                {aimTitle ||
                                                                                    `Aim ${index + 1}`}
                                                                            </h3>

                                                                            {aimDescription && (
                                                                                <p>
                                                                                    {renderTextWithCitations(
                                                                                        aimDescription
                                                                                    )}
                                                                                </p>
                                                                            )}

                                                                        </div>
                                                                    );
                                                                }
                                                            )}

                                                        </div>

                                                    </section>
                                                )}


                                            {/* RESEARCH STRATEGY */}
                                            {grantProposal.research_strategy && (
                                                <section className="grant-proposal-section">

                                                    <h2>
                                                        Research Strategy / Experimental Approach
                                                    </h2>

                                                    <p>
                                                        {renderTextWithCitations(
                                                            grantProposal.research_strategy
                                                        )}
                                                    </p>

                                                </section>
                                            )}


                                            {/* EXPECTED OUTCOMES */}
                                            {grantProposal.expected_outcomes && (
                                                <section className="grant-proposal-section">

                                                    <h2>
                                                        Expected Outcomes
                                                    </h2>

                                                    <p>
                                                        {renderTextWithCitations(
                                                            grantProposal.expected_outcomes
                                                        )}
                                                    </p>

                                                </section>
                                            )}


                                            {/* ALTERNATIVE OUTCOMES */}
                                            {grantProposal.alternative_outcomes && (
                                                <section className="grant-proposal-section">

                                                    <h2>
                                                        Alternative Outcomes and Interpretation
                                                    </h2>

                                                    <p>
                                                        {renderTextWithCitations(
                                                            grantProposal.alternative_outcomes
                                                        )}
                                                    </p>

                                                </section>
                                            )}


                                            {/* SIGNIFICANCE */}
                                            {grantProposal.significance && (
                                                <section className="grant-proposal-section">

                                                    <h2>
                                                        Significance / Impact
                                                    </h2>

                                                    <p>
                                                        {renderTextWithCitations(
                                                            grantProposal.significance
                                                        )}
                                                    </p>

                                                </section>
                                            )}


                                            {/* CONTINUOUS PROPOSAL */}
                                            {grantProposal.continuous_proposal && (
                                                <section className="grant-proposal-section">

                                                    <h2>
                                                        Continuous Proposal Text
                                                    </h2>

                                                    <div className="grant-continuous-text">

                                                        {grantProposal.continuous_proposal
                                                            .split(/\n\s*\n/)
                                                            .map(
                                                                (paragraph, index) => (

                                                                    <p key={index}>
                                                                        {renderTextWithCitations(
                                                                            paragraph
                                                                        )}
                                                                    </p>
                                                                )
                                                            )}

                                                    </div>

                                                </section>
                                            )}

                                        </>
                                    )}

                                    {/* REFERENCES */}
                                    {Array.isArray(
                                        grantProposal.references
                                    ) &&
                                        grantProposal.references.length > 0 && (
                                            <section className="grant-proposal-section grant-references-section">

                                                <h2>
                                                    References
                                                </h2>

                                                <div className="grant-references">

                                                    {grantProposal.references.map(
                                                        (reference, index) => {

                                                            const referenceNumber =
                                                                typeof reference === "string"
                                                                    ? index + 1
                                                                    : (
                                                                        reference.number ||
                                                                        index + 1
                                                                    );

                                                            const referenceText =
                                                                typeof reference === "string"
                                                                    ? reference
                                                                    : (
                                                                        reference.reference ||
                                                                        ""
                                                                    );

                                                            return (
                                                                <div
                                                                    key={index}
                                                                    id={`reference-${referenceNumber}`}
                                                                    className="grant-reference"
                                                                >
                                                                    <strong>
                                                                        [{referenceNumber}]
                                                                    </strong>{" "}

                                                                    {renderCitationWithLinks(
                                                                        referenceText
                                                                    )}
                                                                </div>
                                                            );
                                                        }
                                                    )}

                                                </div>
                                            </section>
                                        )}
                                </div>
                            </section>

                        )}

                    </main >
                </>
            )}

        </div >
    );
}

export default App;
