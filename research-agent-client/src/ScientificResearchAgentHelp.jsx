import React, { useState } from "react";
import ReactMarkdown from "react-markdown";


function HelpModuleDecisionTree() {
    const [stage, setStage] = useState("start");
    const [recommendation, setRecommendation] = useState(null);

    const choose = (module, description, nextStep) => {
        setRecommendation({ module, description, nextStep });
        setStage("result");
    };

    const reset = () => {
        setStage("start");
        setRecommendation(null);
    };

    return (
        <div className="help-decision-tree">
            <h2 className="help-decision-title">
                Which ResearchAgent Module Should I Use?
            </h2>

            <p className="help-decision-intro">
                Answer the following questions to identify the module that best matches your research objective.
            </p>

            {stage === "start" && (
                <>
                    <h3 className="help-decision-question">
                        What do you want to work with?
                    </h3>

                    <div className="help-decision-options">
                        <button
                            type="button"
                            className="help-decision-option"
                            onClick={() => choose(
                                "Local PDF Literature Review",
                                "Use this module to analyse and synthesize PDF articles stored on your computer. Select a folder or individual PDF files, enter your research question, and configure the length and structure of the overview.",
                                "Select Local PDF Literature Review from the Research task menu."
                            )}
                        >
                            <span>I have PDF articles on my computer</span>
                            <span className="help-decision-arrow">→</span>
                        </button>

                        <button
                            type="button"
                            className="help-decision-option"
                            onClick={() => choose(
                                "Web of Science Literature Review",
                                "Use this module to create an abstract-based literature overview from records exported from Web of Science. Export records with Full Record and Abstract fields where possible.",
                                "Import your RIS, CSV, TXT, or TSV export in the Web of Science Literature Review module."
                            )}
                        >
                            <span>I have an exported Web of Science file</span>
                            <span className="help-decision-arrow">→</span>
                        </button>

                        <button
                            type="button"
                            className="help-decision-option"
                            onClick={() => setStage("search")}
                        >
                            <span>I want to search or work with scientific literature</span>
                            <span className="help-decision-arrow">→</span>
                        </button>
                    </div>
                </>
            )}

            {stage === "search" && (
                <>
                    <h3 className="help-decision-question">
                        What would you like to achieve?
                    </h3>

                    <div className="help-decision-options">
                        <button
                            type="button"
                            className="help-decision-option"
                            onClick={() => choose(
                                "Evidence assessment",
                                "Evaluate scientific evidence for a specific research question. The module searches PubMed abstracts and/or Zotero full texts and helps identify consistent findings, conflicting results, limitations, and evidence gaps.",
                                "Choose Evidence assessment and define your research question and search settings."
                            )}
                        >
                            <span>I want to evaluate evidence for a specific research question</span>
                            <span className="help-decision-arrow">→</span>
                        </button>

                        <button
                            type="button"
                            className="help-decision-option"
                            onClick={() => choose(
                                "Literature summary",
                                "Create an integrated overview of existing scientific knowledge on a topic, based on publications retrieved through PubMed and/or Zotero.",
                                "Choose Literature summary, enter your topic and purpose, and configure the target length and required sections."
                            )}
                        >
                            <span>I want an overview of existing scientific knowledge on a topic</span>
                            <span className="help-decision-arrow">→</span>
                        </button>

                        <button
                            type="button"
                            className="help-decision-option"
                            onClick={() => choose(
                                "Scientific writing",
                                "Generate structured scientific text from a research topic and selected publications supplied from Zotero.",
                                "Choose Scientific writing, define the topic, and select or provide the relevant scientific material."
                            )}
                        >
                            <span>I want to generate structured scientific text based on selected publications</span>
                            <span className="help-decision-arrow">→</span>
                        </button>

                        <button
                            type="button"
                            className="help-decision-option"
                            onClick={() => choose(
                                "Grant Writing Support",
                                "Develop a structured research proposal from a central hypothesis and supporting scientific source material.",
                                "Choose Grant Writing Support and provide the central hypothesis, source material, and any grant-specific requirements."
                            )}
                        >
                            <span>I want to develop a research grant proposal</span>
                            <span className="help-decision-arrow">→</span>
                        </button>
                    </div>

                    <button
                        type="button"
                        className="help-decision-reset"
                        onClick={reset}
                    >
                        ← Back to first question
                    </button>
                </>
            )}

            {stage === "result" && recommendation && (
                <div className="help-decision-result">
                    <div className="help-decision-result-label">
                        Recommended module
                    </div>

                    <h3>{recommendation.module}</h3>

                    <p>{recommendation.description}</p>

                    <p>
                        <strong>Next step:</strong> {recommendation.nextStep}
                    </p>

                    <button
                        type="button"
                        className="help-decision-reset"
                        onClick={reset}
                    >
                        ← Start again
                    </button>
                </div>
            )}
        </div>
    );
}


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

# Which ResearchAgent Module Should I Use?

Choose the module that best matches your research objective.

## 1. Do you already have scientific papers or literature records?

- **PDF articles stored on your computer:** Use **Local PDF Literature Review** to analyse and synthesize the selected PDF documents.
- **An exported Web of Science records file:** Use **Web of Science Literature Review** to generate an abstract-based literature overview.

## 2. Do you want to evaluate scientific evidence for a specific research question?

Use **Evidence assessment**. This module evaluates evidence for a defined research question using a configurable search in PubMed abstracts and/or Zotero full texts.

## 3. Do you want an overview of existing scientific knowledge on a topic?

Use **Literature summary**. This module synthesizes findings from publications retrieved through PubMed and/or Zotero.

## 4. Do you want to generate structured scientific text based on selected publications?

Use **Scientific writing**. This module creates scientific text using a research topic and papers supplied from Zotero.

## 5. Do you want to develop a research grant proposal?

Use **Grant Writing Support**. This module helps develop a structured proposal based on a central hypothesis and supporting scientific source material.

> **Tip:** Evidence Assessment focuses on evaluating evidence for a specific question, whereas Literature Summary provides a broader synthesis of existing knowledge. Scientific Writing uses selected publications to generate structured scientific text, while Grant Writing Support focuses on developing a research project.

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

# Module 1: Evidence assessment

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

The **Re-analysis paper selection** panel allows you to control which publications will be included in the next evidence re-analysis and which of those publications will be considered in the next critical review.

These are two separate selection steps.

### 1. Select papers for re-analysis

The application initially includes publications that were automatically selected during the original evidence assessment.

You can modify this selection using the following controls:

- **Remove from re-analysis** excludes an automatically selected paper from the next re-analysis.
- **Restore to re-analysis** restores a previously removed paper.
- **Add to re-analysis** includes an additional retrieved paper that was not automatically selected.
- **Remove** excludes a manually added paper from the next re-analysis.

You can also use **Add paper** to search PubMed by title, PMID, DOI, or keywords and add another publication to the analysis.

The application remembers manually added papers and removal decisions when the analysis is saved in Analysis History.

### 2. Select papers for the next critical review

The critical-review selection is independent of the initial automatic selection for re-analysis, but it is restricted to papers included in the next re-analysis.

Use the following controls:

- **Remove from review** excludes a paper that was used in the original critical review.
- **Restore to review** makes a previously excluded paper eligible for the next critical review again.
- **Add to review** explicitly includes an eligible paper that was not used in the original critical review.
- **Remove from review** can also undo a previous manual addition.

A paper must be included in the next re-analysis to be eligible for the next critical review. Therefore, removing a paper from re-analysis also prevents it from being included in the next critical review, regardless of its previous review selection.

### 3. Understand the selection summary

The selection panel displays two counts:

- **Papers selected for re-analysis** – the total number of publications that will be processed again.
- **Papers selected for the next critical review** – the number of eligible publications selected for the critical review.

The breakdown into automatically selected, manually added, and manually removed papers helps you monitor changes to the original selection.

### 4. Run the re-analysis

After reviewing both selections:

1. Check the number of papers selected for re-analysis.
2. Check the number selected for the next critical review.
3. Choose **Re-analyze Evidence**.
4. Confirm the paper count when prompted.
5. Wait for the new evidence assessment and critical review to be generated.

The new analysis uses the selected publications and the current research question. The original analysis remains available in Analysis History.

**Tip:** Removing a paper from the critical review does not necessarily remove it from re-analysis. If you want to exclude a publication from both stages, remove it from re-analysis. If you only want to exclude it from the critical review while retaining it for evidence processing, use **Remove from review** instead.

---

# Module 2: Literature summary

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

# Module 3: Scientific writing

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

# Module 4: Local PDF Literature Review

The **Local PDF Literature Review** module analyzes PDF articles stored on your computer and produces an integrated scientific literature overview. **Zotero is not required.**

## Select PDF files

1. Enter the research question or topic that the overview should address.
2. Select either a folder containing PDF articles or individual PDF files. You can use either selection method.
3. Check the list and number of selected files.
4. Choose **Generate literature overview** to start the analysis.

The application extracts available text from each PDF, creates an article-level analysis, and then synthesizes the analyses into a coherent overview. Scanned or image-only PDFs may require OCR before their text can be extracted reliably.

## Literature overview settings

You can configure the length and structure of the final overview:

- **Target words** sets the desired word limit. When specified, it takes precedence over the page setting.
- **Target pages** provides an alternative length setting. The application estimates approximately **600 words per page**; the final page count can vary with Word formatting, margins, font size, and spacing.
- **Required sections** lets you define the headings and their order. Enter one section per line. The synthesis is instructed to follow this structure.

For example, a 10-page target corresponds to approximately 6,000 words. Word/page settings guide the length of the generated text; they do not guarantee an exact number of formatted pages.

## Progress and stopping

During processing, the application displays the current batch and progress percentage. PDF analysis can take some time, particularly when many or large files are selected. Use **Stop analysis** if you need to interrupt a running analysis.

## Evidence and citations

The final overview is a synthesis of the uploaded PDFs and their article-level analyses; it is **not an exhaustive database search**. The text should distinguish findings reported by individual studies from cross-study interpretation, and should not introduce unsupported results or references.

Where source information is available, citations identify the source PDF filename and relevant page number. Review the reference list and check important statements against the original articles.

Choose **Export overview to Word (.docx)** to save the overview and its references.

---

# Module 5: Web of Science Literature Review

The **Web of Science Literature Review** module creates a structured, abstract-based overview from records exported from Web of Science.

## Institutional access and export

1. If needed, enter your institution's login or proxy URL and choose **Save and open login**.
2. Sign in through your institution and search Web of Science.
3. Export the records, ideally including **Full Record and Abstract** fields.
4. Import the export file into Research Agent. Supported formats are **RIS, CSV, TXT, and TSV**.
5. Enter the research question or topic and choose **Generate abstract-based overview**.

The institutional login URL is saved in this browser for convenience. Research Agent does not request or store your institutional password.

## Scope and limitations

The overview is based only on the bibliographic fields and abstracts present in the imported export. Full-text access is not assumed, and the module does not independently retrieve or verify the full text of every record.

The number of imported records and the completeness of their abstracts can affect the result. Interpret conclusions in light of the coverage and completeness of the export.

Review the overview and its numbered references, then choose **Export overview to Word (.docx)** to save it.

---

# Module 6: Grant Writing Support

The **Grant Writing Support** module assists in developing a structured research proposal from a central hypothesis and scientific source material.

## Required information

At minimum, provide:

- **Central hypothesis** — the principal, testable hypothesis that the proposed research will address.
- **Source material** — the scientific background, literature review, preliminary findings, or other text that should form the factual basis of the proposal.

The generator is intended to develop the supplied material into a proposal. It should not invent unsupported findings or references.

## Grant requirements and length

The optional grant requirements allow you to specify:

- **Target words** — the desired proposal length in words.
- **Target pages** — an alternative length setting, estimated at approximately **600 words per page**.
- **Required sections** — the headings required by the grant call, entered one per line.

For example, a 10-page target corresponds to approximately 6,000 words. Word/page settings guide the length of the generated proposal; the final number of formatted pages can vary with document layout. If both word and page targets are supplied, the word target is used as the more direct length instruction.

## Proposal generation

Choose a **Proposal length** setting (for example, **Concise**) and select **Generate Grant Writing Support**. The selected length controls the general level of detail, while the target word/page settings and required sections provide additional constraints.

When you specify required sections, the structure requested by the funding call takes precedence over an automatically added standard structure. If no sections are specified, the generator can use an appropriate scientific grant structure.

Depending on the requirements and supplied material, a proposal may include sections such as:

- Introduction / Scientific background
- Knowledge gap and rationale
- Central hypothesis
- Specific aims
- Research strategy / Experimental approach
- Expected outcomes and outputs
- Alternative outcomes and interpretation
- Significance / Impact

## Generated proposal and export

The generated proposal is displayed in a separate **Grant Writing Support** result panel. Review the title, headings, paragraphs, and scientific content. Use **Export DOCX** to download the proposal as a Word document for further editing.

## Citations and references

Grant Writing Support document citations are clickable where citation links are available. Clicking a citation takes you to the corresponding reference. DOIs in the reference list are clickable and open the corresponding DOI webpage.

Before using the proposal in a grant application, verify the scientific claims and references against the original sources and ensure that the proposed experiments, methods, and expected outcomes are appropriate for the funding call.

---

# Analysis History

The **Analysis History** section stores previously completed analyses. It allows you to return to previous work without repeating the analysis.

## Show or hide history

Use the arrow next to **Analysis History** to expand or collapse the history section.

## Favorites

Use **☆ Favorites** to focus on analyses that have been marked as favorites. The Favorites control filters the history list; select it again to return to all analyses.

## Refresh

Use **Refresh** to reload the stored analysis history.

Select a previous analysis to reopen its results. Available controls can depend on the type of analysis and the analysis being viewed.

---

# Reviewing AI-Generated Results

AI-generated scientific text should always be reviewed before use.

Pay particular attention to:

## Scientific accuracy

Check whether generated statements accurately represent the scientific evidence and whether conclusions are supported by the cited studies.

## References

Verify that important statements are supported by the cited publication. Check bibliographic details and DOI links against the original source.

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

In Grant Writing Support documents, distinguish clearly between:

- existing scientific knowledge;
- preliminary findings;
- proposed experiments.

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

                <HelpModuleDecisionTree />

                <ReactMarkdown>
                    {helpContent}
                </ReactMarkdown>

                <button
                    type="button"
                    className="help-back-to-top"
                    onClick={() =>
                        window.scrollTo({
                            top: 0,
                            behavior: "smooth"
                        })
                    }
                    aria-label="Scroll to the top of the Help page"
                    title="Back to top"
                >
                    ↑ Top
                </button>

            </div>

        </section>
    );
}
