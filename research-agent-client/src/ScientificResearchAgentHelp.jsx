import ReactMarkdown from "react-markdown";

export default function ScientificResearchAgentHelp() {

        const helpContent = `**Scientific Research Agent** is an AI-assisted application for scientific literature searching, evidence assessment, research synthesis, scientific writing, and grant proposal development.

The application can search scientific literature using **PubMed and Zotero**, analyse and synthesize scientific publications, generate structured scientific text, and assist with the preparation of research proposals.

> **Important:** AI-generated content is intended as research aid and draft material. Always verify important scientific statements, interpretations, references, numerical data, and experimental details against the original scientific literature before using the material in a publication, report, thesis, or grant application.

---

# Getting Started

## Choose a research task

Open **Scientific Research Agent** and choose a task from the **Research task** menu:

- **Evidence assessment** evaluates evidence for a research question using a configurable search in PubMed and/or Zotero.
- **Literature summary** synthesizes knowledge on a topic from publications found in PubMed and/or Zotero.
- **Scientific writing** creates structured text from a topic and papers supplied from Zotero.
- **Local PDF Literature Review** reviews PDF articles selected from your computer.
- **Web of Science Literature Review** creates an overview from an exported Web of Science records file.
- **Grant proposal** develops a proposal from a central hypothesis and supporting scientific material.

## OpenAI API key

AI-assisted functions require an OpenAI API key.

Enter or update the key in the application settings.

The API key is used to communicate with the AI service.

## Zotero

Functions using your Zotero library require **Zotero to be running**.

If Zotero is unavailable, the application will report that the Zotero connection could not be established.

---

# Literature Search

Literature searching is used by several of the analysis modules.

The search based modules can search:

- **Zotero + PubMed**
- **Zotero only**
- **PubMed only**

## Search settings

### Search source

Select where the literature should be searched.

**Zotero + PubMed**  
Search both your local Zotero library and PubMed.

**Zotero only**  
Search publications available through Zotero.

**PubMed only**  
Search PubMed.

### Search queries

Defines the maximum number of search queries that the AI can generate for the research question.

A larger number can provide broader coverage but may increase search time and the number of retrieved papers.

### Papers per query

Defines the maximum number of publications retrieved for each search query.

### Maximum total papers

Defines the overall maximum number of publications retrieved across all queries.

This provides a safety limit on the size of the literature set.

---

# Evidence assessment

The **Evidence assessment** module helps organize and analyse scientific evidence related to a research question.

## Typical workflow

1. Define the research question.
2. Configure the literature search.
3. Search the literature.
4. Review the retrieved publications.
5. Generate the evidence assessment.
6. Examine the resulting conclusions and supporting evidence.

The module can help identify:

- consistent findings;
- conflicting findings;
- evidence supporting a particular conclusion;
- limitations of the available studies;
- areas where evidence is limited or uncertain.

The resulting assessment should be critically reviewed against the original publications. The results include paper selection controls for a later re-analysis and critical review.

## Re-analyze selected papers

In an evidence assessment, use **Add paper** to search PubMed by title, PMID, DOI, or keywords and add a result to the next re-analysis. Use the paper controls to remove papers from re-analysis or from the next critical review. These are separate selections; check their counts in the **Re-analysis paper selection** panel, then choose **Re-analyze Evidence** and confirm the paper count.

The analysis history lets you reopen a previous analysis before changing its selections. Available controls can depend on the analysis being viewed.

---

# Literature summary

The **Literature summary** module creates an integrated summary of a collection of scientific publications.

It is useful when you have multiple papers and want to obtain a structured overview of current knowledge.

## Main inputs

You can specify:

- research topic;
- purpose of the summary;
- target words;
- target pages;
- required sections.

## Target words

**Target words** specifies the desired approximate length of the summary.

For example:

**Target words: 4,000**

The application generates and, when necessary, expands the summary toward the requested length.

## Target pages

You can alternatively specify an approximate document length.

The application uses approximately:

**1 page ≈ 600 words**

| Target pages | Approximate words |
|---:|---:|
| 5 | 3,000 |
| 10 | 6,000 |
| 15 | 9,000 |
| 20 | 12,000 |

These values are approximate and depend on document formatting.

## Required sections

You can specify your own structure, for example:

**Introduction**  
**Current knowledge**  
**Research gap**  
**Future directions**

The generated summary will be reorganized according to the requested structure.

---

# Scientific writing

The **Scientific writing** module assists with preparing structured scientific text from selected scientific information.

It can be used to transform information from the literature into coherent scientific prose.

## Typical workflow

1. Define the research topic or question.
2. Search or select relevant publications.
3. Provide the scientific material to be used.
4. Generate the scientific text.
5. Review the generated text.
6. Verify citations and scientific claims.
7. Export the result if required.

## Research themes

When several research themes are identified, the application can organize findings into separate thematic sections.

## Citations

In-text citations are clickable.

For example:

> Recent studies have reported changes in epithelial barrier function **[8,12]**.

Clicking **[8]** or **[12]** takes you directly to the corresponding reference.

## DOI links

DOIs in the reference list are clickable.

Clicking a DOI opens the corresponding DOI page in a new browser tab.

---

# Local PDF Literature Review

Choose **Local PDF Literature Review** from the **Research task** menu. Enter a research question or topic, then select a folder of PDFs or individual PDF files. Choose **Generate literature overview** to extract available text, summarize articles, and synthesize an overview. Scanned or image-only PDFs require OCR before their text can be analyzed. Review the overview and references, then choose **Export overview to Word (.docx)** if you need a document.

---

# Web of Science Literature Review

Choose **Web of Science Literature Review** from the **Research task** menu. If needed, enter your institution's login or proxy URL and choose **Save and open login**. Sign in through your institution, search Web of Science, and export records, ideally with full record and abstract fields. Import a RIS, CSV, TXT, or TSV export, enter the research question or topic, and choose **Generate abstract-based overview**. The overview is based on information in the export, including available abstracts. Review its references and use **Export overview to Word (.docx)** to save it.

The login URL is saved in this browser for convenience. Research Agent does not request or store your institutional password.

---

# Grant proposal

The **Grant proposal** module assists in developing a structured research proposal from a central hypothesis and scientific source material.

## Required information

At minimum, provide:

- **Central hypothesis**
- **Source text**

Additional options include:

- proposal length;
- target words;
- target pages;
- required sections.

## Central hypothesis

Enter the principal scientific hypothesis that the proposed research will investigate.

A clearly formulated and experimentally testable hypothesis generally provides a stronger basis for generating a focused proposal.

## Target words

Specify the desired approximate proposal length.

For example:

**Target words: 6,000**

The application first generates the proposal and then expands it toward the requested target length when necessary.

## Target pages

A target page count can also be specified.

The approximate conversion is:

**1 page ≈ 600 words**

For example:

**10 pages ≈ 6,000 words**

## Required sections

You can define your own proposal structure.

For example:

**Introduction**  
**Specific Aims**  
**Methods**  
**Expected Outputs**  
**Limitations**

The proposal will be reorganized into the requested sections.

## Standard proposal structure

Depending on the selected format, the proposal can include:

- Knowledge Gap
- Central Hypothesis
- Specific Aims
- Research Strategy / Experimental Approach
- Expected Outcomes
- Alternative Outcomes and Interpretation
- Significance / Impact

## Citations and references

Grant proposal citations are clickable in the same way as Scientific writing citations.

For example:

> Microplastic exposure may affect intestinal barrier integrity **[12,15]**.

Clicking a citation takes you to the corresponding reference.

DOIs in the reference list are clickable and open the corresponding DOI webpage.

---

---

# Analysis History

The **Analysis History** section stores previously completed analyses.

It allows you to return to previous work without repeating the analysis.

## Show or hide history

Use the arrow next to **Analysis History** to expand or collapse the history section.

## Favorites

Use **☆ Favorites** to focus on analyses that have been marked as favorites.

## Refresh

Use **Refresh** to reload the stored analysis history.

---

# Reviewing AI-Generated Results

AI-generated scientific text should always be reviewed before use.

Pay particular attention to:

## Scientific accuracy

Check whether generated statements accurately represent the scientific evidence.

## References

Verify that important statements are supported by the cited publication.

## Interpretation

Check whether the application has distinguished between:

- established findings;
- observations from individual studies;
- proposed mechanisms;
- hypotheses;
- future research directions.

## Numerical information

Always verify numerical values, sample sizes, concentrations, effect sizes, percentages, and other quantitative information against the original publication.

## Proposed research

In grant proposals, distinguish clearly between:

- existing scientific knowledge;
- preliminary findings;
- proposed experiments.

---

# Exporting Results

Use the export available in the selected task. Literature overviews provide **Export overview to Word (.docx)**; other analysis results provide **Export to DOCX** or **Export DOCX**. The standard analysis view also offers **Export Report** and **Export JSON**.

Recommended workflow:

1. Generate the result.
2. Review the text on screen.
3. Check citations and references.
4. Export to DOCX.
5. Open the document in Microsoft Word.
6. Perform final scientific and editorial editing.

Always check the exported document for:

- headings;
- paragraph structure;
- citations;
- references;
- DOI links;
- page layout.

---

# Recommended Research Workflow

For a new research topic:

### 1. Define the research question

Formulate the scientific question or hypothesis as precisely as possible.

### 2. Search the literature

Configure the search source and search limits and retrieve relevant publications.

### 3. Review the literature

Check the retrieved publications and identify the studies relevant to your question.

### 4. Assess the evidence

Use **Evidence assessment** to organize and evaluate the available evidence.

### 5. Create a research summary

Use **Literature summary** to synthesize findings from multiple publications.

### 6. Prepare scientific text

Use **Scientific writing** to develop structured scientific prose.

### 7. Develop a grant proposal

Use **Grant proposal** to transform the scientific rationale into a structured research proposal.

### 8. Review and verify

Check the generated material against the original publications.

### 9. Export

Export the final draft to Microsoft Word for further editing.

---

# Quick Reference

| Module | Purpose |
|---|---|
| **Evidence assessment** | Organize and assess scientific evidence |
| **Literature summary** | Synthesize findings from multiple papers |
| **Scientific writing** | Prepare structured scientific text |
| **Local PDF Literature Review** | Review PDFs selected from your computer |
| **Web of Science Literature Review** | Review records imported from a Web of Science export |
| **Grant proposal** | Develop a research proposal |
| **Literature Search** | Find relevant scientific publications for search-based tasks |
| **Paper re-analysis controls** | Add or remove papers for re-analysis and critical review |
| **Analysis History** | Reopen previous analyses |
| **Favorites** | Quickly access important analyses |
| **DOCX Export** | Transfer results to Microsoft Word |
| **Citation links** | Navigate from citations to references |
| **DOI links** | Open the original publication |

---

# Important Reminder

**Scientific Research Agent is an AI-assisted research tool.**

It can reduce the time required for literature searching, organization, synthesis, and drafting, but it does not replace scientific judgment.

Before submitting or publishing AI-assisted material:

- verify the scientific claims;
- read the key original publications;
- check important references;
- verify numerical information;
- check the interpretation of evidence;
- make sure the final text accurately reflects your scientific conclusions.
`;

        return (
            <section className="research-card help-card">

                <div className="help-header">
                    <div className="section-icon">
                        ?
                    </div>

                    <div>
                        <h1 className="help-title">
                            Scientific Research Agent
                        </h1>

                        <p className="help-subtitle">
                            User Guide
                        </p>
                    </div>
                </div>

                <div className="help-content">

                    <ReactMarkdown>
                        {helpContent}
                    </ReactMarkdown>

                </div>

            </section>
        );
    }


    // ==========================================
