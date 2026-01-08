from app import db
from datetime import datetime

class AIConfig(db.Model):
    __tablename__ = 'ai_configs'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)  # Display name
    api_url = db.Column(db.String(512), nullable=False)
    api_key = db.Column(db.String(512), nullable=False)
    model_name = db.Column(db.String(128), nullable=False) # e.g., deepseek-ai/DeepSeek-OCR
    system_prompt = db.Column(db.Text, nullable=True)
    total_tokens = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'api_url': self.api_url,
            'api_key': self.api_key, # Consider masking this in real app
            'model_name': self.model_name,
            'system_prompt': self.system_prompt,
            'total_tokens': self.total_tokens,
            'is_active': self.is_active,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S')
        }
