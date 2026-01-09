from flask import Blueprint, render_template, request, Response, jsonify, stream_with_context
from app import db
from app.models.crawler_source import CrawlerSource
from app.models.crawl_task import CrawlTask
from app.models.crawl_result import CrawlResult
from app.services.crawler_service import run_source
from sqlalchemy import func
from datetime import datetime
import json

collection_bp = Blueprint('collection', __name__, url_prefix='/collect')

@collection_bp.route('/', methods=['GET'])
def page():
    sources = CrawlerSource.query.filter_by(enabled=True).all()
    
    # Query tasks with source name and result count
    tasks = db.session.query(
        CrawlTask,
        CrawlerSource.name.label('source_name'),
        func.count(CrawlResult.id).label('result_count')
    ).outerjoin(CrawlerSource, CrawlTask.source_id == CrawlerSource.id)\
     .outerjoin(CrawlResult, CrawlTask.id == CrawlResult.task_id)\
     .group_by(CrawlTask.id, CrawlerSource.name)\
     .order_by(CrawlTask.id.desc())\
     .all()
     
    return render_template('collection.html', sources=sources, tasks=tasks)

@collection_bp.route('/task/<int:task_id>', methods=['GET'])
def get_task_results(task_id):
    results = CrawlResult.query.filter_by(task_id=task_id).order_by(CrawlResult.id.desc()).all()
    data = [{
        'id': r.id,
        'title': r.title,
        'abstract': r.abstract,
        'source': r.source,
        'cover_url': r.cover_url,
        'url': r.url,
        'created_at': r.created_at.strftime('%Y-%m-%d %H:%M:%S') if r.created_at else ''
    } for r in results]
    return jsonify(data)

@collection_bp.route('/stream', methods=['GET'])
def stream():
    keyword = request.args.get('keyword', '').strip()
    source_ids = request.args.get('source_ids', '')
    limit = int(request.args.get('limit', '10'))
    if not keyword:
        hdrs = {'Cache-Control': 'no-cache', 'Connection': 'keep-alive'}
        return Response("data: {}\n\n", mimetype='text/event-stream', headers=hdrs)
    ids = []
    if source_ids:
        try:
            ids = [int(x) for x in source_ids.split(',') if x.strip().isdigit()]
        except Exception:
            ids = []
    def generate():
        selected = CrawlerSource.query.filter(CrawlerSource.id.in_(ids)).all() if ids else CrawlerSource.query.filter_by(enabled=True).all()
        if not selected:
            selected = [CrawlerSource(name='baidu', type='baidu', base_url='https://www.baidu.com/s')]
        emitted = False
        for src in selected:
            try:
                results = run_source(src, keyword, page=1, limit=limit)
            except Exception:
                results = []
            for item in results:
                payload = {
                    "title": item.get("title"),
                    "abstract": item.get("abstract"),
                    "source": src.name or item.get("source"),
                    "cover_url": item.get("cover_url"),
                    "url": item.get("url"),
                    "ts": datetime.utcnow().isoformat()
                }
                emitted = True
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        if not emitted:
            info = {
                "title": "未获取到数据",
                "abstract": "请检查关键字或为爬虫源配置有效Cookie后重试。",
                "source": "系统提示",
                "cover_url": None,
                "url": None,
                "ts": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(info, ensure_ascii=False)}\n\n"
    hdrs = {'Cache-Control': 'no-cache', 'Connection': 'keep-alive'}
    return Response(stream_with_context(generate()), mimetype='text/event-stream', headers=hdrs)

@collection_bp.route('/save', methods=['POST'])
def save():
    data = request.get_json(force=True, silent=True) or {}
    keyword = data.get('keyword') or ''
    source_name = data.get('source_name') or 'baidu'
    items = data.get('items') or []
    source = CrawlerSource.query.filter_by(name=source_name).first()
    if not source:
        source = CrawlerSource(name=source_name, type='baidu', base_url='https://www.baidu.com/s')
        db.session.add(source)
        db.session.commit()
    task = CrawlTask(source_id=source.id, keyword=keyword, page=1, limit=len(items), status='saved', executed_at=datetime.utcnow())
    db.session.add(task)
    db.session.commit()
    for it in items:
        cr = CrawlResult(task_id=task.id, title=it.get('title') or '', abstract=it.get('abstract') or '', source=it.get('source') or source.name, cover_url=it.get('cover_url'), url=it.get('url'))
        db.session.add(cr)
    db.session.commit()
    return jsonify({"ok": True, "saved": len(items), "task_id": task.id})
