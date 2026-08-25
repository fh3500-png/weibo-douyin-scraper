# 微博+抖音抓取工具 (weibo-douyin-scraper)

一站式抓取微博内容和抖音视频：自动解密 Chrome Cookie 绕过反爬，抖音视频自动下载 + 本地语音转写（免费，不花 API 钱）。

> 实测踩坑总结，全部绕过方案都经过真实验证（2026-08）。

## 解决什么问题

| 痛点 | 常规方案 | 本工具 |
|---|---|---|
| 微博 API 返回 432 | 手动复制 Cookie | 自动从 Chrome 解密 |
| 抖音 API 返回 0B/400（a_bogus 签名） | 逆向 JS 签名 | Cookie 字符串格式 Header 绕过 |
| 抖音视频转文字 | SiliconFlow/OpenAI API（花钱） | 本地 faster-whisper（免费） |

## 功能

- 🍵 **微博抓取**：用户微博列表（最近 N 天），绕过 432 反爬
- 🎬 **抖音抓取**：用户视频列表 + 最新视频下载
- 🗝️ **Chrome Cookie 自动解密**（macOS）：Keychain 动态取密码，v10 格式 nonce 解密
- 📝 **视频本地转写**：ffmpeg 提音频 + faster-whisper，中文识别，全程免费
- 🧩 **通用参数化**：任意博主 UID/SEC_UID 即用，无个人账号信息

## 环境要求

- macOS（Chrome Cookie 解密依赖 Keychain）
- Python 3.9+
- Chrome 浏览器（目标网站需已登录）

## 安装

```bash
# 1. 克隆
git clone https://github.com/fh3500-png/weibo-douyin-scraper.git
cd weibo-douyin-scraper

# 2. 安装依赖
pip3 install pycryptodome faster-whisper
# ffmpeg（如未安装）: brew install ffmpeg
```

## 快速开始

### 第 1 步：登录 + 提取 Cookie（一次登录管 1-2 个月）

用 Chrome 登录目标网站（weibo.com / douyin.com），然后：

```bash
# 提取微博 Cookie（保存到 weibo_cookie.txt）
python3 scripts/extract_chrome_cookies.py weibo --file weibo_cookie.txt

# 提取抖音 Cookie（保存到 douyin_cookie.txt）
python3 scripts/extract_chrome_cookies.py douyin --file douyin_cookie.txt
```

### 第 2 步：抓微博内容

```bash
# 抓取 UID=1979899604 的用户最近 2 天微博
python3 scripts/weibo_fetch.py 1979899604 2 --cookie weibo_cookie.txt
```

UID 获取：打开用户主页 `https://weibo.com/u/{UID}`，地址栏数字即是。

### 第 3 步：抓抖音视频（自动下载+转写）

```bash
# 抓取 SEC_UID 用户最近 2 天视频，下载并转写
python3 scripts/douyin_fetch.py "MS4wLjABAAAAxxxxxxxx" 2 --cookie douyin_cookie.txt --out ./douyin_data
```

SEC_UID 获取：打开用户主页 `https://www.douyin.com/user/{SEC_UID}`，地址栏 `/user/` 后的串即是。

## 输出示例

```bash
$ python3 scripts/weibo_fetch.py 1979899604 2
[POST] Tue Aug 25 14:15:22 +0800 2026 | 零售业板块8月份一直在40日线上横盘...
[POST] Tue Aug 25 14:09:06 +0800 2026 | 看保险板块，今天下跌缩量，macd即将金叉...
共 10 条

$ python3 scripts/douyin_fetch.py "MS4wLjABAAAA..." 1
最近1天视频 2条
  7677893951969331162 | 08-25 17:09 | 有色金属？很火，真正哪些是有需求的？ | 213s
  7677593193865058226 | 08-24 21:42 | 电子布换材料哪些影响 | 259s
下载转写: 有色金属？很火，真正哪些是有需求的？
  [转写] 講一些有色金屬啊 最近為什麼這麼火 有色金属呢顧名言之...
```

## 常见问题（全部实测）

1. **微博返回 432** → Cookie 过期了，重新执行第 1 步
2. **抖音返回 0B / HTTP 200 空响应** → Cookie 必须是**字符串格式**Header（脚本已处理），且 Cookie 值要完整；重新提取
3. **Chrome Cookie 解密出乱码** → v10 格式的 nonce（enc[3:19]）是每个 cookie 自带的 IV，**不能**用固定 IV；脚本已正确实现
4. **抖音部分视频转写为空** → 该视频 AAC 音轨损坏（源文件问题），跳过即可
5. **转写有错别字** → faster-whisper small 模型的中文识别局限，理解大意即可

## 原理简述（反爬绕过）

### 微博 432
m.weibo.cn API 需要登录 Cookie + **Referer: https://m.weibo.cn/**。漏 Referer 必 432。

### 抖音 a_bogus 签名
抖音 web API 需要前端 JS 生成的 a_bogus 签名。绕过方法：携带完整 Cookie 字符串（含 ttwid/sessionid/x_tt_token 等）+ 正确 Referer，直接调 aweme API 可返回数据（实测有效，2026-08）。

### Chrome Cookie 解密（macOS）
- 加密 key = PBKDF2(Keychain 的 "Chrome Safe Storage" 密码, salt=b'saltysalt', dkLen=16, iterations=1003)
- `encrypted_value = b'v10' + nonce(16B) + AES-128-CBC(明文)`，nonce 即 IV
- 密码动态获取：`security find-generic-password -w -s "Chrome Safe Storage"`

## 配合 Hermes Agent 使用（可选）

本项目可作为 Hermes Agent 的 skill 直接使用（触发词：微博、抖音）。将整个目录放入 `~/.hermes/skills/web-scraping/weibo-douyin-scraper/` 即可。

## License

MIT
