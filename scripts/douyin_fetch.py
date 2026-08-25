#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用抖音视频抓取+转写（aweme API，绕过a_bogus签名）
用法: python3 douyin_fetch.py <SEC_UID> [天数] [--cookie 文件路径]
示例: python3 douyin_fetch.py MS4wLjABAAAATFOfgNLMWfcb2ksAxYwnH5BGj2rFHDPy4_hY7tfv5XbU6HyO6_odF-xa5X_a9NVD 2
输出: 最近N天视频列表，下载最新视频并转写
关键: Cookie必须用字符串格式Header（Netscape文件格式会返回0B）
"""
import json, subprocess, os, sys, re, datetime, argparse

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"


def load_cookie(path):
    if path and os.path.exists(path):
        return open(path).read().strip()
    for p in ['douyin_cookie.txt', os.path.join(os.path.dirname(__file__), 'douyin_cookie.txt')]:
        if os.path.exists(p):
            return open(p).read().strip()
    return ''


def api_get(url, cookie, referer):
    r = subprocess.run(['curl', '-s', '--max-time', '25', '-A', UA,
                        '-H', f'Cookie: {cookie}',
                        '-H', f'Referer: {referer}', url],
                       capture_output=True, text=True, timeout=30)
    return r.stdout


def fetch_videos(sec_uid, cookie, days=2):
    url = (f"https://www.douyin.com/aweme/v1/web/aweme/post/?sec_user_id={sec_uid}"
           f"&count=30&max_cursor=0&aid=6383&device_platform=webapp")
    out = api_get(url, cookie, f"https://www.douyin.com/user/{sec_uid}")
    if not out:
        print("[ERROR] API空响应（Cookie可能过期或格式错误）")
        return []
    try:
        d = json.loads(out)
    except Exception:
        print("[ERROR] API解析失败")
        return []
    cutoff = (datetime.datetime.now() - datetime.timedelta(days=days)).timestamp()
    videos = []
    for a in d.get('aweme_list', []):
        if a.get('create_time', 0) >= cutoff:
            videos.append({'id': a.get('aweme_id'), 'title': a.get('desc', '')[:60],
                           'time': a.get('create_time', 0),
                           'duration': a.get('video', {}).get('duration', 0) // 1000})
    videos.sort(key=lambda x: -x['time'])
    return videos


def download_video(video_id, cookie, out_dir):
    url = (f"https://www.douyin.com/aweme/v1/web/aweme/detail/?aweme_id={video_id}"
           f"&aid=6383&device_platform=webapp&version_code=170400&version_name=17.4.0")
    out = api_get(url, cookie, f"https://www.douyin.com/video/{video_id}")
    try:
        d = json.loads(out)
        play = d.get('aweme_detail', {}).get('video', {}).get('play_addr', {}).get('url_list', [])
        if not play:
            return None
        play_url = play[0].replace('\\u0026', '&')
    except Exception:
        return None
    vf = os.path.join(out_dir, f"{video_id}.mp4")
    subprocess.run(['curl', '-s', '-L', '--max-time', '180', '-A', UA,
                    '-H', f'Referer: https://www.douyin.com/video/{video_id}',
                    play_url, '-o', vf], capture_output=True, text=True, timeout=200)
    return vf if os.path.exists(vf) and os.path.getsize(vf) > 1000000 else None


def transcribe(video_path, video_id, out_dir):
    af = os.path.join(out_dir, f"{video_id}.wav")
    subprocess.run(['ffmpeg', '-y', '-i', video_path, '-vn', '-acodec', 'pcm_s16le',
                    '-ar', '16000', '-ac', '1', af], capture_output=True, text=True, timeout=120)
    if not os.path.exists(af) or os.path.getsize(af) < 50000:
        print(f"[{video_id}] 音频提取失败（AAC音轨可能损坏）")
        return ''
    from faster_whisper import WhisperModel
    model = WhisperModel('small', device='cpu', compute_type='int8')
    segments, _ = model.transcribe(af, language='zh', beam_size=5)
    return ''.join(s.text for s in segments)


def main():
    parser = argparse.ArgumentParser(description='抓取抖音博主最新视频并转写')
    parser.add_argument('sec_uid', help='抖音用户SEC_UID（主页URL douyin.com/user/后面的串）')
    parser.add_argument('days', nargs='?', default=2, type=int, help='抓取最近N天（默认2）')
    parser.add_argument('--cookie', help='Cookie文件路径（默认读douyin_cookie.txt）')
    parser.add_argument('--out', default='./douyin_data', help='输出目录')
    args = parser.parse_args()

    cookie = load_cookie(args.cookie)
    if not cookie:
        print("[ERROR] 无Cookie，先运行 extract_chrome_cookies.py douyin 生成")
        sys.exit(1)
    os.makedirs(args.out, exist_ok=True)

    videos = fetch_videos(args.sec_uid, cookie, args.days)
    print(f"最近{args.days}天视频 {len(videos)}条")
    for v in videos:
        print(f"  {v['id']} | {datetime.datetime.fromtimestamp(v['time']).strftime('%m-%d %H:%M')} | {v['title']} | {v['duration']}s")

    for v in videos:
        print(f"下载转写: {v['title']}")
        vf = download_video(v['id'], cookie, args.out)
        if not vf:
            continue
        text = transcribe(vf, v['id'], args.out)
        if text:
            print(f"  [转写] {text[:200]}...")


if __name__ == '__main__':
    main()
