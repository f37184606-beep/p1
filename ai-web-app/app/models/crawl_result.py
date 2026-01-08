from app import db

class CrawlResult(db.Model):
    __tablename__ = 'crawl_results'
    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey('crawl_tasks.id'), nullable=False)
    title = db.Column(db.String(512), nullable=False)
    abstract = db.Column(db.Text, nullable=True)
    source = db.Column(db.String(128), nullable=True)
    cover_url = db.Column(db.String(512), nullable=True)
    url = db.Column(db.String(512), nullable=True)
    is_deep_collected = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())
