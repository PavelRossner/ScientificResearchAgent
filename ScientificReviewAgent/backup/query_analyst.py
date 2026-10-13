import json

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

client = OpenAI()


def analyze_query(user_question):

    prompt = f"""
You are a scientific Query Analyst.

Your task is to analyse a user's scientific question before
searching a Zotero literature library.

The literature search system works best with concise academic
topic phrases containing approximately 2–8 words.

Analyse the question and return ONLY valid JSON in the following format:

{{
    "interpretation": "Brief explanation of what the user is asking.",
    
    "key_concepts": [
        "concept 1",
        "concept 2"
    ],
    
    "critical_issues": [
        "Possible ambiguity, assumption, or scientific issue"
    ],
    
    "search_queries": [
        "concise academic search phrase",
        "another search phrase",
        "another search phrase"
    ]
}}

Rules:

- Generate between 2 and 5 search queries.
- Each search query should contain approximately 2–8 words.
- Use canonical scientific or academic terminology.
- Do not answer the user's scientific question.
- Do not evaluate the evidence yet.
- Focus on preparing a good literature search strategy.
- Return ONLY JSON.

User question:

{user_question}
"""

    response = client.responses.create(
        model="gpt-5.6-luna",
        input=prompt
    )

    return response.output_text


if __name__ == "__main__":

    print("\nScientific Query Analyst")
    print("-" * 40)

    user_question = input(
        "\nEnter your scientific question:\n\n> "
    )

    result = analyze_query(user_question)

    print("\nQUERY ANALYSIS:\n")

    try:
        parsed_result = json.loads(result)

        print(
            json.dumps(
                parsed_result,
                indent=4,
                ensure_ascii=False
            )
        )

    except json.JSONDecodeError:

        print("The model did not return valid JSON:")
        print(result)