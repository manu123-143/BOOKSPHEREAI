from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo
from flask_wtf import FlaskForm
from wtforms import (
    StringField,
    SubmitField,
    IntegerField,
    SelectField
)
from wtforms.validators import DataRequired

class BookForm(FlaskForm):

    title = StringField(
        "Book Title",
        validators=[DataRequired()]
    )

    author = StringField(
        "Author",
        validators=[DataRequired()]
    )

    genre = StringField(
        "Genre"
    )

    progress = IntegerField(
        "Progress",
        default=0
    )

    status = SelectField(
        "Status",
        choices=[
            ("Want to Read", "Want to Read"),
            ("Reading", "Reading"),
            ("Completed", "Completed")
        ]
    )

    submit = SubmitField("Add Book")


class RegisterForm(FlaskForm):

    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=30)
        ]
    )

    email = StringField(
        "Email",
        validators=[
            DataRequired(),
            Email()
        ]
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(min=8)
        ]
    )

    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password")
        ]
    )

    submit = SubmitField("Create Account")