import requests


class GutenbergService:

    BASE_URL = "https://gutendex.com/books/"

    def search_books(self, query, max_results=12):

        response = requests.get(
            self.BASE_URL,
            params={
                "search": query,
                "copyright": "false"
            },
            timeout=10
        )

        response.raise_for_status()

        return [
            self.format_book(book)
            for book in response.json().get("results", [])[:max_results]
        ]

    def get_book(self, book_id):

        book_id = str(book_id).replace("pg:", "")

        if not book_id.isdigit():
            return None

        response = requests.get(
            f"{self.BASE_URL}{book_id}/",
            timeout=10
        )

        response.raise_for_status()

        return self.format_book(response.json())

    def format_book(self, book):

        formats = book.get("formats", {})

        authors = [
            author["name"]
            for author in book.get("authors", [])
        ]

        text_url = (
            formats.get("text/plain; charset=utf-8")
            or formats.get("text/plain")
            or ""
        )

        return {
            "google_book_id": f"pg:{book['id']}",
            "title": book.get("title", "Unknown"),
            "author": ", ".join(authors) or "Unknown",
            "authors": authors,
            "genre": ", ".join(
                book.get("bookshelves", [])[:3]
            ) or "General",
            "description": "Free book from Project Gutenberg.",
            "publisher": "Project Gutenberg",
            "published_date": "",
            "page_count": 0,
            "language": ", ".join(
                book.get("languages", [])
            ),
            "thumbnail": formats.get("image/jpeg", ""),
            "preview_link": formats.get("text/html", ""),
            "text_url": text_url,
            "source": "Project Gutenberg",
            "full_text_available": bool(text_url)
        }