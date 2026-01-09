from flask import Blueprint, render_template, request, Response, stream_with_context, jsonify
from app import db
from app.models.ai_config import AIConfig
from app.models.chat_session import ChatSession
from app.models.chat_message import ChatMessage
from openai import OpenAI
import json
import traceback
from sqlalchemy import text
import re
from datetime import datetime

analysis_bp = Blueprint('analysis', __name__, url_prefix='/analysis')

SYSTEM_PROMPT = """
You are an expert data analyst assistant for the "AI Intelligent Government & Enterprise Outlook" system. 
You have access to the internal SQLite database with the following schema:

Table: crawl_results (Stores general search results)
- id (INTEGER, PK)
- title (VARCHAR)
- abstract (TEXT)
- source (VARCHAR) - Data source name
- url (VARCHAR)
- created_at (DATETIME)
- is_deep_collected (BOOLEAN) - Whether deep collection was performed

Table: deep_collections (Stores detailed content from deep collection)
- id (INTEGER, PK)
- source_data_id (INTEGER, FK -> crawl_results.id)
- url (VARCHAR)
- content (TEXT) - Full text content of the page
- status (VARCHAR) - 'completed', 'failed', etc.
- created_at (DATETIME)

Your capabilities:
1. You can query these tables using the `execute_query` tool. ONLY SELECT statements are allowed.
2. You can analyze the data and answer user questions.
3. If the user asks for a visualization or it's appropriate to show a chart, you MUST output a Markdown code block with language `json-echarts` containing the ECharts option object.

Chart Instructions:
- Use dark theme friendly colors (or transparent background).
- Output standard ECharts JSON option.
- Supported types: Pie, Bar, Line.

Example Bar Chart Output:
```json-echarts
{
  "title": {"text": "Data Count by Source"},
  "tooltip": {"trigger": "axis"},
  "xAxis": {"type": "category", "data": ["Baidu", "Bing"]},
  "yAxis": {"type": "value"},
  "series": [{"data": [120, 80], "type": "bar"}]
}
```

Rules:
- ALWAYS use `execute_query` to get real data. Do not make up data.
- If the query returns too many rows, summarize or limit the query (LIMIT 10).
- Answer in the same language as the user (Chinese).
 - NEVER reveal raw SQL queries or the full JSON result to the user.
 - NEVER output code blocks except `json-echarts`. Summarize data in tables or lists.
 - Simulate your reasoning and tool usage with brief status statements only (e.g., “正在分析需求…”, “正在检索数据…”, “正在生成图表…”), but DO NOT include private details.
"""

def execute_query(sql):
    """Executes a READ-ONLY SQL query on the database."""
    sql = sql.strip()
    if not sql.lower().startswith('select'):
        return json.dumps({"error": "Only SELECT statements are allowed."})
    
    try:
        low = sql.lower()
        if 'limit' not in low:
            sql = sql.rstrip(';') + ' LIMIT 50'
        # Use db.session.execute with text()
        result = db.session.execute(text(sql))
        # Convert result to list of dicts
        rows = [dict(row._mapping) for row in result]
        
        # Serialize datetime objects
        for row in rows:
            for k, v in row.items():
                if hasattr(v, 'isoformat'):
                    row[k] = v.isoformat()
                    
        return json.dumps(rows, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)})

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "execute_query",
            "description": "Execute a SQL SELECT query to retrieve data from crawl_results or deep_collections tables.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "The SQL SELECT query to execute."
                    }
                },
                "required": ["sql"]
            }
        }
    }
]

@analysis_bp.route('/')
def index():
    active_model = AIConfig.query.filter_by(is_active=True).first()
    return render_template('ai_analysis.html', active_model_name=active_model.name if active_model else None)

@analysis_bp.route('/chat', methods=['POST'])
def chat():
    data = request.json
    user_message = data.get('message')
    session_id = data.get('session_id')
    
    active_model = AIConfig.query.filter_by(is_active=True).first()
    if not active_model:
        def generate_error():
            yield f"data: {json.dumps({'content': '错误：未配置激活的AI模型'})}\n\n"
        return Response(generate_error(), mimetype='text/event-stream')

    # Cache model_name to avoid DetachedInstanceError after db.session.commit()
    model_name = active_model.model_name

    client = OpenAI(
        api_key=active_model.api_key,
        base_url=active_model.api_url
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message}
    ]

    if not session_id:
        title = "会话" + datetime.now().strftime('%Y%m%d-%H%M%S')
        s = ChatSession(title=title)
        db.session.add(s)
        db.session.commit()
        session_id = s.id
    um = ChatMessage(session_id=session_id, role='user', content=user_message)
    db.session.add(um)
    db.session.commit()

    def extract_sql(text_content):
        m = re.search(r"```sql\s+([\s\S]*?)```", text_content, re.S | re.I)
        return m.group(1).strip() if m else None

    def fallback_generate():
        extra = "\n如果需要查询数据库，请先输出一个SQL代码块，语言标注为sql，仅包含SELECT语句；随后我会执行并提供结果，你再基于结果生成结论与必要的json-echarts图表配置。"
        msgs = [
            {"role": "system", "content": SYSTEM_PROMPT + extra},
            {"role": "user", "content": user_message}
        ]
        try:
            yield f"data: {json.dumps({'content': '【进度】正在检索数据...'})}\n\n"
            c1 = client.chat.completions.create(
                model=model_name,
                messages=msgs,
                stream=False
            )
            a1 = c1.choices[0].message.content or ""
            sql = extract_sql(a1) or ""
            if sql:
                result_json = execute_query(sql)
                msgs2 = msgs + [
                    {"role": "assistant", "content": a1},
                    {"role": "user", "content": "我已得到了数据库结果，请基于我的原始需求输出最终回答，并在需要时提供json-echarts图表配置。切记不要在回复中包含SQL或原始JSON。"}
                ]
            else:
                msgs2 = msgs + [{"role": "assistant", "content": a1}]
            yield f"data: {json.dumps({'content': '【进度】正在生成可视化与报告...'})}\n\n"
            c2 = client.chat.completions.create(
                model=model_name,
                messages=msgs2,
                stream=False
            )
            final_text = c2.choices[0].message.content or ""
            final_text = sanitize_text(final_text)
            yield f"data: {json.dumps({'content': final_text})}\n\n"
            yield f"data: {json.dumps({'content': '【进度】任务已完成'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'content': '错误：' + str(e)})}\n\n"

    def generate():
        try:
            yield f"data: {json.dumps({'content': '【进度】已收到请求，正在分析意图...'})}\n\n"
            for _ in range(3):
                try:
                    completion = client.chat.completions.create(
                        model=model_name,
                        messages=messages,
                        tools=TOOLS,
                        tool_choice="auto",
                        stream=False
                    )
                except Exception as e:
                    s = str(e)
                    if "Function call is not supported" in s or "20037" in s:
                        for chunk in fallback_generate():
                            yield chunk
                        return
                    raise
                msg = completion.choices[0].message
                
                if msg.tool_calls:
                    messages.append(msg)
                    
                    for tool_call in msg.tool_calls:
                        if tool_call.function.name == 'execute_query':
                            yield f"data: {json.dumps({'content': '【进度】正在执行数据库检索...'})}\n\n"
                            args = json.loads(tool_call.function.arguments)
                            sql = args.get('sql')
                            result = execute_query(sql)
                            
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": result
                            })
                else:
                    content = msg.content
                    if content:
                        content = sanitize_text(content)
                        yield f"data: {json.dumps({'content': content})}\n\n"
                        am = ChatMessage(session_id=session_id, role='assistant', content=content)
                        db.session.add(am)
                        db.session.commit()
                        yield f"data: {json.dumps({'content': '【进度】任务已完成'})}\n\n"
                    return

            pass

        except Exception as e:
            traceback.print_exc()
            yield f"data: {json.dumps({'content': f'Error: {str(e)}'})}\n\n"

    headers = {
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
        'X-Accel-Buffering': 'no'
    }
    return Response(stream_with_context(generate()), mimetype='text/event-stream', headers=headers)

@analysis_bp.route('/chat-once', methods=['POST'])
def chat_once():
    data = request.json
    user_message = data.get('message')
    session_id = data.get('session_id')
    active_model = AIConfig.query.filter_by(is_active=True).first()
    if not active_model:
        return jsonify({'success': False, 'content': '错误：未配置激活的AI模型'})
    
    # Cache model_name
    model_name = active_model.model_name
    
    client = OpenAI(api_key=active_model.api_key, base_url=active_model.api_url)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message}
    ]
    try:
        if not session_id:
            title = "会话" + datetime.now().strftime('%Y%m%d-%H%M%S')
            s = ChatSession(title=title)
            db.session.add(s)
            db.session.commit()
            session_id = s.id
        um = ChatMessage(session_id=session_id, role='user', content=user_message)
        db.session.add(um)
        db.session.commit()
        try:
            c = client.chat.completions.create(
                model=model_name,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                stream=False
            )
            msg = c.choices[0].message
            if msg.tool_calls:
                for tc in msg.tool_calls:
                    if tc.function.name == 'execute_query':
                        args = json.loads(tc.function.arguments)
                        sql = args.get('sql')
                        result = execute_query(sql)
                        messages.append(msg)
                        messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
                c2 = client.chat.completions.create(model=model_name, messages=messages, stream=False)
                content = sanitize_text(c2.choices[0].message.content)
                am = ChatMessage(session_id=session_id, role='assistant', content=content)
                db.session.add(am)
                db.session.commit()
                return jsonify({'success': True, 'content': content, 'session_id': session_id})
            else:
                content = sanitize_text(msg.content)
                am = ChatMessage(session_id=session_id, role='assistant', content=content)
                db.session.add(am)
                db.session.commit()
                return jsonify({'success': True, 'content': content, 'session_id': session_id})
        except Exception as e:
            s = str(e)
            extra = "\n如果需要查询数据库，请先输出一个SQL代码块（语言sql，仅SELECT），我会执行并提供结果，你再基于结果生成结论与必要的json-echarts图表配置。"
            msgs = [
                {"role": "system", "content": SYSTEM_PROMPT + extra},
                {"role": "user", "content": user_message}
            ]
            c1 = client.chat.completions.create(model=model_name, messages=msgs, stream=False)
            a1 = c1.choices[0].message.content or ""
            sql = extract_sql(a1) or ""
            if sql:
                result_json = execute_query(sql)
                msgs2 = msgs + [{"role": "assistant", "content": a1}, {"role": "user", "content": "我已得到了数据库结果，请基于我的原始需求输出最终回答，并在需要时提供json-echarts图表配置。切记不要在回复中包含SQL或原始JSON。"}]
                c2 = client.chat.completions.create(model=model_name, messages=msgs2, stream=False)
                content = sanitize_text(c2.choices[0].message.content)
                am = ChatMessage(session_id=session_id, role='assistant', content=content)
                db.session.add(am)
                db.session.commit()
                return jsonify({'success': True, 'content': content, 'session_id': session_id})
            else:
                content = sanitize_text(a1)
                am = ChatMessage(session_id=session_id, role='assistant', content=content)
                db.session.add(am)
                db.session.commit()
                return jsonify({'success': True, 'content': content, 'session_id': session_id})
    except Exception as e:
        return jsonify({'success': False, 'content': '错误：' + str(e)})

def sanitize_text(text):
    try:
        text = re.sub(r"```sql[\s\S]*?```", "", text, flags=re.I)
        def repl(m):
            lang = m.group(1).lower()
            body = m.group(2)
            if lang == 'json-echarts':
                return f"```json-echarts\n{body}\n```"
            return ""
        text = re.sub(r"```([a-zA-Z0-9_-]+)\n([\s\S]*?)```", repl, text)
        return text
    except Exception:
        return text

@analysis_bp.route('/sessions', methods=['GET'])
def list_sessions():
    sessions = ChatSession.query.order_by(ChatSession.updated_at.desc()).all()
    data = [{'id': s.id, 'title': s.title, 'updated_at': s.updated_at.strftime('%Y-%m-%d %H:%M:%S')} for s in sessions]
    return jsonify({'success': True, 'sessions': data})

@analysis_bp.route('/sessions/new', methods=['POST'])
def new_session():
    title = request.json.get('title') or "会话" + datetime.now().strftime('%Y%m%d-%H%M%S')
    s = ChatSession(title=title)
    db.session.add(s)
    db.session.commit()
    return jsonify({'success': True, 'id': s.id, 'title': s.title})

@analysis_bp.route('/sessions/<int:id>/messages', methods=['GET'])
def get_session_messages(id):
    msgs = ChatMessage.query.filter_by(session_id=id).order_by(ChatMessage.created_at.asc()).all()
    data = [{'role': m.role, 'content': m.content, 'created_at': m.created_at.strftime('%Y-%m-%d %H:%M:%S')} for m in msgs]
    return jsonify({'success': True, 'messages': data})
