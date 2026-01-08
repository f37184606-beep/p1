from app import db
from datetime import datetime

class DeepCollection(db.Model):
    __tablename__ = 'deep_collections'
    id = db.Column(db.Integer, primary_key=True)
    source_data_id = db.Column(db.Integer, db.ForeignKey('crawl_results.id'), nullable=False)
    url = db.Column(db.String(512), nullable=False)
    content = db.Column(db.Text, nullable=True)  # Markdown or raw content
    status = db.Column(db.String(32), default='pending')  # pending, processing, completed, failed
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    source_data = db.relationship('CrawlResult', backref=db.backref('deep_collection', uselist=False))

    def to_dict(self):
        return {
            'id': self.id,
            'source_data_id': self.source_data_id,
            'source_title': self.source_data.title if self.source_data else 'Unknown',
            'url': self.url,
            'content': self.content,
            'status': self.status,
            'error_message': self.error_message,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }
