from flask import Blueprint, render_template, request, redirect, url_for
from app import db
from app.models.crawler_source import CrawlerSource
from app.models.crawl_task import CrawlTask
from app.models.crawl_result import CrawlResult
from app.services.crawler_service import run_source
from sqlalchemy import func
from datetime import datetime

crawler_bp = Blueprint('crawler', __name__, url_prefix='/crawler')

@crawler_bp.route('/', methods=['GET'])
def manage():
    sources = CrawlerSource.query.all()
    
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
     
    return render_template('crawler.html', sources=sources, tasks=tasks)

@crawler_bp.route('/source/add', methods=['POST'])
def add_source():
    name = request.form.get('name') or 'baidu'
    type_ = request.form.get('type') or 'baidu'
    base_url = request.form.get('base_url') or 'https://www.baidu.com/s'
    cookie = request.form.get('cookie') or None
    if not CrawlerSource.query.filter_by(name=name).first():
        s = CrawlerSource(name=name, type=type_, base_url=base_url, cookie=cookie)
        db.session.add(s)
        db.session.commit()
    return redirect(url_for('crawler.manage'))

@crawler_bp.route('/run', methods=['POST'])
def run():
    keyword = (request.form.get('keyword') or '').strip()
    page = int(request.form.get('page') or 1)
    limit = int(request.form.get('limit') or 10)
    source_id = request.form.get('source_id')
    source = None
    if not keyword:
        return redirect(url_for('crawler.manage'))
    if source_id:
        source = CrawlerSource.query.get(int(source_id))
    if not source:
        source = CrawlerSource.query.filter_by(name='baidu').first()
        if not source:
            source = CrawlerSource(name='baidu', type='baidu', base_url='https://www.baidu.com/s')
            db.session.add(source)
            db.session.commit()
    task = CrawlTask(source_id=source.id, keyword=keyword, page=page, limit=limit, status='running')
    db.session.add(task)
    db.session.commit()
    data = []
    try:
        data = run_source(source, keyword, page=page, limit=limit)
    except Exception:
        data = []
    for r in data:
        cr = CrawlResult(task_id=task.id, title=r.get('title') or '', abstract=r.get('abstract') or '', source=r.get('source') or '', cover_url=r.get('cover_url'), url=r.get('url'))
        db.session.add(cr)
    task.status = 'completed'
    task.executed_at = datetime.utcnow()
    db.session.commit()
    return redirect(url_for('crawler.manage'))

@crawler_bp.route('/source/update', methods=['POST'])
def update_source():
    sid = request.form.get('id')
    if not sid:
        return redirect(url_for('crawler.manage'))
    s = CrawlerSource.query.get(int(sid))
    if not s:
        return redirect(url_for('crawler.manage'))
    s.name = request.form.get('name') or s.name
    s.type = request.form.get('type') or s.type
    s.base_url = request.form.get('base_url') or s.base_url
    s.cookie = request.form.get('cookie') or s.cookie
    db.session.commit()
    return redirect(url_for('crawler.manage'))

@crawler_bp.route('/source/delete', methods=['POST'])
def delete_source():
    sid = request.form.get('id')
    if not sid:
        return redirect(url_for('crawler.manage'))
    s = CrawlerSource.query.get(int(sid))
    if s:
        db.session.delete(s)
        db.session.commit()
    return redirect(url_for('crawler.manage'))

@crawler_bp.route('/source/toggle', methods=['POST'])
def toggle_source():
    sid = request.form.get('id')
    if not sid:
        return redirect(url_for('crawler.manage'))
    s = CrawlerSource.query.get(int(sid))
    if s:
        s.enabled = not bool(s.enabled)
        db.session.commit()
    return redirect(url_for('crawler.manage'))
