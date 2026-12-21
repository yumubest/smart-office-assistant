import os
# ============================================================
# 智能体工具集模块
# 功能：定义 LangChain Agent 可调用的所有自定义工具
# 包含：时间查询、知识库检索、联网搜索、邮件发送
# 技术栈：LangChain @tool 装饰器 + Tavily API + SQLite + SMTP
# ============================================================

import smtplib                                    # SMTP 邮件发送协议
import ssl                                        # SSL 加密，保障邮件传输安全
import sqlite3                                    # SQLite 轻量数据库，存储联系人信息
from email.mime.text import MIMEText              # 构造纯文本邮件内容
from email.mime.multipart import MIMEMultipart    # 构造多部分邮件（支持附件扩展）
from langchain_core.tools import tool              # LangChain 工具装饰器，将函数转为 Agent 可调用工具
from Rag import Rag_func                          # 引入 RAG 知识库检索函数
from langchain_tavily import TavilySearch         # Tavily 联网搜索工具封装

# ============================================================
# 联网搜索工具（延迟初始化）
# TavilySearch 实例在首次使用时才创建，确保密钥已注入
# ============================================================
_web_search_instance = None

def _get_web_search():
    global _web_search_instance
    if _web_search_instance is None:
        api_key = os.environ.get("TAVILY_API_KEY", "")
        _web_search_instance = TavilySearch(
            max_results=1,
            tavily_api_key=api_key,
        )
    return _web_search_instance

@tool
def web_search(query: str) -> str:
    """联网搜索工具，用于搜索实时网络信息。"""
    searcher = _get_web_search()
    results = searcher.invoke({"query": query})
    if isinstance(results, list):
        return chr(10).join([r.get("content", str(r)) for r in results])
    return str(results)


# ============================================================
# 工具 1：时间查询工具
# 功能：获取当前时间、日期、星期等信息
# 触发场景：用户问"现在几点了？""今天星期几？""明天几号？"等
# ============================================================
@tool
def get_current_time(query_type: str = "current") -> str:
    """获取时间相关的信息

    该工具用于获取各种时间相关的信息，支持多种查询类型。
    当用户询问时间、日期、星期等问题时使用。

    Args:
        query_type: 查询参数，指定要获取的时间类型
            "current": 获取当前完整时间（年-月-日 时:分:秒）
            "tomorrow": 获取明天的日期（年-月-日）
            "date": 获取今天的日期（年-月-日）
            "yesterday": 获取昨天的日期（年-月-日）
            "weekday": 获取今天是星期几

    Returns:
        str: 格式化的时间信息字符串，包含中文描述和具体时间
        
    Examples:
        >>> get_current_time("current")
        "当前时间：2026年07月29 14:30:45"
        >>> get_current_time("weekday")
        "今天是星期二"
    """
    import datetime
    from datetime import timedelta

    # 获取当前日期时间对象
    now = datetime.datetime.now()
    
    # 根据 query_type 返回不同格式的时间信息
    if query_type == "current":
        # 完整时间，精确到秒
        return now.strftime("当前时间：%Y年%m月%d %H:%M:%S")
    elif query_type == "date":
        # 仅日期部分
        return now.strftime("今天是：%Y年%m月%d")
    elif query_type == "tomorrow":
        # 明天的日期（当前时间 +1 天）
        tomorrow = now + timedelta(days=1)
        return tomorrow.strftime("明天是：%Y年%m月%d")
    elif query_type == "yesterday":
        # 昨天的日期（当前时间 -1 天）
        yesterday = now - timedelta(days=1)
        return yesterday.strftime("昨天是：%Y年%m月%d")
    elif query_type == "weekday":
        # 星期几（将数字 0-6 转换为中文星期一至星期日）
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        return f"今天是{weekdays[now.weekday()]}"
    else:
        # 非法参数处理
        return "不支持的查询类型"


# ============================================================
# 工具 2：知识库检索工具
# 功能：从本地 RAG 知识库中检索办公软件使用技巧
# 触发场景：用户问"Excel 怎么求和？""Word 如何设置标题？"等
# 实现：直接调用 Rag.py 中的向量相似度检索函数
# ============================================================
@tool
def search_knowledge(query: str) -> str:
    """
    查询本地知识库，用于回答办公软件使用技巧相关问题

    该工具用于查询本地知识库中的办公软件技巧，包括但不限于：
    - Microsoft Office (Word, Excel, PowerPoint) 使用技巧
    - WPS Office 使用技巧
    - PDF 处理技巧
    - 其他办公软件相关问题

    Args:
        query: str, 用户的查询问题，自然语言描述

    Returns:
        str: 知识库中匹配的相关内容，如果没有匹配内容则返回空字符串
        
    Examples:
        >>> search_knowledge("Excel怎么求和")
        "Excel求和可以使用SUM函数，语法：=SUM(范围)\\n例如：=SUM(A1:A10) 对A1到A10单元格求和"
    """
    # 调用 RAG 检索函数，进行向量相似度匹配
    docs = Rag_func(query)
    return docs


# ============================================================
# 邮件发送配置
# QQ 邮箱 SMTP 服务配置
# smtp_server: QQ 邮箱的 SMTP 服务器地址
# smtp_port:   SSL 加密端口（465 为 QQ 邮箱标准 SSL 端口）
# sender_email: 发件人邮箱地址
# sender_password: 邮箱授权码（注意：不是邮箱登录密码，需要在 QQ 邮箱设置中单独生成）
# ============================================================
EMAIL_CONFIG = {
    "smtp_server": "smtp.qq.com",
    "smtp_port": 465,
    "sender_email": os.environ.get("EMAIL_SENDER", ""),
    "sender_password": os.environ.get("EMAIL_PASSWORD", ""),
}

# 联系人数据库文件路径（与 main.py 中保持一致）
DB_PATH = "contacts.db"


# ============================================================
# 辅助函数：根据联系人姓名查询邮箱
# 功能：在发送邮件时，将"姓名"格式的收件人转换为邮箱地址
# 使用 SQL LIKE 模糊匹配，支持部分姓名匹配（如"小张"可匹配"张三"）
# ============================================================
def get_contact_email(contact_name):
    """
    根据联系人姓名查询邮箱地址
    
    Args:
        contact_name: 联系人姓名（支持模糊匹配）
        
    Returns:
        str: 联系人邮箱地址，如果未找到返回 None
    """
    # 连接 SQLite 数据库
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # 使用 LIKE 模糊匹配，%contact_name% 表示包含该姓名关键字的记录
    c.execute("SELECT email FROM contacts WHERE name LIKE ?", (f"%{contact_name}%",))
    # fetchone 只取第一条匹配结果
    result = c.fetchone()
    conn.close()
    # 如果找到结果返回邮箱字符串，否则返回 None
    return result[0] if result else None


# ============================================================
# 工具 3：邮件发送工具
# 功能：向指定收件人发送电子邮件
# 支持两种收件人格式：
#   1. 直接填邮箱地址（如 "abc@qq.com"）
#   2. 填写联系人姓名（如 "小黑"），自动从数据库查询邮箱
# 技术流程：构造邮件 → SSL 加密连接 → 登录 SMTP → 发送
# ============================================================
@tool
def send_email(receiver: str, subject: str, body: str) -> str:
    """发送邮件给指定的收件人

    该工具用于发送电子邮件给指定收件人，支持两种收件人格式：
    1. 直接输入邮箱地址（如：abc@qq.com）
    2. 输入联系人姓名（如：小黑），系统会自动从联系人数据库查询对应邮箱

    Args:
        receiver: str, 收件人，可以是邮箱地址或联系人姓名
        subject: str, 邮件主题，简明扼要地说明邮件内容
        body: str, 邮件正文内容，支持纯文本格式

    Returns:
        str: 邮件发送结果的提示信息，包含成功或失败的详细说明
        
    Examples:
        >>> send_email("小黑", "会议通知", "明天上午10点开会")
        "邮件已成功发送到小黑 (2474573362@qq.com)，主题：会议通知"
        
        >>> send_email("abc@qq.com", "工作报告", "这是本周的工作报告")
        "邮件已成功发送到 abc@qq.com，主题：工作报告"
        
        >>> send_email("不存在的人", "测试", "测试内容")
        "未找到联系人 '不存在的人' 的邮箱地址，请提供正确的邮箱地址或先添加联系人"
    """
    try:
        # Step 1: 判断收件人格式
        # 检查是否包含 "@" 和 "."，如果包含则视为合法邮箱地址
        if "@" in receiver and "." in receiver:
            receiver_email = receiver               # 直接使用邮箱地址
        else:
            # 否则视为联系人姓名，从 SQLite 数据库查询邮箱
            receiver_email = get_contact_email(receiver)
            if not receiver_email:
                # 数据库中未找到该联系人，返回错误提示
                return f"未找到联系人 '{receiver}' 的邮箱地址，请提供正确的邮箱地址或先添加联系人"
        
        # Step 2: 构建邮件对象
        # MIMEMultipart 是多功能邮件容器，支持同时包含文本、HTML、附件等
        msg = MIMEMultipart()
        msg["From"] = EMAIL_CONFIG["sender_email"]   # 发件人
        msg["To"] = receiver_email                   # 收件人
        msg["Subject"] = subject                     # 主题

        # 附加正文内容，使用 UTF-8 编码支持中文
        msg.attach(MIMEText(body, "plain", "utf-8"))

        # Step 3: SSL 加密连接 SMTP 服务器并发送
        # ssl.create_default_context() 创建安全的 SSL 上下文
        context = ssl.create_default_context()
        # SMTP_SSL 直接建立 SSL 加密连接（端口 465），比 STARTTLS 更安全
        with smtplib.SMTP_SSL(EMAIL_CONFIG["smtp_server"], EMAIL_CONFIG["smtp_port"], context=context) as server:
            # 使用邮箱授权码登录 SMTP 服务器（非登录密码）
            server.login(EMAIL_CONFIG["sender_email"], EMAIL_CONFIG["sender_password"])
            # 发送邮件：发件人 → 收件人，msg.as_string() 将邮件对象转为字符串
            server.sendmail(EMAIL_CONFIG["sender_email"], receiver_email, msg.as_string())

        # Step 4: 返回成功信息，包含收件人姓名和实际邮箱地址
        return f"邮件已成功发送到 {receiver} ({receiver_email})，主题：{subject}"
    
    # 捕获所有异常（网络错误、认证失败等），返回友好的错误提示
    except Exception as e:
        return f"邮件发送失败，错误信息：{str(e)}"


# ============================================================
# 工具注册：将所有工具打包成列表，供 Agent 调用
# 顺序无关紧要，Agent 会根据系统提示词自动路由
# ============================================================
tools = [
    get_current_time,   # 工具1：时间查询
    search_knowledge,   # 工具2：知识库检索
    web_search,         # 工具3：联网搜索（Tavily API）
    send_email,         # 工具4：邮件发送
]

"""
工具列表说明：
1. get_current_time : 时间相关查询，支持多种时间格式
2. search_knowledge : 本地 RAG 知识库检索，获取办公软件使用技巧
3. web_search       : 通过 Tavily API 联网搜索，获取实时网络信息
4. send_email       : 邮件发送，支持联系人姓名自动识别

使用说明：
- 智能体（Agent）会根据用户的问题自动选择合适的工具
- 每个工具都有详细的文档字符串（docstring），供大模型理解工具用途
- 工具之间相互独立，可单独使用或组合使用
"""