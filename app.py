# app.py
from dotenv import load_dotenv
import os
load_dotenv()

from openai import OpenAI

from flask import Flask, render_template, request, send_file, jsonify
from io import BytesIO


from speech.asr import transcribe_audio
from speech.tts import synthesize_speech
from nlp.parser import parse_schedule
from playwright_agent.calendar_agent import CalendarAgent

from dotenv import load_dotenv
load_dotenv()


app = Flask(__name__)

# 初始化 Playwright agent（后面会实现）
calendar_agent = CalendarAgent(
    chrome_profile=r"C:\Users\Administrator\AppData\Local\Google\Chrome\User Data\CalendarProfile"
)


# openAI判断输入的语句是否正确的日程安排内容
client = OpenAI()
def is_valid_title(text):
    """
    用 GPT 判断 title 是否是正常的事件标题（中文或英文）。
    """
    prompt = f"""
你是一个日程助手，需要判断用户的输入是否是一个正常的日程标题。
如果内容像："游泳"、"开会"、"读书"、"洗车"、"meeting"、"call mom" → 认为有效。

如果内容像："嗯"、"啊"、"噪音"、"随便"、"哈哈哈"、"Ja"、"笹原"（人名）、"随机无意义词语" → 认为无效。

用户输入: 「{text}」

请只回答：valid 或 invalid
"""

    try:
        res = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        answer = res.choices[0].message["content"].strip().lower()
        return answer == "valid"
    except:
        return False

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/init_calendar")
def init_calendar():
    # 新版不需要 ensure_logged_in
    return jsonify({"status": "ok", "msg": "CalendarAgent is ready"})



@app.route("/speech", methods=["POST"])
def speech():

    # 1. 获取上传的音频数据
    file = request.files.get("audio")
    if file is None or file.filename == "":
        reply = "我没有听清楚，请再说一次。"
        synthesize_speech(reply)
        return send_file("static/tts_output.mp3", mimetype="audio/mpeg")

    # 2. 保存成临时文件供 ASR 使用
    temp_path = "tmp_audio.webm"
    file.save(temp_path)

    # 3. 调用语音识别
    text = transcribe_audio(temp_path)
    print("识别结果：", text)

    if not text.strip() or len(text.strip()) <= 2:
        reply = "我没有听清楚，请再说一遍。"
        synthesize_speech(reply)
        return send_file("static/tts_output.mp3", mimetype="audio/mpeg")

    # 4. 解析自然语言时间


    schedule = parse_schedule(text)
    if not schedule:
        synthesize_speech("抱歉，我没有听清楚，请再说一遍。")
        return send_file("static/tts_output.mp3", mimetype="audio/mpeg")

    title = schedule["title"].strip()

    # ⭐ 用 GPT 判断是否合法
    if not is_valid_title(title):
        reply = "我没有听清楚，请再说一遍。"
        synthesize_speech(reply)
        return send_file("static/tts_output.mp3", mimetype="audio/mpeg")

    print("解析结果：", schedule)

    # 5. 调用 CalendarAgent 创建事件 / 检查冲突
    result = calendar_agent.create_event(
        title=schedule["title"],
        date=schedule["date"],
        start_time=schedule["start_time"],
        end_time=schedule["end_time"],
    )

    # 3. 如果冲突 → 返回语音
    if result["status"] == "conflict":
        reply = result["message"]
        synthesize_speech(reply)
        return send_file("static/tts_output.mp3", mimetype="audio/mpeg")

    # 4. 创建成功 → 返回语音
    reply = (
        f"好的，已经帮你在 {schedule['date']} 的 "
        f"{schedule['start_time']} 到 {schedule['end_time']} "
        f"安排了：{schedule['title']}。"
    )
    synthesize_speech(reply)
    return send_file("static/tts_output.mp3", mimetype="audio/mpeg")


@app.route("/welcome_tts")
def welcome_tts():
    text = "您好，我是您的日程助手，您要记录什么日程？"
    synthesize_speech(text, "static/welcome.mp3")
    return send_file("static/welcome.mp3", mimetype="audio/mpeg")



if __name__ == "__main__":
    # debug 阶段可以开 debug，后面面试时可以关掉
    app.run(debug=True, threaded=False)

