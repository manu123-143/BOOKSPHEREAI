from datetime import datetime

from sqlalchemy import inspect, text

from app import app
from extensions import db


NORMAL_COLUMNS = {
    "cover_url": "VARCHAR(1000)",
    "thumbnail": "VARCHAR(1000)",
    "google_book_id": "VARCHAR(100)",
    "description": "TEXT DEFAULT ''",
    "publisher": "VARCHAR(255) DEFAULT ''",
    "published_date": "VARCHAR(50) DEFAULT ''",
    "page_count": "INTEGER DEFAULT 0",
    "language": "VARCHAR(50) DEFAULT ''",
    "preview_link": "VARCHAR(1000) DEFAULT ''",
}

DATE_COLUMNS = {
    "created_at": "DATETIME",
    "updated_at": "DATETIME",
}


def get_existing_columns():
    inspector = inspect(db.engine)

    return {
        column["name"]
        for column in inspector.get_columns("books")
    }


def migrate_books_table():

    with app.app_context():

        inspector = inspect(db.engine)

        if "books" not in inspector.get_table_names():
            print("The books table does not exist.")
            print("Run python3 app.py once, then run this migration.")
            return

        existing_columns = get_existing_columns()
        added_columns = []

        with db.engine.begin() as connection:

            # Add normal columns
            for column_name, column_definition in NORMAL_COLUMNS.items():

                if column_name in existing_columns:
                    print(f"Already exists: {column_name}")
                    continue

                connection.execute(
                    text(
                        f'ALTER TABLE books '
                        f'ADD COLUMN "{column_name}" '
                        f'{column_definition}'
                    )
                )

                existing_columns.add(column_name)
                added_columns.append(column_name)

                print(f"Added column: {column_name}")

            # SQLite cannot add CURRENT_TIMESTAMP
            # as a default through ALTER TABLE.
            for column_name, column_definition in DATE_COLUMNS.items():

                if column_name in existing_columns:
                    print(f"Already exists: {column_name}")
                    continue

                connection.execute(
                    text(
                        f'ALTER TABLE books '
                        f'ADD COLUMN "{column_name}" '
                        f'{column_definition}'
                    )
                )

                existing_columns.add(column_name)
                added_columns.append(column_name)

                print(f"Added column: {column_name}")

            # Give existing records a timestamp
            current_time = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            if "created_at" in existing_columns:
                connection.execute(
                    text(
                        """
                        UPDATE books
                        SET created_at = :current_time
                        WHERE created_at IS NULL
                        """
                    ),
                    {
                        "current_time": current_time
                    }
                )

            if "updated_at" in existing_columns:
                connection.execute(
                    text(
                        """
                        UPDATE books
                        SET updated_at = :current_time
                        WHERE updated_at IS NULL
                        """
                    ),
                    {
                        "current_time": current_time
                    }
                )

        print()
        print("Migration completed successfully.")

        if added_columns:
            print(
                "New columns:",
                ", ".join(added_columns)
            )
        else:
            print("No new columns were required.")


if __name__ == "__main__":
    migrate_books_table()