import json

from dotenv import load_dotenv
from openai import OpenAI


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

client = OpenAI()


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