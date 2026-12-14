
const shelf = document.getElementById("recommendations");

// Default book recommendations
const defaultBooks = [
    {
        title: "Atomic Habits",
        author: "James Clear",
        isbn: "9780735211292",
        color: "#A88B55"
    },
    {
        title: "The Psychology of Money",
        author: "Morgan Housel",
        isbn: "9780857197689",
        color: "#536B54"
    },
    {
        title: "The Alchemist",
        author: "Paulo Coelho",
        isbn: "9780062315007",
        color: "#B76B42"
    },
    {
        title: "Deep Work",
        author: "Cal Newport",
        isbn: "9781455586691",
        color: "#36566F"
    },
    {
        title: "Ikigai",
        author: "Héctor García & Francesc Miralles",
        isbn: "9780143130727",
        color: "#A44949"
    },
    {
        title: "The Hobbit",
        author: "J.R.R. Tolkien",
        isbn: "9780547928227",
        color: "#786449"
    }
].map(book => ({
    ...book,
    thumbnail: `https://covers.openlibrary.org/b/isbn/${book.isbn}-M.jpg?default=false`
}));


// Create fallback cover
function createCover(book) {

    const cover = document.createElement("div");

    cover.className = "instant-book-cover";
    cover.style.background = book.color || "#9D482C";

    const title = document.createElement("span");
    title.textContent = book.title;

    const author = document.createElement("small");
    author.textContent = book.author;

    cover.append(title, author);

    return cover;
}


// Display book cards
function displayBooks(books) {

    if (!shelf) return;

    const fragment = document.createDocumentFragment();

    for (const book of books) {

        const card = document.createElement("article");

        // Book cover image
        if (
            book.thumbnail &&
            book.thumbnail.startsWith("https://")
        ) {

            const image = document.createElement("img");

            image.alt = book.title;
            image.loading = "eager";
            image.decoding = "async";

            image.onerror = () => {
                image.replaceWith(createCover(book));
            };

            image.src = book.thumbnail;

            card.append(image);

        } else {

            card.append(createCover(book));

        }

        // Book title
        const title = document.createElement("strong");
        title.textContent = book.title;

        // Book author
        const author = document.createElement("small");
        author.textContent = book.author;

        card.append(title, author);


        // Add to library button
        if (book.google_book_id) {

            const form = document.createElement("form");

            form.method = "POST";
            form.action = shelf.dataset.save;

            const input = document.createElement("input");

            input.type = "hidden";
            input.name = "google_book_id";
            input.value = book.google_book_id;

            const button = document.createElement("button");

            button.type = "submit";

            button.className =
                "btn btn-sm btn-outline-secondary";

            button.textContent = "+ Library";

            form.append(input, button);
            card.append(form);

        } else {

            // Explore default book
            const link = document.createElement("a");

            link.className =
                "btn btn-sm btn-outline-secondary";

            link.href =
                "/search-books?q=" +
                encodeURIComponent(book.title);

            link.textContent = "Explore book";

            card.append(link);

        }

        fragment.append(card);

    }

    shelf.replaceChildren(fragment);

}


// Load recommendations
async function loadRecommendations() {

    if (!shelf) return;

    // Display default books immediately
    if (!shelf.querySelector("article")) {
        displayBooks(defaultBooks);
    }

    // Load personalised recommendations in background
    try {

        const response = await fetch(
            shelf.dataset.url,
            {
                signal: AbortSignal.timeout(10000)
            }
        );

        if (!response.ok) return;

        const books = await response.json();

        if (
            Array.isArray(books) &&
            books.length > 0
        ) {

            displayBooks(books.slice(0, 6));

        }

    } catch (error) {

        console.warn(
            "Live recommendations unavailable.",
            error
        );

        // Keep default recommendations visible

    }

}


// Start recommendations
loadRecommendations();
