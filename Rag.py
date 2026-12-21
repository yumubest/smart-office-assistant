# ============================================================
# RAG 检索增强生成模块
# 功能：将本地知识库文件向量化存储，并根据用户提问检索相关内容
# 技术栈：LangChain + DashScope Embedding + 内存向量库
# ============================================================

import os
from langchain_text_splitters import RecursiveCharacterTextSplitter      # 文本分块器
from langchain_core.vectorstores import InMemoryVectorStore               # 内存向量数据库
from langchain_core.documents import Document                             # 文档数据结构
from langchain_community.embeddings import DashScopeEmbeddings            # 阿里通义 Embedding 模型

# ============================================================
# 全局变量：缓存向量库和 Embedding 模型
# 使用单例模式，确保只初始化一次，后续调用直接复用
# ============================================================
_vector_store = None   # 内存向量库对象，存储向量化后的知识片段
_embeddings = None     # Embedding 模型对象，用于文本向量化


def _init_vector_store():
    """
    初始化向量库（私有函数，只执行一次）
    
    工作流程：
    1. 读取 data/ 目录下所有 .txt 知识库文件
    2. 使用文本分块器将长文本切分为小块
    3. 调用 DashScope Embedding 将文本块转为向量
    4. 将向量存入内存向量库，供后续相似度检索使用
    """
    # 声明使用全局变量，以便在函数内修改
    global _vector_store, _embeddings

    # 单例检查：如果向量库已初始化，直接返回，避免重复加载
    if _vector_store is not None:
        return

    # Step 1: 初始化 Embedding 模型
    # 使用阿里 DashScope 的 text-embedding-v4 模型
    # 该模型负责将自然语言文本转换为高维向量（1024维），用于后续相似度计算
    _embeddings = DashScopeEmbeddings(model="text-embedding-v4")

    # Step 2: 读取知识库文件
    texts = []
    for filename in os.listdir("./data"):           # 遍历 data 目录下所有文件
        if filename.endswith(".txt"):               # 只处理 .txt 文本文件
            file_path = os.path.join("data", filename)
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()                  # 读取文件全部内容
                texts.append(content)               # 收集到文本列表中

    # Step 3: 文本分块
    # 为什么分块？
    #   - 单篇文档可能很长，超出模型单次处理限制
    #   - 分块后检索更精准，可以定位到具体段落
    # 参数说明：
    #   chunk_size=300   : 每个文本块最多包含 300 个字符
    #   chunk_overlap=50 : 相邻块之间重叠 50 个字符，防止上下文被切断
    #   length_function=len : 使用字符数作为长度计算标准
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=300,
        chunk_overlap=50,
        length_function=len
    )

    # 将所有长文本切分为文本块列表
    docs = []
    for text in texts:
        docs.extend(splitter.split_text(text))

    # Step 4: 构建内存向量库
    # InMemoryVectorStore 是 LangChain 提供的轻量级向量存储
    # 它会自动调用 _embeddings 模型将每个文本块转为向量
    # 后续检索时，通过计算向量间的余弦相似度找到最相关的文本块
    _vector_store = InMemoryVectorStore(embedding=_embeddings)
    _vector_store.add_texts(docs)


def Rag_func(question: str):
    """
    RAG 检索函数：根据用户提问从知识库中检索最相关的内容
    
    参数：
        question (str): 用户的自然语言提问
    
    返回：
        str: 检索到的最相关文本内容，用方括号包裹
    
    使用示例：
        >>> Rag_func("Excel怎么求和")
        "[Excel求和可以使用SUM函数，语法：=SUM(范围)]"
    """
    # 确保向量库已初始化（首次调用时触发初始化，后续调用直接复用）
    _init_vector_store()

    # 向量相似度检索
    # 原理：将 question 转为向量，与库中所有文本块计算余弦相似度
    # k=1 表示只返回最相关的 1 个文本块
    res = _vector_store.similarity_search(question, k=1)

    # 将检索结果拼接为字符串返回
    full_msg = "["
    for doc in res:
        full_msg += doc.page_content   # page_content 是文本块的原始内容
    full_msg += "]"
    return full_msg