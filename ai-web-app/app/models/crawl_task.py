from app import db

class CrawlTask(db.Model):
    __tablename__ = 'crawl_tasks'
    id = db.Column(db.Integer, primary_key=True)
    source_id = db.Column(db.Integer, db.ForeignKey('crawler_sources.id'), nullable=False)
    keyword = db.Column(db.String(256), nullable=False)
    page = db.Column(db.Integer, default=1)
    limit = db.Column(db.Integer, default=10)
    status = db.Column(db.String(32), default='pending')
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    executed_at = db.Column(db.DateTime, nullable=True)
