from extensions import db


class Book(db.Model):

    __tablename__ = "books"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    title = db.Column(
        db.String(200),
        nullable=False
    )

    author = db.Column(
        db.String(200),
        nullable=False
    )

    genre = db.Column(
        db.String(255),
        default="General"
    )

    status = db.Column(
        db.String(30),
        default="Want to Read",
        nullable=False
    )

    progress = db.Column(
        db.Integer,
        default=0,
        nullable=False
    )

    # Local uploaded image filename
    cover = db.Column(
        db.String(500),
        default="default.png"
    )

    # Remote Google Books image URL
    cover_url = db.Column(
        db.String(1000),
        nullable=True
    )

    # Additional Google Books thumbnail
    thumbnail = db.Column(
        db.String(1000),
        nullable=True
    )

    google_book_id = db.Column(
        db.String(100),
        nullable=True,
        index=True
    )

    description = db.Column(
        db.Text,
        default=""
    )

    publisher = db.Column(
        db.String(255),
        default=""
    )

    published_date = db.Column(
        db.String(50),
        default=""
    )

    page_count = db.Column(
        db.Integer,
        default=0
    )

    language = db.Column(
        db.String(50),
        default=""
    )

    preview_link = db.Column(
        db.String(1000),
        default=""
    )

    favorite = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    notes = db.Column(
        db.Text,
        default=""
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    updated_at = db.Column(
        db.DateTime,
        server_default=db.func.now(),
        onupdate=db.func.now()
    )

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "google_book_id",
            name="unique_user_google_book"
        ),
    )

    @property
    def display_cover(self):
        """
        Returns the best available cover source.

        Remote Google Books image:
        cover_url or thumbnail

        Local uploaded image:
        cover
        """

        if self.cover_url:
            return self.cover_url

        if self.thumbnail:
            return self.thumbnail

        return self.cover or "default.png"

    @property
    def has_remote_cover(self):
        cover_source = self.display_cover

        return (
            cover_source.startswith("http://")
            or cover_source.startswith("https://")
        )

    def __repr__(self):
        return (
            f"<Book id={self.id}, "
            f"title='{self.title}', "
            f"author='{self.author}'>"
        )