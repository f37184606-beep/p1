from flask import Blueprint, jsonify, render_template, request, redirect, url_for
from app import db
from app.models.ai_config import AIConfig
import openai
from openai import OpenAI
import traceback

ai_bp = Blueprint('ai', __name__, url_prefix='/ai')

@ai_bp.route('/status')
def ai_status():
    return jsonify({"status": "active", "engine": "OpenAI"})

@ai_bp.route('/models', methods=['GET'])
def list_models():
    models = AIConfig.query.order_by(AIConfig.created_at.desc()).all()
    models_data = [m.to_dict() for m in models]
    return render_template('ai_models.html', models=models, models_data=models_data)

@ai_bp.route('/models/add', methods=['POST'])
def add_model():
    try:
        data = request.form
        new_model = AIConfig(
            name=data.get('name'),
            api_url=data.get('api_url'),
            api_key=data.get('api_key'),
            model_name=data.get('model_name'),
            system_prompt=data.get('system_prompt', ''),
            is_active=True
        )
        db.session.add(new_model)
        db.session.commit()
        return jsonify({'success': True, 'message': '模型添加成功'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@ai_bp.route('/models/update', methods=['POST'])
def update_model():
    try:
        data = request.form
        model_id = data.get('id')
        model = AIConfig.query.get(model_id)
        if model:
            model.name = data.get('name')
            model.api_url = data.get('api_url')
            model.api_key = data.get('api_key')
            model.model_name = data.get('model_name')
            model.system_prompt = data.get('system_prompt')
            db.session.commit()
            return jsonify({'success': True, 'message': '模型更新成功'})
        return jsonify({'success': False, 'message': '模型不存在'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@ai_bp.route('/models/delete', methods=['POST'])
def delete_model():
    try:
        model_id = request.form.get('id')
        model = AIConfig.query.get(model_id)
        if model:
            db.session.delete(model)
            db.session.commit()
            return jsonify({'success': True, 'message': '模型删除成功'})
        return jsonify({'success': False, 'message': '模型不存在'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@ai_bp.route('/test', methods=['POST'])
def test_model():
    try:
        data = request.json
        model_id = data.get('model_id')
        user_message = data.get('message')
        
        model_config = AIConfig.query.get(model_id)
        if not model_config:
            return jsonify({'success': False, 'message': '配置不存在'})

        client = OpenAI(
            api_key=model_config.api_key,
            base_url=model_config.api_url
        )

        messages = []
        if model_config.system_prompt:
            messages.append({"role": "system", "content": model_config.system_prompt})
        messages.append({"role": "user", "content": user_message})

        response = client.chat.completions.create(
            model=model_config.model_name,
            messages=messages,
            stream=False
        )

        content = response.choices[0].message.content
        
        # Calculate tokens
        usage = response.usage
        total_tokens = usage.total_tokens if usage else 0
        
        # Update db
        model_config.total_tokens += total_tokens
        db.session.commit()

        return jsonify({
            'success': True, 
            'response': content,
            'usage': {
                'prompt_tokens': usage.prompt_tokens if usage else 0,
                'completion_tokens': usage.completion_tokens if usage else 0,
                'total_tokens': total_tokens
            },
            'model_total': model_config.total_tokens
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({'success': False, 'message': str(e)})
