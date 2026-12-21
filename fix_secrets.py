import os

with open('tool.py', 'r', encoding='utf-8') as f:
    content = f.read()

if 'import os' not in content:
    content = 'import os\n' + content

old_tavily = 'tavily_api_key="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",'
new_tavily = 'tavily_api_key=os.environ.get("TAVILY_API_KEY", ""),'
content = content.replace(old_tavily, new_tavily)

old_email = '''EMAIL_CONFIG = {
    "smtp_server": "smtp.qq.com",
    "smtp_port": 465,
    "sender_email": "974853127@qq.com",
    "sender_password": "ykdcpllufhfnbbbe",
}'''

new_email = '''EMAIL_CONFIG = {
    "smtp_server": "smtp.qq.com",
    "smtp_port": 465,
    "sender_email": os.environ.get("EMAIL_SENDER", ""),
    "sender_password": os.environ.get("EMAIL_PASSWORD", ""),
}'''

content = content.replace(old_email, new_email)

with open('tool.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("tool.py 修复完成！")