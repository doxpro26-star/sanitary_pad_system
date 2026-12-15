"""
Student Face Detection Flask Application
A professional mobile-responsive web app for student identification using Haar cascades.
"""
import os
from flask import Flask, jsonify

def create_app(config_name=None):
    """Application factory pattern for Flask."""
    app = Flask(__name__)
    
    # Configuration
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
    app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
    app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    
    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Register blueprints
    from app.routes import main_bp
    app.register_blueprint(main_bp)
    
    # Health check endpoint for Render
    @app.route('/health')
    def health_check():
        return jsonify({'status': 'healthy', 'service': 'student-face-detection'}), 200
    
    # Register error handlers
    register_error_handlers(app)
    
    return app

def register_error_handlers(app):
    """Register error handlers for the application."""
    from flask import render_template, request

    def _wants_json():
        return (
            request.is_json
            or request.path.startswith('/api/')
            or request.path == '/upload'
            or 'application/json' in (request.headers.get('Accept') or '')
        )

    @app.errorhandler(404)
    def not_found_error(error):
        if _wants_json():
            return jsonify({'success': False, 'error': 'Resource not found'}), 404
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        if _wants_json():
            return jsonify({'success': False, 'error': 'Internal server error'}), 500
        return render_template('errors/500.html'), 500
    
    @app.errorhandler(413)
    def file_too_large(error):
        if _wants_json():
            return jsonify({'success': False, 'error': 'File too large. Maximum size is 16MB.'}), 413
        return render_template('errors/413.html'), 413