from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI()

print("Sending test request to OpenAI...")

response = client.responses.create(
    model="gpt-5.6-luna",
    input="Reply with exactly: OpenAI API connection successful."
)

print("\nResponse:")
print(response.output_text)