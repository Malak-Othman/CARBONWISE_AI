import json

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.session import make_engine
from backend.app.services.engineering_reference_library import (
    import_reference_workbooks,
)


def main() -> None:
    engine = make_engine(get_settings().database_url)
    try:
        with Session(engine) as session:
            result = import_reference_workbooks(session)
            session.commit()
        print(json.dumps(result, indent=2))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
