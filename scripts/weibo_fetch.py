#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用微博抓取（m.weibo.cn API，绕过432反爬）
用法: python3 weibo_fetch.py <UID> [天数] [--cookie 文件路径]
示例: python3 weibo_fetch.py 1979899604 2
输出: 最近N天微博（POST内容），并保存markdown
"""
import json, urllib.request, datetime, os, re, sys, argparse

MONTH_MAP = {"Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04", "May": "05", "Jun": "06",
             "Jul": "07", "Aug": "08", "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"}


def load_cookie(path):
    if path and os.path.exists(path):
        return open(path).read().strip()
    # 默认尝试当前目录或脚本目录
    for p in ['weibo_cookie.txt', os.path.join(os.path.dirname(__file__), 'weibo_cookie.txt')]:
        if os.path.exists(p):
            return open(p).read().strip()
    return ''


def fetch_posts(uid, cookie, page=1):
    url = f"https://m.weibo.cn/api/container/getIndex?containerid=107603{uid}&page_type=profile&page={page}"
    headers = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15",
        "Referer": "https://m.weibo.cn/",   # 432反爬的关键：必须带Referer
        "X-Requested-With": "XMLHttpRequest",
        "Cookie": cookie,
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def clean_text(html_text):
    text = re.sub(r"<[^>]+>", "", html_text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", text).strip()


def main():
    parser = argparse.ArgumentParser(description='抓取微博用户最近内容')
    parser.add_argument('uid', help='微博用户UID（主页URL的数字）')
    parser.add_argument('days', nargs='?', default=2, type=int, help='抓取最近N天（默认2）')
    parser.add_argument('--cookie', help='Cookie文件路径（默认读weibo_cookie.txt）')
    args = parser.parse_args()

    cookie = load_cookie(args.cookie)
    if not cookie:
        print("[ERROR] 无Cookie，先运行 extract_chrome_cookies.py weibo 生成")
        sys.exit(1)

    data = fetch_posts(args.uid, cookie)
    if data.get("ok") != 1:
        print(f"[ERROR] API异常: {data.get('msg', '')} (可能是Cookie过期，重新提取)")
        sys.exit(1)

    today = datetime.date.today()
    dates = {today.day: today.month}
    for i in range(1, max(args.days, 1)):
        d = today - datetime.timedelta(days=i)
        dates[d.day] = d.month

    posts = []
    for c in data.get("data", {}).get("cards", []):
        if c.get("card_type") == 9 and c.get("mblog"):
            mb = c["mblog"]
            created = mb.get("created_at", "")
            m = re.search(r"([A-Z][a-z]{2}) (\d{2})", created)
            if m and int(MONTH_MAP.get(m.group(1), "0")) == dates.get(int(m.group(2))) :
                posts.append({"created": created, "text": clean_text(mb.get("text", ""))})

    if not posts:
        print("[SILENT] 最近无新微博")
        return
    for p in posts:
        print(f"[POST] {p['created']} | {p['text'][:200]}")
    print(f"\n共 {len(posts)} 条")


if __name__ == '__main__':
    main()
