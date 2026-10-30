import os
import requests


class GoogleBooksService:
    BASE_URL = "https://www.googleapis.com/books/v1/volumes"

    def __init__(self):
        self.api_key = os.getenv("GOOGLE_BOOKS_API_KEY")

    def search_books(self, query, max_results=12):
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
                timeout=15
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
            print(f"Google Books API error: {error}")
            return []

    def get_book(self, google_book_id):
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
                timeout=15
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