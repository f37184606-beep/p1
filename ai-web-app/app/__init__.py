from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import Config

db = SQLAlchemy()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)

    # Register Blueprints
    from app.routes.main_routes import main_bp
    from app.routes.ai_routes import ai_bp
    from app.routes.crawler_routes import crawler_bp
    from app.routes.collection_routes import collection_bp
    from app.routes.data_routes import data_bp
    from app.routes.analysis_routes import analysis_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(crawler_bp)
    app.register_blueprint(collection_bp)
    app.register_blueprint(data_bp)
    app.register_blueprint(analysis_bp)

    return app
