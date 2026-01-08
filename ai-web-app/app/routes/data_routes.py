from flask import Blueprint, render_template, request, jsonify, redirect, url_for, current_app
from app import db
from app.models.crawl_result import CrawlResult
from app.models.deep_collection import DeepCollection
from app.services.crawler_service import deep_crawl
from sqlalchemy import or_
import threading
import traceback

data_bp = Blueprint('data', __name__, url_prefix='/data')

def run_deep_collection_task(app, result_id):
    with app.app_context():
        deep_data = None
        try:
            result = CrawlResult.query.get(result_id)
            if not result or not result.url:
                print(f"Result {result_id} not found or no URL")
                return

            deep_data = DeepCollection.query.filter_by(source_data_id=result_id).first()
            if not deep_data:
                deep_data = DeepCollection(source_data_id=result_id, url=result.url, status='processing')
                db.session.add(deep_data)
            else:
                deep_data.status = 'processing'
                deep_data.error_message = None
            
            db.session.commit()

            # Crawl
            print(f"Starting deep crawl for {result.url}")
            content = deep_crawl(result.url)
            
            if content:
                deep_data.content = content
                deep_data.status = 'completed'
                result.is_deep_collected = True
                print(f"Deep crawl success for {result_id}")
            else:
                deep_data.status = 'failed'
                deep_data.error_message = 'Crawling failed or returned empty content'
                print(f"Deep crawl failed for {result_id}: Empty content")
            
            deep_data.updated_at = db.func.now()
            db.session.commit()
            
        except Exception as e:
            db.session.rollback()
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            print(f"Task error: {error_msg}")
            if deep_data:
                deep_data.status = 'failed'
                deep_data.error_message = str(e)
                try:
                    db.session.commit()
                except:
                    pass

@data_bp.route('/', methods=['GET'])
def list_data():
    page = request.args.get('page', 1, type=int)
    per_page = 20
    keyword = request.args.get('q', '').strip()
    
    query = CrawlResult.query
    if keyword:
        query = query.filter(
            or_(
                CrawlResult.title.ilike(f'%{keyword}%'),
                CrawlResult.abstract.ilike(f'%{keyword}%'),
                CrawlResult.source.ilike(f'%{keyword}%')
            )
        )
    
    pagination = query.order_by(CrawlResult.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    results = pagination.items
    
    return render_template('data.html', results=results, pagination=pagination, keyword=keyword, active_page='data')

@data_bp.route('/delete', methods=['POST'])
def delete_data():
    data_id = request.form.get('id')
    if data_id:
        item = CrawlResult.query.get(int(data_id))
        if item:
            # Also delete deep collection? Cascade should handle if configured, otherwise manual
            deep = DeepCollection.query.filter_by(source_data_id=item.id).first()
            if deep:
                db.session.delete(deep)
            db.session.delete(item)
            db.session.commit()
    return redirect(url_for('data.list_data'))

@data_bp.route('/batch-delete', methods=['POST'])
def batch_delete_data():
    ids_str = request.form.get('ids', '')
    if ids_str:
        ids = [int(x) for x in ids_str.split(',') if x.strip().isdigit()]
        if ids:
            # Manual delete related deep collections
            DeepCollection.query.filter(DeepCollection.source_data_id.in_(ids)).delete(synchronize_session=False)
            CrawlResult.query.filter(CrawlResult.id.in_(ids)).delete(synchronize_session=False)
            db.session.commit()
            return jsonify({'success': True})
    return jsonify({'success': False})

@data_bp.route('/ai-deep', methods=['POST'])
def ai_deep_collection():
    data_id = request.form.get('id') or request.json.get('id')
    if not data_id:
        return jsonify({'success': False, 'message': 'ID required'})
    
    # Start thread
    # Use _get_current_object() to pass the real app object to thread
    app = current_app._get_current_object()
    thread = threading.Thread(target=run_deep_collection_task, args=(app, data_id))
    thread.start()
    
    return jsonify({'success': True, 'message': '深度采集任务已启动'})

@data_bp.route('/deep-status/<int:id>', methods=['GET'])
def check_deep_status(id):
    deep_data = DeepCollection.query.filter_by(source_data_id=id).first()
    if not deep_data:
        return jsonify({'status': 'not_started'})
    return jsonify({
        'status': deep_data.status,
        'error': deep_data.error_message,
        'content_preview': deep_data.content[:100] if deep_data.content else ''
    })

@data_bp.route('/deep-collection', methods=['GET'])
def list_deep_collection():
    page = request.args.get('page', 1, type=int)
    keyword = request.args.get('q', '').strip()
    source_id = request.args.get('source_id', type=int)
    
    query = DeepCollection.query
    
    if source_id:
        query = query.filter_by(source_data_id=source_id)
    
    if keyword:
        # Join with CrawlResult to search by title
        query = query.join(CrawlResult).filter(
            or_(
                DeepCollection.url.ilike(f'%{keyword}%'),
                DeepCollection.content.ilike(f'%{keyword}%'),
                CrawlResult.title.ilike(f'%{keyword}%')
            )
        )

        
    pagination = query.order_by(DeepCollection.updated_at.desc()).paginate(page=page, per_page=20, error_out=False)
    
    return render_template('deep_collection.html', pagination=pagination, results=pagination.items, active_page='deep_collection')

@data_bp.route('/deep-collection/edit', methods=['POST'])
def edit_deep_collection():
    id = request.form.get('id')
    content = request.form.get('content')
    
    item = DeepCollection.query.get(id)
    if item:
        item.content = content
        item.updated_at = db.func.now()
        db.session.commit()
        return jsonify({'success': True})
    return jsonify({'success': False, 'message': 'Item not found'})

@data_bp.route('/deep-collection/batch-delete', methods=['POST'])
def batch_delete_deep_collection():
    ids_str = request.form.get('ids', '')
    if ids_str:
        ids = [int(x) for x in ids_str.split(',') if x.strip().isdigit()]
        if ids:
            # Update source_data flags
            deep_items = DeepCollection.query.filter(DeepCollection.id.in_(ids)).all()
            for item in deep_items:
                if item.source_data:
                    item.source_data.is_deep_collected = False
            
            # Delete items
            DeepCollection.query.filter(DeepCollection.id.in_(ids)).delete(synchronize_session=False)
            db.session.commit()
            return jsonify({'success': True})
    return jsonify({'success': False, 'message': 'No IDs provided'})


@data_bp.route('/deep-collection/delete', methods=['POST'])
def delete_deep_collection():
    id = request.form.get('id')
    item = DeepCollection.query.get(id)
    if item:
        source = CrawlResult.query.get(item.source_data_id)
        if source:
            source.is_deep_collected = False
        db.session.delete(item)
        db.session.commit()
        return jsonify({'success': True})
    return jsonify({'success': False})

@data_bp.route('/deep-collection/content/<int:id>')
def get_deep_content(id):
    item = DeepCollection.query.get_or_404(id)
    return jsonify({'success': True, 'content': item.content})

@data_bp.route('/batch-ai-deep', methods=['POST'])
def batch_ai_deep_collection():
    ids_str = request.form.get('ids', '') or request.json.get('ids', '')
    if ids_str:
        if isinstance(ids_str, list):
            ids = ids_str
        else:
            ids = [int(x) for x in ids_str.split(',') if x.strip().isdigit()]
        
        app = current_app._get_current_object()
        count = 0
        for id in ids:
            thread = threading.Thread(target=run_deep_collection_task, args=(app, id))
            thread.start()
            count += 1
        return jsonify({'success': True, 'message': f'已启动 {count} 个深度采集任务'})
    return jsonify({'success': False, 'message': '无选中项'})
