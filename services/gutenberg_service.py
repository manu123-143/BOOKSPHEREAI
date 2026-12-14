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


    def find_full_text(self, title, author):
        import re
        import unicodedata

        def normalize(value):
            value = unicodedata.normalize(
                "NFKD", value or ""
            ).casefold()

            return " ".join(
                re.findall(r"[a-z0-9]+", value)
            )

        wanted_title = normalize(title)
        wanted_author = sorted(
            normalize(author).split()
        )

        # Known public-domain editions
        classics = {
            ("pride and prejudice", "austen jane"): 1342,
            ("frankenstein", "mary shelley"): 84,
            ("alice s adventures in wonderland",
             "carroll lewis"): 11,
            ("the great gatsby",
             "f fitzgerald scott"): 64317,
            ("dracula", "bram stoker"): 345,
            ("little women", "alcott louisa may"): 514
        }

        known_id = classics.get(
            (wanted_title, " ".join(wanted_author))
        )

        if known_id:
            return {
                "google_book_id": f"pg:{known_id}",
                "title": title,
                "author": author,
                "text_url": (
                    f"https://www.gutenberg.org/"
                    f"ebooks/{known_id}.txt.utf-8"
                ),
                "full_text_available": True,
                "source": "Project Gutenberg"
            }

        try:
            response = requests.get(
                self.BASE_URL,
                params={
                    "search": title,
                    "copyright": "false"
                },
                timeout=(3, 10)
            )

            print("GUTENBERG STATUS:",
                  response.status_code, flush=True)

            response.raise_for_status()

            for item in response.json().get("results", []):

                if item.get("copyright") is not False:
                    continue

                if normalize(item.get("title")) != wanted_title:
                    continue

                for person in item.get("authors", []):

                    name = sorted(
                        normalize(person.get("name")).split()
                    )

                    if name == wanted_author:
                        result = self.format_book(item)

                        if result.get("full_text_available"):
                            return result

        except Exception as error:
            print("GUTENBERG ERROR:",
                  type(error).__name__, flush=True)

        return None
