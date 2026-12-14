import os
import requests


class GoogleBooksService:
    BASE_URL = "https://www.googleapis.com/books/v1/volumes"

    def __init__(self):
        self.api_key = os.getenv("GOOGLE_BOOKS_API_KEY")
        self.cache = {}

    def _google_search(self, query, max_results=12):
        if not query or not query.strip():
            return []

        parameters = {
            "q": query.strip(),
            "maxResults": min(max_results, 40),
            "printType": "books",
            "orderBy": "relevance"
        }

        if self.api_key:
            parameters["key"] = self.api_key

        try:
            response = requests.get(
                self.BASE_URL,
                params=parameters,
                timeout=(3, 5)
            )

            response.raise_for_status()
            data = response.json()

            books = []

            for item in data.get("items", []):
                volume = item.get("volumeInfo", {})
                image_links = volume.get("imageLinks", {})

                thumbnail = (
                    image_links.get("thumbnail")
                    or image_links.get("smallThumbnail")
                    or ""
                )

                if thumbnail:
                    thumbnail = thumbnail.replace("http://", "https://")

                books.append({
                    "google_book_id": item.get("id", ""),
                    "title": volume.get("title", "Unknown title"),
                    "authors": volume.get("authors", ["Unknown author"]),
                    "author": ", ".join(
                        volume.get("authors", ["Unknown author"])
                    ),
                    "description": volume.get(
                        "description",
                        "No description available."
                    ),
                    "publisher": volume.get("publisher", "Unknown"),
                    "published_date": volume.get("publishedDate", "Unknown"),
                    "page_count": volume.get("pageCount", 0),
                    "categories": volume.get("categories", []),
                    "genre": ", ".join(volume.get("categories", [])),
                    "language": volume.get("language", "Unknown"),
                    "thumbnail": thumbnail,
                    "preview_link": volume.get("previewLink", ""),
                    "info_link": volume.get("infoLink", "")
                })

            return books

        except requests.RequestException as error:
            raise RuntimeError("Google Books unavailable") from error

    def _google_get(self, google_book_id):
        if not google_book_id:
            return None

        url = f"{self.BASE_URL}/{google_book_id}"
        parameters = {}

        if self.api_key:
            parameters["key"] = self.api_key

        try:
            response = requests.get(
                url,
                params=parameters,
                timeout=(3, 5)
            )

            response.raise_for_status()
            item = response.json()
            volume = item.get("volumeInfo", {})
            image_links = volume.get("imageLinks", {})

            thumbnail = (
                image_links.get("thumbnail")
                or image_links.get("smallThumbnail")
                or ""
            )

            if thumbnail:
                thumbnail = thumbnail.replace("http://", "https://")

            return {
                "google_book_id": item.get("id", ""),
                "title": volume.get("title", "Unknown title"),
                "author": ", ".join(
                    volume.get("authors", ["Unknown author"])
                ),
                "description": volume.get(
                    "description",
                    "No description available."
                ),
                "publisher": volume.get("publisher", "Unknown"),
                "published_date": volume.get("publishedDate", "Unknown"),
                "page_count": volume.get("pageCount", 0),
                "genre": ", ".join(volume.get("categories", [])),
                "thumbnail": thumbnail,
                "preview_link": volume.get("previewLink", "")
            }

        except requests.RequestException:
            return None

    def search_books(self, query, max_results=12):
        import time
        key = (query.strip().casefold(), max_results)
        cached = self.cache.get(key)
        if cached and time.monotonic() - cached[0] < 600:
            return cached[1]
        result = self._search_uncached(query, max_results)
        if len(self.cache) >= 128:
            self.cache.clear()
        self.cache[key] = (time.monotonic(), result)
        return result

    def _search_uncached(self, query, max_results=12):
        if not query.strip():
            return []
        try:
            books = self._google_search(query, max_results)
            if books:
                return books
        except (RuntimeError, ValueError):
            pass
        try:
            response = requests.get("https://openlibrary.org/search.json", params={"q": query, "limit": min(max_results, 40), "fields": "key,title,author_name,cover_i,first_publish_year,number_of_pages_median,subject,publisher,language"}, timeout=(3, 5))
            response.raise_for_status()
            return [self._open_result(d) for d in response.json().get("docs", []) if d.get("key", "").split("/")[-1].endswith("W")]
        except (requests.RequestException, ValueError) as error:
            raise RuntimeError("Book providers are temporarily unavailable. Check your internet connection and try again.") from error

    @staticmethod
    def _open_result(d):
        key = d["key"].split("/")[-1]
        authors = d.get("author_name") or ["Unknown author"]
        cover = d.get("cover_i")
        categories = (d.get("subject") or [])[:3]
        return {"google_book_id": "ol:" + key, "title": d.get("title", "Unknown title"), "authors": authors, "author": ", ".join(authors), "description": "Explore this title on Open Library.", "publisher": (d.get("publisher") or ["Unknown"])[0], "published_date": str(d.get("first_publish_year") or "Unknown"), "page_count": d.get("number_of_pages_median") or 0, "categories": categories, "genre": ", ".join(categories), "language": (d.get("language") or ["Unknown"])[0], "thumbnail": f"https://covers.openlibrary.org/b/id/{cover}-M.jpg" if cover else "", "preview_link": "https://openlibrary.org/works/" + key, "info_link": "https://openlibrary.org/works/" + key}

    def get_book(self, google_book_id):
        if not google_book_id.startswith("ol:"):
            return self._google_get(google_book_id)
        import re
        key = google_book_id[3:]
        if not re.fullmatch(r"OL[0-9]+W", key):
            return None
        response = requests.get("https://openlibrary.org/search.json", params={"q": "key:/works/" + key, "limit": 1, "fields": "key,title,author_name,cover_i,first_publish_year,number_of_pages_median,subject,publisher,language"}, timeout=(3, 5))
        response.raise_for_status()
        for doc in response.json().get("docs", []):
            if doc.get("key", "").split("/")[-1] == key:
                return self._open_result(doc)
        return None
