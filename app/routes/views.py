from flask import Blueprint, render_template, send_from_directory, current_app
import os

bp = Blueprint('views', __name__)

@bp.route('/')
def serve_index():
    """refrigerator.html 파일을 제공하며 캐싱을 방지합니다."""
    return render_template('refrigerator.html')

@bp.route('/weather_recipes')
def weather_recipes_page():
    """weather_recipes.html 파일을 제공합니다."""
    return render_template('weather_recipes.html')

@bp.route('/recipe')
def recipe_board():
    return render_template('recipe.html')

@bp.route('/mypage')
def mypage():
    return render_template('mypage.html')

@bp.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(current_app.root_path, 'static'),
                               'honbab_master.png', mimetype='image/vnd.microsoft.icon')
