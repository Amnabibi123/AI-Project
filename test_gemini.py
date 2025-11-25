import os
from google import genai
from google.genai.errors import APIError

# 1. API Key Check and Setup
try:
    # NOTE: Your key should be set as an environment variable (GEMINI_API_KEY)
    client = genai.Client() 
except Exception as e:
    print(f"Setup Error: {e}")
    print("❌ Please ensure the 'google-genai' library is installed and GEMINI_API_KEY is set correctly.")
    exit()

# 2. Test Model Connection (Using the stable model)
MODEL_NAME = "gemini-2.5-flash"

print(f"Attempting connection with model: {MODEL_NAME}")

try:
    # Test generate content call
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents="Say hello to me in a friendly way and use a simple emoji."
    )

    # 3. Success Output
    if response.text:
        print(f"\nAPI working ✅ --> {response.text}")
    else:
        print("API working ✅ but received an empty response.")

except APIError as e:
    # 4. Handle API Errors (like the 404 you got)
    print(f"\nAPI Error ❌: {e}")
    print("Tip: Check if the model name is correct, or if your API Key supports the model.")

except Exception as e:
    print(f"\nUnknown Error: {e}")