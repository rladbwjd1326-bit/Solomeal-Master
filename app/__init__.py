import os
from flask import Flask
from flask_cors import CORS
from .config import Config

def create_app():
    app = Flask(__name__)
    CORS(app)
    
    # Load config
    app.config.from_object(Config)
    
    # Ensure static folder is correctly served if needed, but Flask defaults are usually fine if structure is correct.
    # We are moving templates to app/templates and static to app/static.
    # Flask default: template_folder='templates', static_folder='static' relative to the application package.
    
    from .routes import views, api
    app.register_blueprint(views.bp)
    app.register_blueprint(api.bp)

    return app
