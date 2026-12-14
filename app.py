from flask import (
    Flask,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    session,
    jsonify,
)

from config import Config
from extensions import db, login_manager

from werkzeug.security import (
    generate_password_hash,
    check_password_hash,
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user,
)

from werkzeug.utils import secure_filename

from services.gemini_service import GeminiService
from services.google_books_service import GoogleBooksService
from services.gutenberg_service import GutenbergService

from models.user import User
from models.books import Book

from forms import RegisterForm

from urllib.parse import urljoin, urlparse

import os
import uuid





# =========================================================
# APP CONFIGURATION
# =========================================================

app = Flask(__name__)
app.config.from_object(Config)

app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024

app.config["ALLOWED_IMAGE_EXTENSIONS"] = {"png", "jpg", "jpeg", "webp"}

UPLOAD_FOLDER = os.path.join(
    app.root_path,
    "static",
    "uploads"
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(
    app.config["UPLOAD_FOLDER"],
    exist_ok=True
)


# =========================================================
# EXTENSIONS
# =========================================================

db.init_app(app)
login_manager.init_app(app)

login_manager.login_view = "login"
login_manager.login_message = (
    "Please log in to access this page."
)
login_manager.login_message_category = "warning"


# =========================================================
# SERVICES
# =========================================================

gemini_service = GeminiService()
google_books_service = GoogleBooksService()
gutenberg_service = GutenbergService()


# =========================================================
# FLASK LOGIN
# =========================================================

@login_manager.user_loader
def load_user(user_id):

    try:
        return db.session.get(
            User,
            int(user_id)
        )

    except (TypeError, ValueError):
        return None


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def is_safe_redirect_url(target):

    if not target:
        return False

    host_url = urlparse(
        request.host_url
    )

    redirect_url = urlparse(
        urljoin(
            request.host_url,
            target
        )
    )

    return (
        redirect_url.scheme in {"http", "https"}
        and host_url.netloc == redirect_url.netloc
    )


def allowed_image(filename):

    if not filename:
        return False

    if "." not in filename:
        return False

    extension = filename.rsplit(
        ".",
        1
    )[1].lower()

    return extension in app.config[
        "ALLOWED_IMAGE_EXTENSIONS"
    ]


def save_uploaded_cover(file):

    if not file or not file.filename:
        return "default.png"

    if not allowed_image(file.filename):

        raise ValueError(
            "Only PNG, JPG, JPEG and WEBP images are allowed."
        )

    original_filename = secure_filename(
        file.filename
    )

    extension = original_filename.rsplit(
        ".",
        1
    )[1].lower()

    unique_filename = (
        f"{uuid.uuid4().hex}.{extension}"
    )

    save_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        unique_filename
    )

    file.save(save_path)

    return unique_filename


def safe_integer(
    value,
    default=0,
    minimum=0,
    maximum=100
):

    try:
        number = int(value)

    except (TypeError, ValueError):
        return default

    return max(
        minimum,
        min(number, maximum)
    )


def get_user_books():

    return Book.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Book.id.desc()
    ).all()


def get_book_favorite_value(book):

    if hasattr(book, "favorite"):
        return bool(book.favorite)

    if hasattr(book, "is_favorite"):
        return bool(book.is_favorite)

    return False


def set_book_favorite_value(
    book,
    value
):

    if hasattr(book, "favorite"):
        book.favorite = value
        return True

    if hasattr(book, "is_favorite"):
        book.is_favorite = value
        return True

    return False


def build_book_kwargs(book_data):

    model_columns = {
        column.name
        for column in Book.__table__.columns
    }

    values = {
        "title": book_data.get(
            "title",
            "Unknown Title"
        ),
        "author": book_data.get(
            "author",
            "Unknown Author"
        ),
        "genre": book_data.get(
            "genre",
            "General"
        ),
        "status": "Want to Read",
        "progress": 0,
        "user_id": current_user.id,
    }

    optional_values = {
        "google_book_id": book_data.get(
            "google_book_id"
        ),
        "description": book_data.get(
            "description"
        ),
        "publisher": book_data.get(
            "publisher"
        ),
        "published_date": book_data.get(
            "published_date"
        ),
        "page_count": book_data.get(
            "page_count",
            0
        ),
        "language": book_data.get(
            "language"
        ),
        "preview_link": book_data.get(
            "preview_link"
        ),
        "text_url": book_data.get(
            "text_url", ""
        ),
        "cover_url": book_data.get(
            "thumbnail"
        ),
        "thumbnail": book_data.get(
            "thumbnail"
        ),
        "cover": book_data.get(
            "thumbnail"
        ) or "default.png",
        "notes": "",
        "favorite": False,
        "is_favorite": False,
    }

    for key, value in optional_values.items():

        if key in model_columns:
            values[key] = value

    return values


def offline_book_suggestions(maximum=8):

    catalogue = [
        (1342, "Pride and Prejudice", "Jane Austen", "Romance"),
        (84, "Frankenstein", "Mary Shelley", "Science Fiction"),
        (11, "Alice's Adventures in Wonderland", "Lewis Carroll", "Fantasy"),
        (345, "Dracula", "Bram Stoker", "Horror"),
        (514, "Little Women", "Louisa May Alcott", "Fiction"),
        (1661, "The Adventures of Sherlock Holmes", "Arthur Conan Doyle", "Mystery"),
        (98, "A Tale of Two Cities", "Charles Dickens", "Historical Fiction"),
        (2701, "Moby Dick", "Herman Melville", "Adventure")
    ]

    results = []

    for number, title, author, genre in catalogue:

        results.append({
            "google_book_id": f"pg:{number}",
            "title": title,
            "author": author,
            "authors": [author],
            "genre": genre,
            "categories": [genre],
            "description": "Classic book from Project Gutenberg.",
            "publisher": "Project Gutenberg",
            "published_date": "",
            "page_count": 0,
            "language": "en",
            "thumbnail": (
                f"https://www.gutenberg.org/cache/epub/"
                f"{number}/pg{number}.cover.medium.jpg"
            ),
            "preview_link": (
                f"https://www.gutenberg.org/ebooks/{number}"
            ),
            "text_url": (
                f"https://www.gutenberg.org/ebooks/"
                f"{number}.txt.utf-8"
            ),
            "source": "Project Gutenberg",
            "full_text_available": True
        })

    return results[:maximum]


def reliable_book_suggestions(query, maximum=6):

    # Google Books and Open Library
    try:
        results = google_books_service.search_books(
            query,
            max_results=maximum
        )

        if results:
            return results[:maximum]

    except Exception as error:
        app.logger.warning(
            "Book provider unavailable: %s",
            type(error).__name__
        )

    # Project Gutenberg
    try:
        clean_query = query.replace("subject:", "").strip()

        results = gutenberg_service.search_books(
            clean_query or "fiction",
            max_results=maximum
        )

        if results:
            return results[:maximum]

    except Exception as error:
        app.logger.warning(
            "Gutenberg unavailable: %s",
            type(error).__name__
        )

    # Built-in catalogue
    return offline_book_suggestions(maximum)


def get_user_suggestions(maximum=6):

    books = get_user_books()

    preferred_genre = None

    for book in books:
        if book.genre:
            preferred_genre = book.genre.split(",")[0].strip()
            break

    return reliable_book_suggestions(
        preferred_genre or "fiction",
        maximum
    )


def get_public_suggestions(maximum=8):

    return reliable_book_suggestions(
        "fiction",
        maximum
    )


def gemini_is_configured():

    try:

        if hasattr(
            gemini_service,
            "is_configured"
        ):

            return bool(
                gemini_service.is_configured()
            )

        return bool(
            os.getenv("GEMINI_API_KEY")
        )

    except Exception:
        return False


def generate_gemini_answer(
    prompt,
    books=None
):

    if not prompt:
        return {
            "success": False,
            "message": (
                "Please enter a message."
            )
        }

    try:

        if (
            books is not None
            and hasattr(
                gemini_service,
                "recommend_books"
            )
        ):

            result = (
                gemini_service
                .recommend_books(
                    current_user,
                    books,
                    prompt
                )
            )

        elif hasattr(
            gemini_service,
            "generate_response"
        ):

            result = (
                gemini_service
                .generate_response(
                    prompt
                )
            )

        else:

            return {
                "success": False,
                "message": (
                    "Gemini service does not "
                    "contain a supported method."
                )
            }

        if isinstance(result, dict):

            return {
                "success": result.get(
                    "success",
                    True
                ),
                "message": result.get(
                    "message"
                )
                or result.get("response")
                or result.get("text")
                or "No response generated."
            }

        return {
            "success": True,
            "message": str(result)
        }

    except Exception as error:

        app.logger.exception(
            "Gemini request failed"
        )

        return {
            "success": False,
            "message": (
                "Gemini could not process "
                f"the request: {error}"
            )
        }


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    suggestions = []

    return render_template(
        "pages/home.html",
        suggestions=suggestions
    )


# =========================================================
# STATIC PAGES
# =========================================================

@app.route("/features")
def features():

    return render_template(
        "pages/features.html"
    )


@app.route("/about")
def about():

    return render_template(
        "pages/about.html"
    )


@app.route("/contact")
def contact():

    return render_template(
        "pages/contact.html"
    )


# =========================================================
# REGISTER
# =========================================================

@app.route(
    "/register",
    methods=["GET", "POST"]
)
def register():

    if current_user.is_authenticated:

        return redirect(
            url_for("dashboard")
        )

    form = RegisterForm()

    if form.validate_on_submit():

        username = (
            form.username.data
            .strip()
        )

        email = (
            form.email.data
            .strip()
            .lower()
        )

        existing_username = (
            User.query.filter(
                db.func.lower(
                    User.username
                )
                == username.lower()
            ).first()
        )

        if existing_username:

            flash(
                "That username is already in use.",
                "danger"
            )

            return render_template(
                "pages/register.html",
                form=form
            )

        existing_email = (
            User.query.filter(
                db.func.lower(
                    User.email
                )
                == email
            ).first()
        )

        if existing_email:

            flash(
                "An account already exists "
                "with that email.",
                "danger"
            )

            return render_template(
                "pages/register.html",
                form=form
            )

        hashed_password = generate_password_hash(
            form.password.data,
            method="scrypt"
        )

        user = User(
            username=username,
            email=email,
            password=hashed_password
        )

        try:

            db.session.add(user)
            db.session.commit()

        except Exception:

            db.session.rollback()

            app.logger.exception(
                "Registration failed"
            )

            flash(
                "Unable to create your account.",
                "danger"
            )

            return render_template(
                "pages/register.html",
                form=form
            )

        flash(
            "Account created successfully. "
            "Please log in.",
            "success"
        )

        return redirect(
            url_for("login")
        )

    return render_template(
        "pages/register.html",
        form=form
    )


# =========================================================
# LOGIN
# =========================================================

@app.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    if current_user.is_authenticated:

        return redirect(
            url_for("dashboard")
        )

    if request.method == "POST":

        email = (
            request.form
            .get("email", "")
            .strip()
            .lower()
        )

        password = request.form.get(
            "password",
            ""
        )

        remember = (
            request.form.get("remember")
            in {
                "on",
                "true",
                "1",
                "yes"
            }
        )

        if not email or not password:

            flash(
                "Email and password are required.",
                "danger"
            )

            return render_template(
                "pages/login.html"
            )

        user = User.query.filter(
            db.func.lower(
                User.email
            )
            == email
        ).first()

        if (
            user
            and check_password_hash(
                user.password,
                password
            )
        ):

            login_user(
                user,
                remember=remember
            )

            flash(
                f"Welcome back, "
                f"{user.username}!",
                "success"
            )

            next_page = request.args.get(
                "next"
            )

            if is_safe_redirect_url(
                next_page
            ):

                return redirect(
                    next_page
                )

            return redirect(
                url_for("dashboard")
            )

        flash(
            "Invalid email or password.",
            "danger"
        )

    return render_template(
        "pages/login.html"
    )


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
@login_required
def dashboard():

    books = get_user_books()

    total_books = len(books)

    reading = sum(
        1
        for book in books
        if book.status == "Reading"
    )

    completed = sum(
        1
        for book in books
        if book.status == "Completed"
    )

    want_to_read = sum(
        1
        for book in books
        if book.status == "Want to Read"
    )

    progress_values = [
        safe_integer(
            book.progress,
            default=0
        )
        for book in books
    ]

    average_progress = (
        int(
            sum(progress_values)
            / total_books
        )
        if total_books
        else 0
    )

    genres = {}

    for book in books:

        genre = (
            book.genre.strip()
            if book.genre
            else "Other"
        )

        genres[genre] = (
            genres.get(
                genre,
                0
            )
            + 1
        )

    recent_books = books[:5]

    suggestions = []

    favorite_count = sum(
        1
        for book in books
        if get_book_favorite_value(book)
    )

    return render_template(
        "pages/dashboard.html",
        books=books,
        recent_books=recent_books,
        suggestions=suggestions,
        total_books=total_books,
        reading=reading,
        completed=completed,
        want_to_read=want_to_read,
        favorite_count=favorite_count,
        average_progress=average_progress,
        genre_labels=list(
            genres.keys()
        ),
        genre_values=list(
            genres.values()
        ),
    )


# =========================================================
# GOOGLE BOOKS SEARCH
# =========================================================

@app.route("/api/recommendations")
@login_required
def recommendations_api():
    return jsonify(get_user_suggestions(maximum=6))


@app.route("/search-books")
@login_required
def search_books():

    query = request.args.get("q", "").strip()

    books = []
    gutenberg_books = []
    google_books = []

    if query:

        # Project Gutenberg
        try:
            gutenberg_books = gutenberg_service.search_books(
                query,
                max_results=10
            )

        except Exception:
            app.logger.exception(
                "Gutenberg search failed"
            )

        # Google Books and Open Library
        try:
            google_books = google_books_service.search_books(
                query,
                max_results=20
            )

        except Exception:
            app.logger.exception(
                "Google Books search failed"
            )

        # Prioritize full-text books
        gutenberg_books.sort(
            key=lambda book: not book.get(
                "full_text_available", False
            )
        )

        books = gutenberg_books + google_books

    return render_template(
        "pages/search_books.html",
        books=books,
        query=query
    )


# =========================================================
# SAVE GOOGLE BOOK
# =========================================================

@app.route(
    "/books/save-google-book",
    methods=["POST"]
)
@login_required
def save_google_book():

    google_book_id = (
        request.form
        .get("google_book_id", "")
        .strip()
    )

    if not google_book_id:

        flash(
            "Invalid book result.",
            "danger"
        )

        return redirect(
            request.referrer
            or url_for("search_books")
        )

    try:

        if google_book_id.startswith("pg:"):

            book_data = gutenberg_service.get_book(
                google_book_id
            )

        else:

            book_data = google_books_service.get_book(
                google_book_id
            )

    except Exception as error:

        app.logger.exception(
            "Book provider fetch failed"
        )

        flash(
            f"Unable to retrieve book: {error}",
            "danger"
        )

        return redirect(
            request.referrer
            or url_for("search_books")
        )

    if not book_data:

        flash(
            "Unable to retrieve that book.",
            "danger"
        )

        return redirect(
            request.referrer
            or url_for("search_books")
        )

    existing_query = Book.query.filter_by(
        user_id=current_user.id
    )

    if hasattr(
        Book,
        "google_book_id"
    ):

        existing_book = (
            existing_query
            .filter_by(
                google_book_id=google_book_id
            )
            .first()
        )

    else:

        existing_book = (
            existing_query
            .filter(
                db.func.lower(
                    Book.title
                )
                == book_data.get(
                    "title",
                    ""
                ).lower()
            )
            .first()
        )

    if existing_book:

        flash(
            "This book is already "
            "in your library.",
            "info"
        )

        return redirect(
            request.referrer
            or url_for("library")
        )

    book_values = build_book_kwargs(
        book_data
    )

    new_book = Book(
        **book_values
    )

    try:

        db.session.add(new_book)
        db.session.commit()

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Saving Google Book failed"
        )

        flash(
            "Unable to save this book.",
            "danger"
        )

        return redirect(
            request.referrer
            or url_for("search_books")
        )

    flash(
        "Book added to your library!",
        "success"
    )

    return redirect(
        request.referrer
        or url_for("library")
    )


# =========================================================
# LIBRARY
# =========================================================

@app.route("/library")
@login_required
def library():

    search = request.args.get(
        "search",
        ""
    ).strip()

    status = request.args.get(
        "status",
        "All"
    ).strip()

    query = Book.query.filter_by(
        user_id=current_user.id
    )

    if search:

        search_pattern = (
            f"%{search}%"
        )

        query = query.filter(
            db.or_(
                Book.title.ilike(
                    search_pattern
                ),
                Book.author.ilike(
                    search_pattern
                ),
                Book.genre.ilike(
                    search_pattern
                ),
            )
        )

    allowed_statuses = {
        "All",
        "Want to Read",
        "Reading",
        "Completed",
    }

    if status not in allowed_statuses:
        status = "All"

    if status != "All":

        query = query.filter(
            Book.status == status
        )

    books = query.order_by(
        Book.id.desc()
    ).all()

    suggestions = []

    return render_template(
        "pages/library.html",
        books=books,
        suggestions=suggestions,
        search=search,
        status=status
    )


# =========================================================
# ADD BOOK
# =========================================================

@app.route(
    "/add-book",
    methods=["GET", "POST"]
)
@login_required
def add_book():

    if request.method == "POST":

        title = request.form.get(
            "title",
            ""
        ).strip()

        author = request.form.get(
            "author",
            ""
        ).strip()

        genre = request.form.get(
            "genre",
            ""
        ).strip()

        status = request.form.get(
            "status",
            "Want to Read"
        ).strip()

        allowed_statuses = {
            "Want to Read",
            "Reading",
            "Completed",
        }

        if status not in allowed_statuses:
            status = "Want to Read"

        if not title or not author:

            flash(
                "Title and author are required.",
                "danger"
            )

            return render_template(
                "pages/add_book.html"
            )

        duplicate = Book.query.filter(
            Book.user_id
            == current_user.id,
            db.func.lower(
                Book.title
            )
            == title.lower(),
            db.func.lower(
                Book.author
            )
            == author.lower(),
        ).first()

        if duplicate:

            flash(
                "This book is already "
                "in your library.",
                "info"
            )

            return redirect(
                url_for("library")
            )

        cover = request.files.get(
            "cover"
        )

        try:

            filename = save_uploaded_cover(
                cover
            )

        except ValueError as error:

            flash(
                str(error),
                "danger"
            )

            return render_template(
                "pages/add_book.html"
            )

        new_book = Book(
            title=title,
            author=author,
            genre=genre or "General",
            status=status,
            progress=(
                100
                if status == "Completed"
                else 0
            ),
            cover=filename,
            user_id=current_user.id
        )

        try:

            db.session.add(new_book)
            db.session.commit()

        except Exception:

            db.session.rollback()

            app.logger.exception(
                "Manual book creation failed"
            )

            flash(
                "Unable to add the book.",
                "danger"
            )

            return render_template(
                "pages/add_book.html"
            )

        flash(
            "Book added successfully!",
            "success"
        )

        return redirect(
            url_for("library")
        )

    return render_template(
        "pages/add_book.html"
    )


# =========================================================
# EDIT BOOK
# =========================================================

@app.route(
    "/edit-book/<int:book_id>",
    methods=["GET", "POST"]
)
@login_required
def edit_book(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    if request.method == "POST":

        title = request.form.get(
            "title",
            ""
        ).strip()

        author = request.form.get(
            "author",
            ""
        ).strip()

        if not title or not author:

            flash(
                "Title and author are required.",
                "danger"
            )

            return render_template(
                "pages/edit_book.html",
                book=book
            )

        status = request.form.get(
            "status",
            "Want to Read"
        ).strip()

        if status not in {
            "Want to Read",
            "Reading",
            "Completed"
        }:

            status = "Want to Read"

        progress = safe_integer(
            request.form.get(
                "progress",
                0
            ),
            default=0
        )

        if status == "Completed":
            progress = 100

        book.title = title
        book.author = author
        book.genre = (
            request.form.get(
                "genre",
                ""
            ).strip()
            or "General"
        )
        book.status = status
        book.progress = progress

        if hasattr(
            book,
            "notes"
        ):

            book.notes = (
                request.form.get(
                    "notes",
                    ""
                ).strip()
            )

        cover = request.files.get(
            "cover"
        )

        if (
            cover
            and cover.filename
            and hasattr(
                book,
                "cover"
            )
        ):

            try:

                book.cover = (
                    save_uploaded_cover(
                        cover
                    )
                )

            except ValueError as error:

                flash(
                    str(error),
                    "danger"
                )

                return render_template(
                    "pages/edit_book.html",
                    book=book
                )

        try:

            db.session.commit()

        except Exception:

            db.session.rollback()

            app.logger.exception(
                "Book update failed"
            )

            flash(
                "Unable to update this book.",
                "danger"
            )

            return render_template(
                "pages/edit_book.html",
                book=book
            )

        flash(
            "Book updated successfully!",
            "success"
        )

        return redirect(
            url_for("library")
        )

    return render_template(
        "pages/edit_book.html",
        book=book
    )


# =========================================================
# FAVORITE BOOK
# =========================================================

@app.route(
    "/favorite/<int:book_id>",
    methods=["GET", "POST"]
)
@login_required
def favorite_book(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    current_value = (
        get_book_favorite_value(book)
    )

    updated = (
        set_book_favorite_value(
            book,
            not current_value
        )
    )

    if not updated:

        flash(
            "Add a favorite or "
            "is_favorite column to "
            "the Book model.",
            "danger"
        )

        return redirect(
            request.referrer
            or url_for("library")
        )

    try:

        db.session.commit()

    except Exception:

        db.session.rollback()

        flash(
            "Unable to update favorite.",
            "danger"
        )

        return redirect(
            request.referrer
            or url_for("library")
        )

    flash(
        (
            "Added to favorites."
            if not current_value
            else "Removed from favorites."
        ),
        "success"
    )

    return redirect(
        request.referrer
        or url_for("library")
    )


# =========================================================
# FAVORITES PAGE
# =========================================================

@app.route("/favorites")
@login_required
def favorites():

    all_books = get_user_books()

    favorite_books = [
        book
        for book in all_books
        if get_book_favorite_value(book)
    ]

    return render_template(
        "pages/favorites.html",
        books=favorite_books
    )


# =========================================================
# BOOK DETAILS
# =========================================================

@app.route("/book/<int:book_id>")
@login_required
def book_details(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    attach_full_text(book)

    return render_template(
        "pages/book_details.html",
        book=book
    )


# =========================================================
# PDF READING SYSTEM
# =========================================================

from flask import send_from_directory, abort
from pypdf import PdfReader
from pathlib import Path

READING_FOLDER = Path(app.instance_path) / "reading_files"
READING_FOLDER.mkdir(parents=True, exist_ok=True)


@app.route("/upload-pdf/<int:book_id>", methods=["POST"])
@login_required
def upload_book_pdf(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    pdf = request.files.get("pdf")

    if not pdf or not pdf.filename.lower().endswith(".pdf"):
        flash("Please select a valid PDF file.", "danger")
        return redirect(url_for("book_details", book_id=book.id))

    if book.pdf_file:
        abort(409)

    filename = uuid.uuid4().hex + ".pdf"
    filepath = READING_FOLDER / filename

    try:
        pdf.save(filepath)

        reader = PdfReader(filepath)

        if reader.is_encrypted:
            raise ValueError("Encrypted PDF")

        total_pages = len(reader.pages)

        if total_pages < 1:
            raise ValueError("Empty PDF")

        book.pdf_file = filename
        book.page_count = total_pages
        book.current_page = 0
        book.furthest_page = 0
        book.progress = 0
        book.status = "Want to Read"

        db.session.commit()

    except Exception:
        db.session.rollback()
        filepath.unlink(missing_ok=True)
        flash("Unable to upload this PDF.", "danger")
        return redirect(url_for("book_details", book_id=book.id))

    flash("PDF uploaded successfully!", "success")

    return redirect(url_for("read_book", book_id=book.id))



def resolve_gutenberg_id(book):
    import re

    original_id = book.google_book_id or ""

    if re.fullmatch(r"pg:[0-9]+", original_id):
        return original_id

    match = re.fullmatch(
        r"https://www\.gutenberg\.org/ebooks/([0-9]+)\.txt\.utf-8",
        book.text_url or ""
    )

    if match:
        return "pg:" + match.group(1)

    return None


def attach_full_text(book):

    if book.pdf_file or resolve_gutenberg_id(book):
        return

    result = gutenberg_service.find_full_text(
        book.title,
        book.author
    )

    if result and result.get("full_text_available"):
        gutenberg_id = result.get("google_book_id", "")

        import re

        if re.fullmatch(r"pg:[0-9]+", gutenberg_id):
            number = gutenberg_id.split(":")[1]

            book.text_url = (
                "https://www.gutenberg.org/"
                f"ebooks/{number}.txt.utf-8"
            )

            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
                app.logger.exception(
                    "Full text update failed"
                )


@app.route("/read-book/<int:book_id>")
@login_required
def read_book(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    # Existing PDF reader
    if book.pdf_file:
        return render_template(
            "pages/reader.html",
            book=book
        )

    # Gutenberg online reader
    if resolve_gutenberg_id(book):
        return redirect(
            url_for("online_reader", book_id=book.id)
        )

    flash("Full book content is not available.", "warning")

    return redirect(
        url_for("book_details", book_id=book.id)
    )


def get_gutenberg_pages(book_id):

    import requests
    import textwrap
    import re

    book_id = str(book_id).removeprefix("pg:")

    if not book_id.isdigit():
        raise ValueError("Invalid Gutenberg ID")

    url = (
        f"https://www.gutenberg.org/"
        f"ebooks/{book_id}.txt.utf-8"
    )

    response = requests.get(url, timeout=20)
    response.raise_for_status()
    response.encoding = "utf-8"

    content = response.text

    # Remove Gutenberg header
    content = re.sub(
        r"^.*?\*\*\* START OF .*?\*\*\*",
        "",
        content,
        count=1,
        flags=re.DOTALL
    )

    # Remove Gutenberg footer
    content = re.split(
        r"\*\*\* END OF .*?\*\*\*",
        content,
        maxsplit=1
    )[0]

    content = content.strip()

    if not content:
        raise ValueError("Book content is empty")

    # Generate virtual pages
    pages = textwrap.wrap(
        content,
        width=2200,
        replace_whitespace=False,
        break_long_words=False,
        break_on_hyphens=False
    )

    return pages


@app.route("/online-reader/<int:book_id>")
@login_required
def online_reader(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    if not resolve_gutenberg_id(book):
        abort(404)

    if book.pdf_file:
        return redirect(
            url_for("read_book", book_id=book.id)
        )

    try:

        pages = get_gutenberg_pages(
            resolve_gutenberg_id(book)
        )

        book.page_count = len(pages)

        current_page = max(
            1,
            min(
                book.current_page or 1,
                len(pages)
            )
        )

        db.session.commit()

        return render_template(
            "pages/online_reader.html",
            book=book,
            pages=pages,
            current_page=current_page
        )

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Online reader failed"
        )

        flash(
            "Unable to retrieve the book content.",
            "danger"
        )

        return redirect(
            url_for("book_details", book_id=book.id)
        )


@app.route("/reading-file/<int:book_id>")
@login_required
def reading_file(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    if not book.pdf_file:
        abort(404)

    response = send_from_directory(
        READING_FOLDER,
        book.pdf_file,
        mimetype="application/pdf"
    )

    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"

    return response


@app.route("/reading-progress/<int:book_id>", methods=["POST"])
@login_required
def reading_progress(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    if not book.page_count or not (
        book.pdf_file
        or (book.google_book_id or "").startswith("pg:")
    ):
        return jsonify({"success": False}), 400

    if not request.is_json:
        return jsonify({"success": False}), 415

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"success": False}), 400

    page = data.get("page")

    if type(page) is not int or not 1 <= page <= book.page_count:
        return jsonify({"success": False}), 400

    previous_furthest = book.furthest_page or 0
    book.current_page = page

    book.furthest_page = max(
        book.furthest_page or 0,
        page
    )

    book.progress = (
        book.furthest_page * 100
    ) // book.page_count

    if book.progress == 100:
        book.status = "Completed"
    else:
        book.status = "Reading"

    for milestone in range(previous_furthest // 5 + 1, book.furthest_page // 5 + 1):
        learning_award(current_user.id, f"read:{book.id}:{milestone}", "reading", 50, 10)
    if previous_furthest < book.page_count <= book.furthest_page:
        learning_award(current_user.id, f"finish:{book.id}", "reading", 500, 100)
    db.session.commit()

    return jsonify({
        "success": True,
        "progress": book.progress,
        "current_page": book.current_page,
        "status": book.status
    })





# =========================================================
# DELETE BOOK
# =========================================================

@app.route(
    "/delete-book/<int:book_id>",
    methods=["POST"]
)
@login_required
def delete_book(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    try:

        db.session.delete(book)
        db.session.commit()

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Book deletion failed"
        )

        flash(
            "Unable to delete this book.",
            "danger"
        )

        return redirect(
            url_for("library")
        )

    flash(
        "Book deleted successfully!",
        "success"
    )

    return redirect(
        url_for("library")
    )


# =========================================================
# AI ASSISTANT
# =========================================================

@app.route(
    "/ai",
    methods=["GET", "POST"]
)
@login_required
def ai():

    answer = None
    user_message = ""

    books = get_user_books()

    if request.method == "POST":

        user_message = (
            request.form
            .get(
                "message",
                ""
            )
            .strip()
        )

        result = gemini_service.generate_response(
            user_message
        )
        print("AI MODEL:", gemini_service.model, flush=True)
        print("AI SUCCESS:", result["success"], flush=True)

        answer = result["message"]

        if not result["success"]:

            flash(
                answer,
                "danger"
            )

    suggestions = []

    return render_template(
        "pages/ai.html",
        answer=answer,
        user_message=user_message,
        ai_configured=(
            gemini_is_configured()
        ),
        suggestions=suggestions
    )


# =========================================================
# AI BOOK SUMMARY
# =========================================================

@app.route(
    "/book/<int:book_id>/ai-summary",
    methods=["POST"]
)
@login_required
def ai_book_summary(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    title = getattr(
        book,
        "title",
        "Unknown title"
    )

    author = getattr(
        book,
        "author",
        "Unknown author"
    )

    description = getattr(
        book,
        "description",
        ""
    )

    try:

        if hasattr(
            gemini_service,
            "summarize_book"
        ):

            result = gemini_service.summarize_book(
                title,
                author,
                description or "No description is available."
            )

            if isinstance(result, dict):

                normalized_result = {
                    "success": result.get(
                        "success",
                        True
                    ),
                    "message": (
                        result.get("message")
                        or result.get("response")
                        or result.get("text")
                        or "No summary was generated."
                    ),
                }

            else:

                normalized_result = {
                    "success": True,
                    "message": str(result),
                }

        else:

            prompt = f"""
You are BookSphere AI, a professional reading assistant.

Create a spoiler-free summary of this book.

Title: {title}
Author: {author}
Description: {description or "No description is available."}

Include:
- A short overview
- Main themes
- Reading difficulty
- Who should read it
- Three key learning points

Do not invent facts. Clearly mention when information is uncertain.
"""

            normalized_result = generate_gemini_answer(
                prompt
            )

    except Exception as error:

        app.logger.exception(
            "AI book summary failed"
        )

        normalized_result = {
            "success": False,
            "message": (
                "BookSphere AI could not generate "
                f"the summary: {error}"
            ),
        }

    return render_template(
        "pages/book_details.html",
        book=book,
        ai_summary=normalized_result["message"],
        ai_summary_success=normalized_result["success"]
    )


# =========================================================
# ASK AI ABOUT A BOOK
# =========================================================

@app.route(
    "/book/<int:book_id>/ask-ai",
    methods=["POST"]
)
@login_required
def ask_ai_about_book(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    question = (
        request.form
        .get("question", "")
        .strip()
    )

    if not question:

        flash(
            "Please enter a question for BookSphere AI.",
            "warning"
        )

        return redirect(
            url_for(
                "book_details",
                book_id=book.id
            )
        )

    description = getattr(
        book,
        "description",
        ""
    )

    publisher = getattr(
        book,
        "publisher",
        ""
    )

    page_count = getattr(
        book,
        "page_count",
        0
    )

    prompt = f"""
You are BookSphere AI, a helpful and accurate reading companion.

The user is asking a question about this book.

Book details:

Title: {book.title}
Author: {book.author}
Genre: {book.genre or "Unknown"}
Status: {book.status or "Unknown"}
Reading progress: {book.progress or 0}%
Publisher: {publisher or "Unknown"}
Page count: {page_count or "Unknown"}
Description: {description or "No description is available."}

User question:
{question}

Instructions:

- Answer specifically about this book.
- Keep the answer clear and well structured.
- Avoid spoilers unless the user explicitly requests them.
- Do not invent facts.
- Clearly mention when information is uncertain.
- Use headings or short sections when helpful.
"""

    result = generate_gemini_answer(prompt)

    return render_template(
        "pages/book_details.html",
        book=book,
        ai_answer=result["message"],
        user_question=question,
        ai_success=result["success"]
    )
# =========================================================
# ANALYTICS
# =========================================================

@app.route("/analytics")
@login_required
def analytics():

    books = get_user_books()

    total_books = len(books)

    completed_books = [
        book
        for book in books
        if book.status == "Completed"
    ]

    reading_books = [
        book
        for book in books
        if book.status == "Reading"
    ]

    want_to_read_books = [
        book
        for book in books
        if book.status == "Want to Read"
    ]

    progress_values = [
        safe_integer(
            book.progress,
            default=0
        )
        for book in books
    ]

    average_progress = (
        round(
            sum(progress_values)
            / total_books,
            1
        )
        if total_books
        else 0
    )

    completion_rate = (
        round(
            (
                len(completed_books)
                / total_books
            )
            * 100,
            1
        )
        if total_books
        else 0
    )

    genres = {}

    for book in books:

        genre = (
            book.genre.strip()
            if book.genre
            else "Other"
        )

        genres[genre] = (
            genres.get(
                genre,
                0
            )
            + 1
        )

    sorted_genres = sorted(
        genres.items(),
        key=lambda item: item[1],
        reverse=True
    )

    favorite_genre = (
        sorted_genres[0][0]
        if sorted_genres
        else "No data"
    )

    return render_template(
        "pages/analytics.html",
        books=books,
        total_books=total_books,
        completed_count=len(
            completed_books
        ),
        reading_count=len(
            reading_books
        ),
        want_to_read_count=len(
            want_to_read_books
        ),
        average_progress=average_progress,
        completion_rate=completion_rate,
        favorite_genre=favorite_genre,
        genre_labels=[
            item[0]
            for item in sorted_genres
        ],
        genre_values=[
            item[1]
            for item in sorted_genres
        ],
    )


# =========================================================
# NOTES
# =========================================================

@app.route("/notes")
@login_required
def notes():

    books = get_user_books()

    books_with_notes = [
        book
        for book in books
        if (getattr(book, "notes", "") or "").strip()
    ]

    return render_template(
        "pages/notes.html",
        books=books_with_notes
    )


@app.route(
    "/book/<int:book_id>/notes",
    methods=["POST"]
)
@login_required
def update_book_notes(book_id):

    book = Book.query.filter_by(
        id=book_id,
        user_id=current_user.id
    ).first_or_404()

    if not hasattr(
        book,
        "notes"
    ):

        flash(
            "Your Book model does not "
            "have a notes column.",
            "danger"
        )

        return redirect(
            url_for("book_details",
                    book_id=book.id)
        )

    book.notes = (
        request.form
        .get(
            "notes",
            ""
        )
        .strip()
    )

    try:

        db.session.commit()

    except Exception:

        db.session.rollback()

        flash(
            "Unable to save notes.",
            "danger"
        )

        return redirect(
            url_for(
                "book_details",
                book_id=book.id
            )
        )

    flash(
        "Notes saved successfully.",
        "success"
    )

    return redirect(
        request.referrer
        or url_for("notes")
    )


# =========================================================
# GOALS
# =========================================================

@app.route(
    "/goals",
    methods=["GET", "POST"]
)
@login_required
def goals():

    session_key = (
        f"reading_goals_"
        f"{current_user.id}"
    )

    goals_data = session.get(
        session_key,
        {
            "yearly_books": 12,
            "monthly_books": 1,
            "daily_pages": 20,
        }
    )

    if request.method == "POST":

        goals_data = {
            "yearly_books": safe_integer(
                request.form.get(
                    "yearly_books"
                ),
                default=12,
                minimum=1,
                maximum=500
            ),
            "monthly_books": safe_integer(
                request.form.get(
                    "monthly_books"
                ),
                default=1,
                minimum=1,
                maximum=50
            ),
            "daily_pages": safe_integer(
                request.form.get(
                    "daily_pages"
                ),
                default=20,
                minimum=1,
                maximum=1000
            ),
        }

        session[session_key] = goals_data
        session.modified = True

        flash(
            "Reading goals updated.",
            "success"
        )

        return redirect(
            url_for("goals")
        )

    completed_count = Book.query.filter_by(
        user_id=current_user.id,
        status="Completed"
    ).count()

    yearly_target = goals_data[
        "yearly_books"
    ]

    yearly_progress = min(
        round(
            (
                completed_count
                / yearly_target
            )
            * 100,
            1
        ),
        100
    )

    return render_template(
        "pages/goals.html",
        goals=goals_data,
        completed_count=completed_count,
        yearly_progress=yearly_progress
    )


# =========================================================
# SETTINGS
# =========================================================

@app.route(
    "/settings",
    methods=["GET", "POST"]
)
@login_required
def settings():

    if request.method == "POST":

        action = request.form.get(
            "action",
            "profile"
        )

        if action == "profile":

            username = (
                request.form
                .get(
                    "username",
                    ""
                )
                .strip()
            )

            email = (
                request.form
                .get(
                    "email",
                    ""
                )
                .strip()
                .lower()
            )

            if not username or not email:

                flash(
                    "Username and email "
                    "are required.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            username_owner = (
                User.query.filter(
                    db.func.lower(
                        User.username
                    )
                    == username.lower(),
                    User.id
                    != current_user.id
                ).first()
            )

            if username_owner:

                flash(
                    "That username is "
                    "already taken.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            email_owner = (
                User.query.filter(
                    db.func.lower(
                        User.email
                    )
                    == email,
                    User.id
                    != current_user.id
                ).first()
            )

            if email_owner:

                flash(
                    "That email is "
                    "already registered.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            current_user.username = username
            current_user.email = email

            try:

                db.session.commit()

            except Exception:

                db.session.rollback()

                flash(
                    "Unable to update profile.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            flash(
                "Profile updated successfully.",
                "success"
            )

        elif action == "password":

            current_password = (
                request.form.get(
                    "current_password",
                    ""
                )
            )

            new_password = (
                request.form.get(
                    "new_password",
                    ""
                )
            )

            confirm_password = (
                request.form.get(
                    "confirm_password",
                    ""
                )
            )

            if not check_password_hash(
                current_user.password,
                current_password
            ):

                flash(
                    "Current password is incorrect.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            if len(new_password) < 8:

                flash(
                    "New password must contain "
                    "at least 8 characters.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            if new_password != confirm_password:

                flash(
                    "New passwords do not match.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            current_user.password = (
                generate_password_hash(
                    new_password,
                    method="scrypt"
                )
            )

            try:

                db.session.commit()

            except Exception:

                db.session.rollback()

                flash(
                    "Unable to change password.",
                    "danger"
                )

                return redirect(
                    url_for("settings")
                )

            flash(
                "Password changed successfully.",
                "success"
            )

        return redirect(
            url_for("settings")
        )

    return render_template(
        "pages/settings.html"
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route(
    "/logout",
    methods=["GET", "POST"]
)
@login_required
def logout():

    logout_user()

    flash(
        "Logged out successfully.",
        "success"
    )

    return redirect(
        url_for("home")
    )


# =========================================================
# ERROR HANDLERS
# =========================================================

@app.errorhandler(404)
def page_not_found(error):

    return render_template(
        "pages/404.html"
    ), 404


@app.errorhandler(413)
def file_too_large(error):

    flash(
        "The uploaded file is too large. "
        "Maximum size is 5 MB.",
        "danger"
    )

    return redirect(
        request.referrer
        or url_for("dashboard")
    )


@app.errorhandler(500)
def internal_server_error(error):

    db.session.rollback()

    return render_template(
        "pages/500.html"
    ), 500


# =========================================================
# CREATE DATABASE
# =========================================================

from learning import bp as learning_bp, award as learning_award
app.register_blueprint(learning_bp)

with app.app_context():

    db.create_all()


# =========================================================
# RUN APP
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=False,
        port=5001,
        use_reloader=False
    )