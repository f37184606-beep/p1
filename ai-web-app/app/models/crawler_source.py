from app import db

class CrawlerSource(db.Model):
    __tablename__ = 'crawler_sources'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    type = db.Column(db.String(32), nullable=False)
    base_url = db.Column(db.String(256), nullable=False)
    cookie = db.Column(db.Text, nullable=True)
    enabled = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, server_default=db.func.now())
