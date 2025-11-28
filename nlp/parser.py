import os
import json
from datetime import datetime
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def parse_schedule(text: str):
    """
    调用 GPT 自动解析自然语言日程。
    返回：
    {
        "date": "YYYY-MM-DD",
        "start_time": "HH:MM",
        "end_time": "HH:MM",
        "title": "string"
    }
    """

    now_str = datetime.now().strftime("%Y-%m-%d")

    prompt = f"""
你是一个专业的中文日程解析助手。请把用户的自然语言描述解析为结构化日程。

当前日期为：{now_str}

用户输入："{text}"

任务要求：
1. **必须输出 JSON 格式**，禁止任何解释和附加文本。
2. 如果用户提到“明天”“后天”“下周一”“本周五”等，请自动换算成具体日期。
3. 时间必须格式化为 24 小时制，如：09:00、14:30。
4. 如果用户说“开一个小时”，请自动计算结束时间。
5. “标题”应保留用户事件内容，去掉时间与日期部分。
6. 日期格式：YYYY-MM-DD
7. 时间格式：HH:MM

输出 JSON 格式如下：
{{
    "date": "YYYY-MM-DD",
    "start_time": "HH:MM",
    "end_time": "HH:MM",
    "title": "string"
}}
"""

    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",  # 轻量模型，效果好且成本低
            messages=[
                {"role": "system", "content": "你是一个专业的时间与日程解析系统。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0
        )

        data = resp.choices[0].message.content.strip()

        # JSON 清洗
        data = data.replace("```json", "").replace("```", "")
        return json.loads(data)

    except Exception as e:
        print("NLP 解析失败：", e)
        return None
