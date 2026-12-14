import os
import logging
import time

logger = logging.getLogger(__name__)


class GeminiService:

    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        )

        self.fallback_model = os.getenv(
            "GEMINI_FALLBACK_MODEL",
            "gemini-3.1-flash-lite"
        )

        self.models = list(dict.fromkeys([
            self.model,
            self.fallback_model
        ]))

        self.client = None

    def is_configured(self):
        return bool(self.api_key)

    def generate_response(self, prompt):

        if not self.api_key:
            return {
                "success": False,
                "message": "Gemini API key is not configured."
            }

        if not prompt or not prompt.strip():
            return {
                "success": False,
                "message": "Please enter a message."
            }

        try:
            if self.client is None:
                from google import genai
                from google.genai import types

                self.client = genai.Client(
                    api_key=self.api_key,
                    http_options=types.HttpOptions(
                        timeout=15000,
                        retry_options=types.HttpRetryOptions(
                            attempts=1
                        )
                    )
                )

        except Exception as error:
            logger.error(
                "Gemini initialization failed: %s",
                type(error).__name__
            )

            return {
                "success": False,
                "message": "Unable to initialize Gemini."
            }

        for model in self.models:

            try:
                print("TRYING GEMINI:", model, flush=True)

                response = self.client.models.generate_content(
                    model=model,
                    contents=prompt.strip()
                )

                answer = response.text

                if not answer or not answer.strip():
                    print("GEMINI EMPTY RESPONSE", flush=True)
                    continue

                print("GEMINI SUCCESS:", model, flush=True)

                return {
                    "success": True,
                    "message": answer,
                    "model": model
                }

            except Exception as error:

                code = str(getattr(error, "code", ""))
                error_text = str(error).upper()

                print(
                    "GEMINI FAILED:",
                    model,
                    type(error).__name__,
                    code,
                    flush=True
                )

                if (
                    code in ("401", "403")
                    or "API_KEY_INVALID" in error_text
                ):
                    return {
                        "success": False,
                        "message": (
                            "Gemini rejected the API credentials. "
                            "Please check your API key."
                        )
                    }

                if code == "400":
                    return {
                        "success": False,
                        "message": "Gemini rejected the request."
                    }

                time.sleep(1)

        return {
            "success": False,
            "message": (
                "BookSphere AI is temporarily unavailable. "
                "Please try again in a few moments."
            )
        }

    def recommend_books(self, user, books, request_text):
        library_text = []

        for book in books:
            library_text.append(
                f"""
                Title: {book.title}
                Author: {book.author}
                Genre: {book.genre or "Unknown"}
                Status: {book.status}
                Progress: {book.progress}%
                """
            )

        saved_library = "\n".join(library_text)

        prompt = f"""
You are BookSphere AI, a professional reading assistant.

User:
Username: {user.username}

Saved library:
{saved_library if saved_library else "The user has not saved any books yet."}

User request:
{request_text}

Recommend suitable real books.

For every recommendation provide:
1. Title
2. Author
3. Genre
4. Difficulty
5. Why it matches the user
6. Suggested reading order

Do not invent nonexistent books.
Keep the response clear and structured.
"""

        return self.generate_response(prompt)

    def summarize_book(self, title, author, description):
        prompt = f"""
Create a spoiler-free summary of this book.

Title: {title}
Author: {author}
Description: {description}

Include:
- Short overview
- Main themes
- Reading difficulty
- Who should read it
- Three key learning points
"""

        return self.generate_response(prompt)

    def generate_reading_plan(self, books, days):
        titles = ", ".join(book.title for book in books)

        prompt = f"""
Create a {days}-day reading plan for these books:

{titles}

Include:
- Daily reading targets
- Suggested order
- Revision days
- Notes activity
- Progress checkpoints
"""

        return self.generate_response(prompt)