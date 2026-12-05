from backend.app.core.config import get_settings
from backend.app.db.session import make_session_factory
from backend.app.services.builtin_equation_catalog import register_builtin_equation_catalog


def main() -> None:
    session_factory = make_session_factory(get_settings().database_url)
    with session_factory() as session:
        counts = register_builtin_equation_catalog(session)
        session.commit()
    print(
        "Equation catalog import complete: "
        f"{counts['sources']} sources, {counts['equations']} equations, "
        f"{counts['source_links']} source links inserted."
    )


if __name__ == "__main__":
    main()
