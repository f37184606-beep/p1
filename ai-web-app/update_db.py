from app import create_app, db
from app.models.crawl_result import CrawlResult
from app.models.deep_collection import DeepCollection
import sqlalchemy

app = create_app()

with app.app_context():
    # Create new tables
    db.create_all()
    print("Created new tables.")

    # Add column to existing table if not exists
    inspector = sqlalchemy.inspect(db.engine)
    columns = [c['name'] for c in inspector.get_columns('crawl_results')]
    if 'is_deep_collected' not in columns:
        print("Adding is_deep_collected to crawl_results...")
        with db.engine.connect() as conn:
            conn.execute(sqlalchemy.text("ALTER TABLE crawl_results ADD COLUMN is_deep_collected BOOLEAN DEFAULT 0"))
            conn.commit()
        print("Column added.")
    else:
        print("Column is_deep_collected already exists.")
