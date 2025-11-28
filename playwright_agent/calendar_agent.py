from playwright.sync_api import sync_playwright
from datetime import datetime
import re

def extract_time_range(text):
    """
    从 Google Calendar 事件文本中提取时间范围（分钟）
    支持格式:
    - 上午10点 - 上午11点
    - 上午10点 - 11点（自动补全上午）
    - 下午3点 - 5点（自动补全下午）
    """

    # 取事件文本中的“时间行”，通常在第三行
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if len(lines) < 2:
        return None

    time_line = lines[-1]  # 通常最后一行是“上午10点 - 11点”
    # print("🕒 时间行:", time_line)

    # 正则提取
    pattern = r"(上午|下午)?(\d{1,2})点\s*-\s*(上午|下午)?(\d{1,2})点"
    m = re.search(pattern, time_line)
    if not m:
        return None

    ampm1, h1, ampm2, h2 = m.groups()

    # 默认补充上午/下午
    if ampm1 is None and "下午" in time_line:
        ampm1 = "下午"
    if ampm1 is None:
        ampm1 = "上午"

    if ampm2 is None:
        ampm2 = ampm1  # 默认为同一时间段（上午→上午 / 下午→下午）

    # 转分钟
    def to_minutes(ap, h):
        h = int(h)
        if ap == "下午" and h < 12:
            h += 12
        if ap == "上午" and h == 12:
            h = 0
        return h * 60

    start = to_minutes(ampm1, h1)
    end = to_minutes(ampm2, h2)

    return start, end


def time_conflict(new_start, new_end, event_start, event_end):
    # 区间是否重叠
    return not (new_end <= event_start or new_start >= event_end)

class CalendarAgent:
    def __init__(self, chrome_profile):
        self.chrome_profile = chrome_profile
        self.browser_context = None
        self.page = None
        self.pw = None

    # ---------------------------------------------------------
    # 确保启动浏览器（只启动一次）
    # ---------------------------------------------------------
    def ensure_browser(self):
        if self.browser_context:  
            return

        print("🚀 启动 Chrome（持久化登录 + 反自动化配置）...")

        self.pw = sync_playwright().start()
        self.browser_context = self.pw.chromium.launch_persistent_context(
            user_data_dir=self.chrome_profile,
            headless=False,
            channel="chrome",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-infobars",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-popup-blocking",
                "--disable-features=IsolateOrigins,site-per-process",
            ]
        )

        self.page = (
            self.browser_context.pages[0]
            if self.browser_context.pages
            else self.browser_context.new_page()
        )

        # 注入反检测 JS
        self.page.add_init_script("""Object.defineProperty(navigator,'webdriver',{get:()=>undefined})""")

        print("✅ Chrome 已启动")

    # ---------------------------------------------------------
    # 将 "10:00" 转分钟数
    # ---------------------------------------------------------
    def _to_minutes(self, t: str) -> int:
        h, m = map(int, t.split(":"))
        return h * 60 + m
    def _parse_time_with_period(self, raw: str) -> str:
        """
        把 '上午10:00' / '下午3:00' 转为 '10:00' / '15:00'
        """
        raw = raw.strip()

        if raw.startswith("上午"):
            t = raw.replace("上午", "")
            h, m = map(int, t.split(":"))
            if h == 12:  # 上午12点 = 00
                h = 0
            return f"{h:02d}:{m:02d}"

        if raw.startswith("下午"):
            t = raw.replace("下午", "")
            h, m = map(int, t.split(":"))
            if h != 12:
                h += 12   # 下午1-11点 +12
            return f"{h:02d}:{m:02d}"

        # fallback（没有上午下午的情况）
        return raw

    def _to_cn_date_label(self, date_str: str) -> str:
        """
        把 '2025-11-28' 转成 Google 小日历 aria-label 里的形式：'2025年11月28日'
        注意：月份和日期不要前导 0
        """
        y, m, d = date_str.split("-")
        return f"{int(y)}年{int(m)}月{int(d)}日"



    def has_conflict(self, date, start_time, end_time):
        """检查给定日期 + 时间段是否与已有日程冲突（只看时间，不看标题）"""
        self.ensure_browser()

        print("🔍 正在检查是否有时间冲突...")
        print(f"👉 目标时间：{date} {start_time} ~ {end_time}")

        # 1. 跳到目标日期的「日视图」
        date_for_url = date.replace("-", "/")
        day_url = f"https://calendar.google.com/calendar/u/0/r/day/{date_for_url}"
        print(f"📅 将页面跳转到: {day_url}")

        self.page.goto(day_url)
        self.page.wait_for_load_state("domcontentloaded")
        self.page.wait_for_timeout(1800)

        # 2. 获取当天所有事件（按钮型事件块）
        events = self.page.query_selector_all("div[role='button'][jsaction]")
        print(f"🧩 检测到当天事件数量: {len(events)}")

        new_start = self._to_minutes(start_time)
        new_end = self._to_minutes(end_time)
        print(f"⏱ 新事件时间段（分钟）: {new_start} ~ {new_end}")

        # ---------- 下面这一整段是你要重点替换的 for 循环 ----------
        for idx, ev in enumerate(events):
            text = ev.inner_text().strip()
            if not text:
                continue

            print("📄 事件文本:")
            print(text)

            # 通常最后一行是 “上午10点 - 上午11点” 这种
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            time_line = lines[-1]
            print("🕒 时间行:", time_line)

            # 兼容 “上午10点 - 上午11点”、“上午10点 - 11点”、“10:00 – 11:00” 等写法
            pattern = r"(上午|下午)?\s*(\d{1,2})(?:[:：点](\d{1,2}))?\s*[-–~－]\s*(上午|下午)?\s*(\d{1,2})(?:[:：点](\d{1,2}))?"
            
            res = extract_time_range(text)
            if not res:
                print("⚠️ 无法从文本解析时间，跳过该事件")
                continue
            
            event_start, event_end = res
            print(f"事件绝对时间：{event_start} - {event_end} 分钟")

            if time_conflict(new_start, new_end, event_start, event_end):
                print("⚠️ 发生冲突！")
                return True            

        # 如果循环结束都没 return True，说明没有冲突
        print("✅ 没有检测到时间冲突")
        return False








    # ---------------------------------------------------------
    # 创建事件
    # ---------------------------------------------------------
    def create_event(self, title, date, start_time, end_time):

        self.ensure_browser()

        # 1）先做冲突检测
        if self.has_conflict(date, start_time, end_time):
            msg = f"您在 {date} 的 {start_time} 到 {end_time} 已有日程安排，请换一个时间。"
            print("⛔ 有冲突，取消创建")
            return {"status": "conflict", "message": msg}

        print("📅 打开事件创建页面...")
        self.page.goto("https://calendar.google.com/calendar/u/0/r/eventedit")
        self.page.wait_for_load_state("domcontentloaded")
        self.page.wait_for_timeout(1500)

        print("⏳ 找标题输入框...")
        title_input = self.page.wait_for_selector("input[aria-label='标题']", timeout=30000)
        title_input.fill(title)

        # 填日期（中文 UI 是 "开始日期"）
        print("📝 填写日期...")
        start_date_input = self.page.wait_for_selector("input[aria-label='开始日期']", timeout=30000)
        start_date_input.click()
        start_date_input.fill(date)
        self.page.keyboard.press("Enter")

        # 填时间
        print("📝 填写时间...")
        st_input = self.page.wait_for_selector("input[aria-label='开始时间']", timeout=30000)
        st_input.click()
        st_input.fill(start_time)

        et_input = self.page.wait_for_selector("input[aria-label='结束时间']", timeout=30000)
        et_input.click()
        et_input.fill(end_time)

        # 保存按钮（中文 UI）
        print("💾 点击保存...")
        save_btn = self.page.wait_for_selector("button:has-text('保存')", timeout=30000)
        save_btn.click()

        self.page.wait_for_timeout(1500)

        print("🎉 日程创建成功！")
        return {"status": "ok"}
