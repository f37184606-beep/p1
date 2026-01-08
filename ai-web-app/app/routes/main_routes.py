from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from app.models.user import User
from app.models.crawl_result import CrawlResult
from app.models.crawl_task import CrawlTask
from app.models.crawler_source import CrawlerSource
from app.models.ai_config import AIConfig
from app.models.deep_collection import DeepCollection
from app import db
from sqlalchemy import func
import psutil
from datetime import datetime, timedelta

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    return redirect(url_for('main.login'))

@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.password_hash == password: # In production, use check_password_hash
            return redirect(url_for('main.dashboard'))
        else:
            # In a real app, show error message
            pass
            
    return render_template('login.html')

@main_bp.route('/dashboard')
def dashboard():
    # 1. Stats
    total_data_count = CrawlResult.query.count() + DeepCollection.query.count()
    total_crawlers = CrawlerSource.query.count()
    
    # AI Engine Status
    active_ai_count = AIConfig.query.filter_by(is_active=True).count()
    ai_status = "运行中" if active_ai_count > 0 else "未启动"
    
    # 2. Data Collection Trends (Last 7 days)
    seven_days_ago = datetime.now() - timedelta(days=6)
    daily_stats = db.session.query(
        func.date(CrawlResult.created_at).label('date'),
        func.count(CrawlResult.id)
    ).filter(CrawlResult.created_at >= seven_days_ago)\
    .group_by(func.date(CrawlResult.created_at))\
    .order_by('date').all()
    
    # Fill in missing days
    dates = []
    counts = []
    stats_dict = {str(stat.date): stat[1] for stat in daily_stats}
    
    for i in range(7):
        day = seven_days_ago + timedelta(days=i)
        date_str = day.strftime('%Y-%m-%d')
        dates.append(date_str)
        counts.append(stats_dict.get(date_str, 0))
        
    # 3. Data Source Distribution
    source_stats = db.session.query(
        CrawlResult.source,
        func.count(CrawlResult.id)
    ).group_by(CrawlResult.source).all()
    
    source_distribution = []
    for source, count in source_stats:
        if source:
            source_distribution.append({'name': source, 'value': count})
            
    # If no data, provide some dummy data for visualization structure
    if not source_distribution:
         source_distribution = [{'name': '暂无数据', 'value': 0}]

    return render_template('dashboard.html', 
                           total_data_count=total_data_count,
                           total_crawlers=total_crawlers,
                           ai_status=ai_status,
                           chart_dates=dates,
                           chart_counts=counts,
                           source_distribution=source_distribution)

@main_bp.route('/api/system-stats')
def system_stats():
    cpu_percent = psutil.cpu_percent(interval=None)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    
    return jsonify({
        'cpu': cpu_percent,
        'memory': {
            'percent': memory.percent,
            'used': round(memory.used / (1024**3), 2),
            'total': round(memory.total / (1024**3), 2)
        },
        'disk': {
            'percent': disk.percent,
            'used': round(disk.used / (1024**3), 2),
            'total': round(disk.total / (1024**3), 2)
        }
    })

@main_bp.route('/screen')
def screen():
    return render_template('screen.html')

@main_bp.route('/api/screen/data')
def screen_data():
    # 1. 基础统计
    total_data = CrawlResult.query.count()
    total_tasks = CrawlTask.query.count()
    today_count = CrawlResult.query.filter(func.date(CrawlResult.created_at) == datetime.now().date()).count()
    
    # 2. 来源分布 (Pie)
    source_stats = db.session.query(
        CrawlResult.source, 
        func.count(CrawlResult.id)
    ).group_by(CrawlResult.source).all()
    
    source_data = [{'name': s[0] or '未知', 'value': s[1]} for s in source_stats]
    
    # 3. 趋势分析 (Line) - 最近7天
    seven_days_ago = datetime.now().date() - timedelta(days=6)
    trend_stats = db.session.query(
        func.date(CrawlResult.created_at).label('date'),
        func.count(CrawlResult.id)
    ).filter(func.date(CrawlResult.created_at) >= seven_days_ago)\
     .group_by('date').all()
    
    stats_dict = {str(t[0]): t[1] for t in trend_stats}
    dates = []
    counts = []
    for i in range(7):
        d = seven_days_ago + timedelta(days=i)
        d_str = str(d)
        dates.append(d_str)
        counts.append(stats_dict.get(d_str, 0))

    trend_data = {
        'dates': dates,
        'counts': counts
    }
    
    # 4. 词云/关键词 (Bar) - 简单模拟，实际应用需NLP
    # 这里取最近的标题进行简单字词统计（仅作演示）
    recent_titles = db.session.query(CrawlResult.title).order_by(CrawlResult.id.desc()).limit(50).all()
    keywords = {}
    for t in recent_titles:
        title = t[0]
        if not title: continue
        # 简单分词逻辑：按空格或常见标点
        parts = title.split(' ')
        for p in parts:
            if len(p) > 1:
                keywords[p] = keywords.get(p, 0) + 1
    
    top_keywords = sorted(keywords.items(), key=lambda x: x[1], reverse=True)[:10]
    keyword_data = [{'name': k[0], 'value': k[1]} for k in top_keywords]

    # 5. 情感分析 (Pie) - 模拟数据（基于总量的比例）
    # 在实际系统中，应从数据库查询已分析的情感结果
    total_for_sentiment = total_data if total_data > 0 else 100
    # 假设分布：正面 60%, 中立 30%, 负面 10%
    pos = int(total_for_sentiment * 0.6)
    neu = int(total_for_sentiment * 0.3)
    neg = total_for_sentiment - pos - neu
    sentiment_data = [
        {'value': pos, 'name': '正面', 'itemStyle': {'color': '#22c55e'}},
        {'value': neu, 'name': '中立', 'itemStyle': {'color': '#94a3b8'}},
        {'value': neg, 'name': '负面', 'itemStyle': {'color': '#ef4444'}}
    ]

    # 6. 任务状态 (Pie)
    task_stats = db.session.query(
        CrawlTask.status,
        func.count(CrawlTask.id)
    ).group_by(CrawlTask.status).all()
    
    status_map = {'completed': '成功', 'running': '进行中', 'failed': '失败', 'pending': '等待中'}
    color_map = {'completed': '#22c55e', 'running': '#eab308', 'failed': '#ef4444', 'pending': '#94a3b8'}
    
    task_data = []
    for s, c in task_stats:
        name = status_map.get(s, s)
        color = color_map.get(s, '#94a3b8')
        task_data.append({'name': name, 'value': c, 'itemStyle': {'color': color}})
    if not task_data:
        task_data = [{'name': '无任务', 'value': 0, 'itemStyle': {'color': '#94a3b8'}}]

    return jsonify({
        'stats': {
            'total_data': total_data,
            'total_tasks': total_tasks,
            'today_count': today_count
        },
        'source_dist': source_data,
        'trend': trend_data,
        'keywords': keyword_data,
        'sentiment': sentiment_data,
        'task_dist': task_data
    })
