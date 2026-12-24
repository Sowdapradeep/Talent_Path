"""The domains a project comes in: the same project about books, products, events ... so retakes differ."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Domain:
    """One subject a project can be about (books, products, events and so on), with its names, fields, sample data and
    search word, so retakes differ.
    """
    key: str
    Entity: str          # Book
    entity: str          # book
    entities: str        # books (also the URL path)
    f1: str              # the required text field (title, name)
    f2: str              # the second field
    kind: str            # "text" or "number": what f2 holds
    samples: tuple       # five (f1, f2) pairs
    q: str               # a search word for ?q=

    @property
    def Entities(self) -> str:
        """The plural name with a capital letter, such as 'Books'."""
        return self.entities[:1].upper() + self.entities[1:]

    def item(self, i: int, **extra) -> dict:
        """Return sample item number i as a dictionary of the two fields, plus any extra fields given."""
        f1, f2 = self.samples[i]
        return {self.f1: f1, self.f2: f2, **extra}

    def bad_f2(self):
        """A value of the wrong type for f2."""
        return 42 if self.kind == "text" else "ten"

    def empty_f2(self):
        """A value of the right type that the rules still refuse (blank text, negative number)."""
        return "   " if self.kind == "text" else -5

    def f2_rule(self) -> str:
        """Describe the rule for the second field in words, for the problem statement."""
        return ("a non-empty string of at most 100 characters" if self.kind == "text"
                else "a number (not text) that is 0 or more")

    def f2_example(self):
        """Return an example value of the second field."""
        return self.samples[0][1]


DOMAINS = {d.key: d for d in (
    Domain("books", "Book", "book", "books", "title", "author", "text",
           (("Clean Code", "Robert Martin"), ("Dune", "Frank Herbert"), ("Refactoring", "Martin Fowler"),
            ("Emma", "Jane Austen"), ("Deep Work", "Cal Newport")), "re"),
    Domain("products", "Product", "product", "products", "name", "price", "number",
           (("Desk Lamp", 24.5), ("Notebook", 3), ("Backpack", 49.99), ("Pen Set", 7.25), ("Desk Chair", 120)), "desk"),
    Domain("events", "Event", "event", "events", "name", "city", "text",
           (("Tech Meetup", "Chennai"), ("Hack Night", "Bengaluru"), ("Design Jam", "Pune"),
            ("Cloud Summit", "Hyderabad"), ("Data Day", "Chennai")), "d"),
    Domain("courses", "Course", "course", "courses", "title", "hours", "number",
           (("Python Basics", 12), ("Web APIs", 8), ("SQL Joins", 5), ("React Hooks", 10), ("Docker 101", 6)), "s"),
    Domain("recipes", "Recipe", "recipe", "recipes", "name", "minutes", "number",
           (("Masala Dosa", 40), ("Lemon Rice", 20), ("Paneer Tikka", 35), ("Tomato Soup", 25), ("Veg Biryani", 60)), "ri"),
    Domain("movies", "Movie", "movie", "movies", "title", "director", "text",
           (("The Matrix", "Lana Wachowski"), ("Lagaan", "Ashutosh Gowariker"), ("Inception", "Christopher Nolan"),
            ("The Terminal", "Steven Spielberg"), ("Up", "Pete Docter")), "the"),
)}
