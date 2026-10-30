from flask import (
    Flask,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    session,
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

from models.user import User
from models.books import Book

from forms import RegisterForm

from urllib.parse import urljoin, urlparse

import os
import uuid

from datetime import datetime

from io import BytesIO
from flask import send_file

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak
)




# =========================================================
# APP CONFIGURATION
# =========================================================

app = Flask(__name__)
app.config.from_object(Config)

app.config.setdefault(
    "MAX_CONTENT_LENGTH",
    5 * 1024 * 1024
)

app.config.setdefault(
    "ALLOWED_IMAGE_EXTENSIONS",
    {"png", "jpg", "jpeg", "webp"}
)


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


def get_user_suggestions(
    maximum=6
):

    books = get_user_books()

    preferred_genre = None

    for book in books:

        if book.genre:
            preferred_genre = (
                book.genre
                .split(",")[0]
                .strip()
            )

            break

    query = (
        preferred_genre
        or "popular fiction technology"
    )

    try:
        return google_books_service.search_books(
            query,
            max_results=maximum
        )

    except Exception as error:

        app.logger.error(
            "Suggestion error: %s",
            error
        )

        return []


def get_public_suggestions(
    maximum=8
):

    try:
        return google_books_service.search_books(
            "popular books",
            max_results=maximum
        )

    except Exception as error:

        app.logger.error(
            "Public suggestion error: %s",
            error
        )

        return []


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

    suggestions = get_public_suggestions(
        maximum=8
    )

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
            ) == email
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

    suggestions = get_user_suggestions(
        maximum=6
    )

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

@app.route("/search-books")
@login_required
def search_books():

    query = request.args.get(
        "q",
        ""
    ).strip()

    books = []

    if query:

        try:

            books = (
                google_books_service
                .search_books(
                    query,
                    max_results=20
                )
            )

        except Exception as error:

            app.logger.exception(
                "Google Books search failed"
            )

            flash(
                "Book search failed. "
                f"Please try again. {error}",
                "danger"
            )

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
        .get(
            "google_book_id",
            ""
        )
        .strip()
    )

    if not google_book_id:

        flash(
            "Invalid Google Books result.",
            "danger"
        )

        return redirect(
            request.referrer
            or url_for("search_books")
        )

    try:

        book_data = (
            google_books_service
            .get_book(
                google_book_id
            )
        )

    except Exception as error:

        app.logger.exception(
            "Google Books fetch failed"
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

    suggestions = get_user_suggestions(
        maximum=6
    )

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

    return render_template(
        "pages/book_details.html",
        book=book
    )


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
@app.route("/ai", methods=["GET", "POST"])
@login_required
def ai():

    answer = None
    user_message = ""

    books = get_user_books()

    if request.method == "POST":

        user_message = (
            request.form
            .get("message", "")
            .strip()
        )

        print("USER MESSAGE:", user_message)

        result = generate_gemini_answer(
            user_message,
            books=books
        )

        print("AI RESULT:", result)

        answer = result.get(
            "message",
            "No response was generated."
        )

        if not result.get("success", False):

            flash(
                answer,
                "danger"
            )

    suggestions = get_user_suggestions(
        maximum=6
    )

    return render_template(
        "pages/ai.html",
        answer=answer,
        user_message=user_message,
        ai_configured=gemini_is_configured(),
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

@app.route("/analytics/export-pdf")
@login_required
def export_analytics_pdf():

    books = get_user_books()

    total_books = len(books)

    completed_books = sum(
        1
        for book in books
        if str(getattr(book, "status", "")).lower() == "completed"
    )

    reading_books = sum(
        1
        for book in books
        if str(getattr(book, "status", "")).lower()
        in ["reading", "currently reading"]
    )

    want_to_read_books = sum(
        1
        for book in books
        if str(getattr(book, "status", "")).lower()
        in ["want to read", "want_to_read"]
    )

    genre_counts = {}

    for book in books:

        book_categories = getattr(
            book,
            "categories",
            ""
        ) or ""

        if isinstance(book_categories, list):
            categories = book_categories
        else:
            categories = [
                category.strip()
                for category in str(book_categories).split(",")
                if category.strip()
            ]

        for category in categories:

            genre_counts[category] = (
                genre_counts.get(category, 0) + 1
            )

    sorted_genres = sorted(
        genre_counts.items(),
        key=lambda item: item[1],
        reverse=True
    )

    most_read_genre = (
        sorted_genres[0][0]
        if sorted_genres
        else "No genre data"
    )

    pdf_buffer = BytesIO()

    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=45,
        bottomMargin=45,
        title="BookSphere AI Reading Analytics"
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "BookSphereTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=30,
        textColor=colors.HexColor("#4F46E5"),
        alignment=TA_CENTER,
        spaceAfter=8
    )

    subtitle_style = ParagraphStyle(
        "BookSphereSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=16,
        textColor=colors.HexColor("#64748B"),
        alignment=TA_CENTER,
        spaceAfter=24
    )

    heading_style = ParagraphStyle(
        "BookSphereHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=20,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=10,
        spaceAfter=12
    )

    body_style = ParagraphStyle(
        "BookSphereBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=colors.HexColor("#334155")
    )

    story = []

    story.append(
        Paragraph(
            "BookSphere AI",
            title_style
        )
    )

    story.append(
        Paragraph(
            "Personal Reading Analytics Report",
            subtitle_style
        )
    )

    account_information = [
        [
            "Reader",
            current_user.username
        ],
        [
            "Email",
            current_user.email
        ],
        [
            "Report generated",
            datetime.now().strftime(
                "%d %B %Y, %I:%M %p"
            )
        ]
    ]

    account_table = Table(
        account_information,
        colWidths=[
            1.7 * inch,
            4.8 * inch
        ]
    )

    account_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (0, -1),
                colors.HexColor("#EEF2FF")
            ),
            (
                "TEXTCOLOR",
                (0, 0),
                (0, -1),
                colors.HexColor("#4338CA")
            ),
            (
                "FONTNAME",
                (0, 0),
                (0, -1),
                "Helvetica-Bold"
            ),
            (
                "FONTNAME",
                (1, 0),
                (1, -1),
                "Helvetica"
            ),
            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                10
            ),
            (
                "TEXTCOLOR",
                (1, 0),
                (1, -1),
                colors.HexColor("#334155")
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.HexColor("#CBD5E1")
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                10
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                10
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                9
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                9
            )
        ])
    )

    story.append(account_table)
    story.append(Spacer(1, 22))

    story.append(
        Paragraph(
            "Reading overview",
            heading_style
        )
    )

    overview_data = [
        [
            "Total books",
            "Completed",
            "Currently reading",
            "Want to read"
        ],
        [
            str(total_books),
            str(completed_books),
            str(reading_books),
            str(want_to_read_books)
        ]
    ]

    overview_table = Table(
        overview_data,
        colWidths=[
            1.62 * inch,
            1.62 * inch,
            1.62 * inch,
            1.62 * inch
        ]
    )

    overview_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor("#4F46E5")
            ),
            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white
            ),
            (
                "BACKGROUND",
                (0, 1),
                (-1, 1),
                colors.HexColor("#F8FAFC")
            ),
            (
                "TEXTCOLOR",
                (0, 1),
                (-1, 1),
                colors.HexColor("#0F172A")
            ),
            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                "Helvetica-Bold"
            ),
            (
                "FONTNAME",
                (0, 1),
                (-1, 1),
                "Helvetica-Bold"
            ),
            (
                "FONTSIZE",
                (0, 0),
                (-1, 0),
                9
            ),
            (
                "FONTSIZE",
                (0, 1),
                (-1, 1),
                18
            ),
            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER"
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.5,
                colors.HexColor("#CBD5E1")
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                12
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                12
            )
        ])
    )

    story.append(overview_table)
    story.append(Spacer(1, 22))

    story.append(
        Paragraph(
            "Genre distribution",
            heading_style
        )
    )

    if sorted_genres:

        genre_data = [
            [
                "Genre",
                "Number of books"
            ]
        ]

        for genre, count in sorted_genres:

            genre_data.append([
                Paragraph(
                    genre,
                    body_style
                ),
                str(count)
            ])

        genre_table = Table(
            genre_data,
            colWidths=[
                5.2 * inch,
                1.3 * inch
            ],
            repeatRows=1
        )

        genre_table.setStyle(
            TableStyle([
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#7C3AED")
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, 0),
                    "Helvetica-Bold"
                ),
                (
                    "FONTNAME",
                    (0, 1),
                    (-1, -1),
                    "Helvetica"
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    10
                ),
                (
                    "ALIGN",
                    (1, 1),
                    (1, -1),
                    "CENTER"
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.HexColor("#F8FAFC"),
                        colors.HexColor("#EEF2FF")
                    ]
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.HexColor("#CBD5E1")
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE"
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    9
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    9
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    8
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    8
                )
            ])
        )

        story.append(genre_table)

    else:

        story.append(
            Paragraph(
                "No genre information is currently available.",
                body_style
            )
        )

    story.append(Spacer(1, 22))

    story.append(
        Paragraph(
            "Reading insight",
            heading_style
        )
    )

    story.append(
        Paragraph(
            (
                f"Your most common library genre is "
                f"<b>{most_read_genre}</b>. "
                f"You currently have <b>{total_books}</b> books "
                f"in your BookSphere AI library."
            ),
            body_style
        )
    )

    story.append(PageBreak())

    story.append(
        Paragraph(
            "Library details",
            heading_style
        )
    )

    if books:

        library_data = [
            [
                "Title",
                "Author",
                "Status",
                "Progress"
            ]
        ]

        for book in books:

            title = getattr(
                book,
                "title",
                "Untitled"
            ) or "Untitled"

            author = getattr(
                book,
                "author",
                "Unknown author"
            ) or "Unknown author"

            status = getattr(
                book,
                "status",
                "Want to Read"
            ) or "Want to Read"

            progress = getattr(
                book,
                "progress",
                0
            ) or 0

            try:
                progress_text = (
                    f"{int(progress)}%"
                )
            except (TypeError, ValueError):
                progress_text = "0%"

            library_data.append([
                Paragraph(
                    str(title),
                    body_style
                ),
                Paragraph(
                    str(author),
                    body_style
                ),
                Paragraph(
                    str(status),
                    body_style
                ),
                progress_text
            ])

        library_table = Table(
            library_data,
            colWidths=[
                2.45 * inch,
                1.75 * inch,
                1.45 * inch,
                0.85 * inch
            ],
            repeatRows=1
        )

        library_table.setStyle(
            TableStyle([
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#1E293B")
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, 0),
                    "Helvetica-Bold"
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    9
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#F8FAFC")
                    ]
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.4,
                    colors.HexColor("#CBD5E1")
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE"
                ),
                (
                    "ALIGN",
                    (3, 1),
                    (3, -1),
                    "CENTER"
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    7
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    7
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    8
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    8
                )
            ])
        )

        story.append(library_table)

    else:

        story.append(
            Paragraph(
                "Your library does not contain any books yet.",
                body_style
            )
        )

    document.build(story)

    pdf_buffer.seek(0)

    safe_username = "".join(
        character
        for character in current_user.username
        if character.isalnum()
        or character in ("-", "_")
    ) or "reader"

    filename = (
        f"BookSphere_Analytics_{safe_username}.pdf"
    )

    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf"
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
        if getattr(
            book,
            "notes",
            ""
        ).strip()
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

with app.app_context():

    db.create_all()


# =========================================================
# RUN APP
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=True,
        port=5001
    )