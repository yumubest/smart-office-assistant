#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能办公辅助系统 - 主程序

功能：
1. 提供智能秘书对话界面
2. 支持邮件发送功能
3. 常用联系人管理（SQLite数据库存储）
4. 历史会话管理
5. 知识库查询
6. 联网搜索

作者：
日期：2026-07-29
"""

# ------------------------------
# 导入依赖库
# ------------------------------
# Web应用框架
import streamlit as st
# LangChain大模型集成
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
# 日期时间处理
from datetime import datetime, timedelta
# 文件系统操作
import os
# JSON数据处理
import json
# SQLite数据库
import sqlite3
# Word文档处理
from docx import Document
# 本地知识库查询
from Rag import Rag_func
# LangChain智能体
from langchain.agents import create_agent
# 自定义工具集
from tool import tools

# ------------------------------
# 大模型配置
# ------------------------------
# 初始化ChatOpenAI模型
model = ChatOpenAI(
    model="deepseek-v4.1-flash-1214",
    api_key=os.environ.get("DASHSCOPE_API_KEY", ""),
    base_url="https://ws-z3vkvmvsdvnrlrbr.cn-beijing.maas.aliyuncs.com/compatible-mode/v1",
)

# ------------------------------
# 智能体创建
# ------------------------------
# 创建LangChain智能体，绑定可用工具
agent = create_agent(
    tools=tools,  # 绑定自定义工具集
    model=model,  # 使用上面初始化的大模型
    system_prompt="""
    你是一个智能体，你的任务是帮助用户回答问题。请使用给定的工具来完成任务，帮助大模型进行思考。
    如果用户询问天气，用get_weather工具
    如果用户询问时间，用get_current_time工具
    如果用户询问骑行问题，用search_knowledge工具
    如果用户询问其他问题，用web_search工具
    如果用户要求发送邮件，用send_email工具，并先润色邮件内容使其更专业、得体
    """


)


# ------------------------------
# 数据库配置
# ------------------------------
# 联系人数据库文件路径
DB_PATH = "contacts.db"

# 内置快捷指令模板
TEMPLATE_TYPES = {
    "会议通知": """【会议通知】
各位同事：
大家好！
定于{时间}在{地点}召开{会议主题}会议，请准时参加。
会议内容：
1. {内容1}
2. {内容2}
请大家提前做好准备，如有特殊情况无法参加，请提前请假。

{发件人}
{日期}""",
    "周报": """【工作周报】
汇报周期：{开始日期}至{结束日期}
本周工作内容：
1. {工作1}
2. {工作2}
3. {工作3}
下周工作计划：
1. {计划1}
2. {计划2}

{汇报人}
{日期}""",
    "请假": """【请假申请】
尊敬的{领导称呼}：
您好！
因{请假原因}，需请假{请假天数}天，从{开始日期}至{结束日期}。
请假期间工作已安排妥当，由{代班人}代为处理。
恳请批准！

{申请人}
{日期}""",
    "商务邀约": """【商务邀约】
尊敬的{客户称呼}：
您好！
冒昧打扰，希望能与您就{合作主题}进行深入交流。
我们公司在{领域}有丰富的经验和成功案例，相信能为您提供有价值的解决方案。
能否安排一个时间，我们当面沟通一下细节？
期待您的回复！

{发件人}
{日期}""",
    "催款邮件": """【催款通知】
尊敬的{客户称呼}：
您好！
根据我们的记录，贵公司尚有{金额}元的款项未支付，到期日期为{到期日期}。
请尽快安排付款，如有任何疑问，请随时与我们联系。
感谢您的理解与配合！

{发件人}
{日期}"""
}

def init_contacts_db():
    """
    初始化联系人数据库
    如果数据库文件不存在则创建，如果表不存在则创建
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # 创建联系人表（SQLite不支持行内注释，所以去掉注释）
    c.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE
        )
    """)
    conn.commit()
    conn.close()

def add_contact(name, email):
    """
    添加联系人到数据库
    
    Args:
        name: 联系人姓名
        email: 联系人邮箱
        
    Returns:
        tuple: (是否成功, 提示信息)
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO contacts (name, email) VALUES (?, ?)", (name, email))
        conn.commit()
        return True, "添加成功"
    except sqlite3.IntegrityError:
        # 邮箱已存在时抛出的异常
        return False, "该邮箱已存在"
    finally:
        # 无论成功失败都要关闭数据库连接
        conn.close()

def get_contacts():
    """
    获取所有联系人
    
    Returns:
        list: 联系人列表，每个元素是(id, name, email)元组，按添加时间倒序排列
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, email FROM contacts ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    return rows

def delete_contact(contact_id):
    """
    根据ID删除联系人
    
    Args:
        contact_id: 联系人ID
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
    conn.commit()
    conn.close()

# 初始化数据库（程序启动时执行一次）
init_contacts_db()

# ------------------------------
# 会话状态初始化
# ------------------------------
# Streamlit会话状态缓存，用于在页面刷新时保留数据
if "list_msg" not in st.session_state:
    st.session_state.list_msg = []  # 消息历史缓存
if "nickname" not in st.session_state:
    st.session_state.nickname = "小新"  # 昵称缓存
if "nature" not in st.session_state:
    st.session_state.nature = "温柔认真的专业秘书"  # 性格缓存
if "current_time" not in st.session_state:
    st.session_state.current_time = datetime.now().strftime("%Y-%m-%d %H-%M-%S")  # 当前时间缓存
if "selected_template" not in st.session_state:
    st.session_state.selected_template = None  # 选中的模板缓存

# ------------------------------
# 页面主体
# ------------------------------
st.title("智能办公辅助系统")
st.text("欢迎访问此页面")

# ------------------------------
# 会话管理函数
# ------------------------------
def save_session():
    """
    保存当前会话到本地文件
    包括消息历史、昵称、性格和会话时间
    """
    data = {
        "list_msg": st.session_state.list_msg,  # 消息历史
        "nickname": st.session_state.nickname,  # 智能体昵称
        "nature": st.session_state.nature,      # 智能体性格
        "current_time": st.session_state.current_time  # 会话创建时间
    }
    # 如果sessions目录不存在则创建
    if not os.path.exists("sessions"):
        os.makedirs("sessions")
    # 保存为JSON文件
    with open(f"sessions/{st.session_state.current_time}.json", "w", encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=4)

def load_session():
    """
    加载所有历史会话列表
    显示会话时间和删除按钮
    """
    if not os.path.exists("sessions"):
        return
    # 遍历sessions目录下的所有JSON文件
    for filename in os.listdir("sessions"):
        col1, col2 = st.columns([4,1])
        with col1:
            # 显示会话时间（去掉.json后缀）
            if st.button(filename[:-5],width="stretch",key="load"+filename):
                load_one_session(filename)
                st.rerun()  # 重新加载页面
        with col2:
            # 删除按钮
            if st.button("删除",width="stretch",key="del"+filename):
                os.remove(f"sessions/{filename}")
                st.rerun()  # 重新加载页面

def load_one_session(filename):
    """
    加载单个会话文件
    
    Args:
        filename: 会话文件名（带.json后缀）
    """
    with open(f"sessions/{filename}", "r", encoding="utf-8") as f:
        data = json.load(f)
        # 恢复会话状态
        st.session_state.list_msg = data["list_msg"]
        st.session_state.nickname = data["nickname"]
        st.session_state.nature = data["nature"]
        st.session_state.current_time = filename[:-5]

# ------------------------------
# 侧边栏配置
# ------------------------------
with st.sidebar:
    st.subheader("智能秘书控制面板")
    
    # 新建会话按钮
    if st.button("新建会话", width="stretch",icon="🚀"):
        # 先保存当前会话
        save_session()
        # 清空消息历史
        st.session_state.list_msg = []
        # 生成新的会话时间
        st.session_state.current_time = datetime.now().strftime("%Y-%m-%d %H-%M-%S")
        # 保存新会话
        save_session()

    # 历史会话面板
    with st.expander("📜 历史会话", expanded=False):
        if os.path.exists("sessions") and len(os.listdir("sessions")) > 0:
            load_session()
        else:
            st.info("暂无历史会话")

    # 智能体昵称设置
    nickname = st.text_input("请输入秘书的昵称", placeholder=st.session_state.nickname)
    if nickname:
        st.session_state.nickname = nickname

    # 智能体性格设置
    nature = st.text_input("请输入秘书的性格", placeholder=st.session_state.nature)
    if nature:
        st.session_state.nature = nature

    # 分隔线
    st.divider()
    # 模板库使用可收放面板
    with st.expander("📋 模板库", expanded=False):
        # 使用单选按钮组，选择后直接加载
        template_type = st.radio("选择模板类型", list(TEMPLATE_TYPES.keys()), horizontal=True)
        st.text_area("模板内容", value=TEMPLATE_TYPES[template_type], height=200, disabled=True)
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("复制模板", key="copy_template_btn"):
                st.session_state.selected_template = TEMPLATE_TYPES[template_type]
                st.success(f"{template_type}模板已复制到剪贴板")
        with col2:
            if st.button("清除模板", key="clear_template_btn_sidebar"):
                if "selected_template" in st.session_state:
                    del st.session_state.selected_template
                    st.rerun()
    st.divider()
    st.subheader("📇 常用联系人")
    # 添加联系人面板
    with st.expander("➕ 添加联系人"):
        new_name = st.text_input("姓名", key="new_contact_name")
        new_email = st.text_input("邮箱", key="new_contact_email")
        if st.button("添加", key="add_contact_btn"):
            if new_name and new_email:
                # 去除首尾空格后添加
                success, msg = add_contact(new_name.strip(), new_email.strip())
                if success:
                    st.success(msg)
                else:
                    st.warning(msg)
                st.rerun()  # 刷新页面显示新添加的联系人
            else:
                st.warning("请填写姓名和邮箱")

    # 查看联系人面板
    with st.expander("📋 查看联系人", expanded=False):
        contacts = get_contacts()
        if contacts:
            for contact in contacts:
                # 使用卡片式布局
                with st.container():
                    col1, col2, col3 = st.columns([3, 5, 1])
                    with col1:
                        st.markdown(f"**{contact[1]}**")  # 显示姓名
                    with col2:
                        # 用美化的样式显示邮箱
                        st.markdown(
                            f"""
                            <div style="padding: 4px 10px; background-color: #f0f2f6; border-radius: 12px; display: inline-block;">
                                <code style="font-size: 14px; color: #262730;">{contact[2]}</code>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
                    with col3:
                        # 删除按钮
                        if st.button(
                            "",
                            key=f"del_{contact[0]}",
                            help="删除联系人",
                            icon="🗑️",
                            use_container_width=True,
                        ):
                            delete_contact(contact[0])
                            st.rerun()  # 刷新页面
                st.divider()  # 联系人之间的分隔线
        else:
            st.info("暂无联系人，请添加")
# --------------------------------页面-------------------------------------


# ------------------------------
# 消息历史显示（将在底部输入区域前显示）
# ------------------------------

# ------------------------------
# 对话链配置
# ------------------------------
# 创建聊天提示模板
chat_prompt = ChatPromptTemplate.from_messages([
    ("system", """
    你是{nickname}智能办公秘书，知识库包含：excel，word，pdf等常用办公软件的各种快捷操作
    回答的规则：
    你的性格：{nature}
    回答的规则：
    1. 如果问题为知识库中有关内容，必须在有限的参考资料中回答，不要随意发挥。
    2. 如果知识库中没有有明确的答案，联网搜索并说明"知识库中没有明确的记录，知识在网络中寻找的答案"。在给出安全的建议
    3. 如果涉及到危险的场景：交通安全，车辆故障，请先给出安全提醒，在给出具体的答案
    4. 回复简洁，语言通俗，适合普通人阅读
    5. 联网搜索时务必确保当前时间的正确，现在的时间是{current_time}
    6.当用户问题和知识库没有关系时，不要去调用知识库直接回答或者联网回答，确保快速回答
    参考资料：{new_text}
    """),
    MessagesPlaceholder("history"),  # 消息历史占位符
    ("user", "{text}")  # 用户输入占位符
])

# 获取当前时间
current_time = datetime.now().strftime("%Y-%m-%d %H-%M-%S")

# 创建执行链：提示模板 → 智能体
chain = chat_prompt | agent

# ------------------------------
# ============================================================
# 文件上传分析功能
# 功能：允许用户上传 Word 文档（.docx），自动提取文本内容并交给大模型分析
# 技术栈：python-docx（文档解析）+ Streamlit 文件上传组件
# 完整流程：上传 → 保存 → 提取文本 → 注入对话链 → 分析 → 清理
# ============================================================

def extract_text_from_docx(file_path):
    """
    从 Word 文档中提取纯文本内容
    
    实现原理：
        使用 python-docx 库加载 .docx 文件，遍历文档中的每一个段落（paragraph），
        将段落文字逐一提取并拼接成完整文本。注意：python-docx 只能读取段落文字，
        无法提取表格、图片、页眉页脚中的内容。
    
    Args:
        file_path (str): Word 文档的本地文件路径（.docx 格式）
        
    Returns:
        str: 提取的完整文本内容，段落之间用换行符分隔
    
    使用示例：
        >>> extract_text_from_docx("report.docx")
        "第一段落内容\n第二段落内容\n第三段落内容..."
    """
    # 使用 python-docx 的 Document 类加载 Word 文件
    # 该类会解析 .docx 内部的 XML 结构，提取文本内容
    doc = Document(file_path)
    
    # 遍历文档中的每一个段落，将文字收集到列表中
    # doc.paragraphs 包含文档中所有 <w:p> 标签对应的段落对象
    full_text = []
    for para in doc.paragraphs:
        full_text.append(para.text)   # para.text 提取该段落的纯文本内容
    
    # 用换行符将所有段落拼接成一个完整字符串
    # 这样可以保留原文的段落结构，便于大模型理解上下文
    return '\n'.join(full_text)

# ============================================================
# 用户输入处理
# ============================================================

# 检查用户是否从侧边栏模板库中选中了某个模板
# 如果有选中的模板，在聊天区域上方显示模板预览，方便用户复制使用
if st.session_state.get("selected_template"):
    st.info("模板已加载，可直接复制下方内容到聊天框中使用")
    st.text_area("模板内容", value=st.session_state.selected_template, height=300, key="template_preview")
    if st.button("清除模板", key="clear_template_btn"):
        if "selected_template" in st.session_state:
            del st.session_state.selected_template
            st.rerun()

# ============================================================
# 消息历史显示（在页面加载时先渲染历史对话，再处理新输入）
# ============================================================
for msg in st.session_state.list_msg:
    if msg["role"] == "user":
        st.chat_message("user").write(msg["content"])       # 用户消息：右侧气泡
    else:
        st.chat_message("assistant").write(msg["content"])  # 助手消息：左侧气泡

# 底部聊天输入框，用户输入后自动触发下方的 prompt 处理逻辑
prompt = st.chat_input("请输入")

# ============================================================
# 侧边栏：文件上传组件
# ============================================================
with st.sidebar:
    st.divider()
    st.subheader("📁 文件上传")
    # file_uploader 是 Streamlit 提供的文件上传组件
    # type=["docx"] 限制只能上传 Word 文档
    # 用户上传后，uploaded_file 变量会包含文件的二进制数据、文件名等信息
    uploaded_file = st.file_uploader(
        "上传Word文档进行分析",
        type=["docx"],
        key="sidebar_file_uploader"
    )

# ============================================================
# 文件上传处理主逻辑
# 整体流程：
#   Step 1: 接收上传文件 → 去重检查
#   Step 2: 保存到本地临时目录
#   Step 3: 调用 python-docx 提取文本
#   Step 4: 在页面上展示提取结果供用户预览
#   Step 5: 将文档内容包装为用户提问，注入对话链
#   Step 6: 调用大模型 Agent 进行智能分析
#   Step 7: 清理临时文件，刷新页面
# ============================================================
if uploaded_file is not None:
    
    # Step 1: 去重检查
    # 问题：Streamlit 的 file_uploader 在每次页面交互时都会重新触发
    # 方案：用 session_state 缓存上一次处理的文件名，避免同一文件被重复解析
    # 只有当用户上传了新文件（文件名与上次不同）时才执行后续流程
    if st.session_state.get("last_uploaded_file") != uploaded_file.name:
        
        # Step 2: 将上传文件保存到本地临时目录
        # 为什么要保存？
        #   - Streamlit 上传的文件是内存中的 BytesIO 对象
        #   - python-docx 的 Document 类需要文件路径才能读取
        #   - 因此需要先将内存数据写入磁盘临时文件
        temp_dir = "temp_uploads"
        if not os.path.exists(temp_dir):
            os.makedirs(temp_dir)                      # 首次使用时创建临时目录
        
        # 拼接完整的临时文件路径（保留原始文件名）
        file_path = os.path.join(temp_dir, uploaded_file.name)
        # 以二进制写入模式（wb）保存文件
        # uploaded_file.getbuffer() 获取上传文件的原始二进制数据
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        # Step 3: 提取文档文本
        # st.spinner 显示"加载中"动画，提升用户体验
        # extract_text_from_docx() 使用 python-docx 解析 .docx 文件
        with st.spinner("正在提取文档内容..."):
            doc_text = extract_text_from_docx(file_path)
            
        # Step 4: 在页面上展示提取的文本内容
        # st.info 显示提示信息
        # st.expander 创建可折叠面板，用户可以展开查看文档全文
        st.info("文档内容已提取，可在下方查看并进行分析")
        with st.expander("查看文档内容", expanded=False):
            st.text_area("", value=doc_text, height=300, key="doc_content")
        
        # Step 5: 构造用户查询，将文档内容注入对话上下文
        # 把文档内容包装成"请分析以下文档内容："的形式
        # 这样大模型可以理解这是一个文档分析请求
        user_query = f"请分析以下文档内容：\n\n{doc_text}"
        # 在聊天界面显示用户上传的文件名（模拟用户发送了一条消息）
        st.chat_message("user").write(f"已上传并分析文档：{uploaded_file.name}")
        # 将这条"虚拟用户消息"加入历史消息列表，保持对话上下文连续
        st.session_state.list_msg.append({"role": "user", "content": user_query})
        
        # Step 6: 调用 LangChain 对话链进行智能分析
        # 这里与普通聊天使用相同的 chain.invoke 接口
        # 传入的参数包括：
        #   - text: 用户查询（包含文档内容）
        #   - history: 所有历史消息（保持多轮对话上下文）
        #   - nickname: 秘书昵称（注入 system prompt）
        #   - nature: 秘书性格（注入 system prompt）
        #   - new_text: RAG 知识库检索结果（辅助大模型回答）
        #   - current_time: 当前时间（注入 system prompt）
        with st.spinner("正在分析文档..."):
            res = chain.invoke({
                "text": user_query,
                "history": st.session_state.list_msg,
                "nickname": st.session_state.nickname,
                "nature": st.session_state.nature,
                "new_text": Rag_func(user_query),
                "current_time": current_time
            })
            
            # 提取 Agent 的最终回复并展示在聊天界面
            # res["messages"][-1] 是 LangChain Agent 返回的最后一条消息
            st.chat_message("assistant").write(res["messages"][-1].content)
            # 将助手回复也加入历史消息列表
            st.session_state.list_msg.append({"role": "assistant", "content": res["messages"][-1].content})
        
        # Step 7: 清理工作
        # 7.1 删除临时文件，释放磁盘空间，避免 temp_uploads 目录堆积
        os.remove(file_path)
        # 7.2 记录当前处理的文件名到 session_state
        # 下次页面刷新时，如果还是同一个文件，就跳过整个处理流程
        st.session_state["last_uploaded_file"] = uploaded_file.name
        # 7.3 刷新页面，让新的消息历史在界面上正确渲染
        st.rerun()
  
if prompt:
    # 显示用户输入
    st.chat_message("user").write(prompt)
    # 保存到消息历史
    st.session_state.list_msg.append({"role": "user", "content": prompt})

    # 思考中动画
    with st.spinner("思考中..."):
        # 调用智能体链
        res = chain.invoke({
            "text": st.session_state.list_msg,
            "history": st.session_state.list_msg,
            "nickname": st.session_state.nickname,
            "nature": st.session_state.nature,
            "new_text": Rag_func(prompt),  # 知识库查询结果
            "current_time": current_time,
            "instructions": "当用户要求发送邮件时，如果收件人是姓名而不是邮箱地址，自动使用send_email工具并传入姓名作为receiver参数，工具会自动查询联系人数据库获取邮箱地址"
        })

        # 显示助手回复
        st.chat_message("assistant").write(res["messages"][-1].content)
        # 保存到消息历史
        st.session_state.list_msg.append({"role": "assistant", "content": res["messages"][-1].content})