import os



class GeminiService:
    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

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
                self.client = genai.Client(api_key=self.api_key)
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt.strip()
            )

            text = response.text if response.text else "No response was generated."

            return {
                "success": True,
                "message": text
            }

        except Exception as error:

            error_text = str(error)
            print("GEMINI MODEL:", self.model, flush=True)
            print("GEMINI ERROR TYPE:", type(error).__name__, flush=True)
            print("GEMINI ERROR:", error_text, flush=True)

            if "401" in error_text or "403" in error_text or "API_KEY_INVALID" in error_text:
                return {"success": False, "message": "Gemini rejected the API credentials. Check your key and project permissions in .env, then restart Flask."}
            # Gemini server is busy
            if "503" in error_text or "UNAVAILABLE" in error_text:
                return {
                    "success": False,
                    "message": (
                        "🤖 BookSphere AI is temporarily busy because "
                        "Gemini is experiencing high demand.\n\n"
                        "Please wait a minute and try again."
                    )
                }

            # API quota exceeded
            if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
                return {
                    "success": False,
                    "message": (
                        "⚠️ Gemini API request limit reached.\n\n"
                        "Please try again later."
                    )
                }

            # Wrong model name
            if "404" in error_text or "NOT_FOUND" in error_text:
                return {
                    "success": False,
                    "message": (
                        "⚠️ The configured Gemini model could not be found.\n"
                        "Please check your GEMINI_MODEL setting."
                    )
                }

            # Any other error
            return {
                "success": False,
                "message": (
                    "❌ BookSphere AI couldn't complete your request.\n\n"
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