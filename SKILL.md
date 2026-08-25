---
name: weibo-douyin-scraper
description: 触发词：微博、抖音。微博/抖音内容抓取：反爬绕过、Cookie解密、视频下载转写。
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [微博, 抖音, 爬虫, cookie, 反爬]
    related_skills: [garmin-health-analysis]
---

# 微博+抖音抓取 Skill

## When to Use

用户提到"抓微博/抓抖音/下载抖音视频/微博内容/抖音博主视频/早报数据/抓取"时使用。支持：
- 微博用户内容抓取（绕过432反爬）
- 抖音用户视频列表+下载（绕过a_bogus签名）
- Chrome Cookie自动解密（macOS）
- 视频本地转写（faster-whisper）

## 环境要求

- macOS（Chrome Cookie解密）
- Python 3.9+，pycryptodome，faster-whisper，ffmpeg
- Chrome浏览器，目标平台已登录

## 一、Chrome Cookie提取（核心前置，全平台通用）

macOS Chrome v10加密格式（关键发现）：
- `encrypted_value = b'v10' + nonce(16字节) + AES-CBC密文`
- **nonce就是每个cookie自带的IV**——用固定IV(b' '*16)解密会产生16字节乱码前缀，值被污染
- 加密key = PBKDF2(Safe Storage密码, salt=b'saltysalt', dkLen=16, iterations=1003)
- Safe Storage密码**动态获取**（不要硬编码）：
  `security find-generic-password -w -s "Chrome Safe Storage"`
- 数据库：`~/Library/Application Support/Google/Chrome/Default/Cookies`（SQLite，mode=ro打开）

脚本：`scripts/extract_chrome_cookies.py <域名关键词>` 输出Cookie字符串

## 二、微博抓取（m.weibo.cn API）

- 列表API：`https://m.weibo.cn/api/container/getIndex?containerid=107603{UID}&page_type=profile&page=1`
- **必须带的Header**：Cookie（.weibo.cn域）+ `Referer: https://m.weibo.cn/` + `X-Requested-With: XMLHttpRequest`
- 失败特征：HTTP 432 = 反爬，换有效Cookie；**Referer是432的关键，漏了就432**
- UID从用户主页URL获取：`https://weibo.com/u/{UID}`
- Cookie需要的核心字段：SUB/SUBP/SCF/SSOLoginState/ALF/WBPSESS（.weibo.cn域）

脚本：`scripts/weibo_fetch.py <UID> [天数]` 输出最近N天微博

## 三、抖音抓取（aweme API）

- 视频列表：`https://www.douyin.com/aweme/v1/web/aweme/post/?sec_user_id={SEC_UID}&count=30&max_cursor=0&aid=6383&device_platform=webapp`
- **Cookie必须用字符串格式作为Header**：`curl -H "Cookie: name=val; name2=val2"`——用Netscape格式文件（-b）返回HTTP 200但0字节！
- 视频详情：`https://www.douyin.com/aweme/v1/web/aweme/detail/?aweme_id={id}` 拿 play_addr.url_list[0]
- 下载：`curl -L -H "Referer: https://www.douyin.com/video/{id}"` play_url
- SEC_UID从用户主页URL获取：`https://www.douyin.com/user/{SEC_UID}`
- 失败特征：0字节响应=签名/cookie问题；shark_fail=风控

脚本：`scripts/douyin_fetch.py <SEC_UID> [天数]` 下载并转写最新视频

## 四、视频转写

```bash
ffmpeg -y -i input.mp4 -vn -acodec pcm_s16le -ar 16000 -ac 1 out.wav
```
```python
from faster_whisper import WhisperModel
model = WhisperModel('small', device='cpu', compute_type='int8')
segments, _ = model.transcribe('out.wav', language='zh', beam_size=5)
text = ''.join(s.text for s in segments)
```

## 五、坑汇总（全部实测）

1. 微博API 432：先查Referer，再查Cookie有效性
2. 抖音API 0B：Cookie格式必须是字符串Header，不是Netscape文件
3. Chrome cookie解密：nonce=enc[3:19]，用cookie自带nonce做IV；固定IV会污染值
4. Chrome Safe Storage密码：用security命令动态获取，不硬编码
5. 抖音部分视频AAC音轨损坏：ffmpeg提取的wav<50KB=损坏，跳过该视频
6. 微博时间过滤：created_at是"Aug 25"格式，解析月份英文缩写；早报场景抓最近2天
7. 抖音Cookie有有效期（sessionid约2个月），过期后需重新登录网页版+重新提取
8. 转写结果有错别字（whisper），理解原意后口语化转述
9. 抖音video页面HTML是JS渲染壳，curl拿不到内容；API才有数据
10. 抖音detail/post API请求头必须带Referer（douyin.com/user/{sec_uid}或/video/{id}）
11. **环境特例（2026-08实测）**：个别Chrome版本/状态下，新提取的cookie值带16字节乱码前缀（即使nonce正确），抖音API会返回400/0B。兜底方案：保留一份验证有效的cookie字符串文件（用成功调API的那次提取），脚本优先读它；失效时提示用户重新登录网页版
12. 抖音API对cookie完整性敏感：一个cookie值污染就整体失败；微博API相对宽松（extract_value提取最长合法段即可用）

## 验证

- 微博：返回JSON ok=1，cards含mblog
- 抖音：返回JSON aweme_list非空，含aweme_id/desc/create_time
- Cookie解密：关键cookie值无乱码前缀（如微博SUB以_2A开头，抖音ttwid以1|开头）
