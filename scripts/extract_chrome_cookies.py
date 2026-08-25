#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用Chrome Cookie提取（macOS）
用法: python3 extract_chrome_cookies.py <域名关键词> [--file 输出文件]
示例: python3 extract_chrome_cookies.py douyin
      python3 extract_chrome_cookies.py weibo
输出: Cookie字符串（可直接作为HTTP Header）
关键: v10格式的nonce是每个cookie自带的IV（enc[3:19]），用固定IV会污染值
"""
import sqlite3, os, sys, subprocess, argparse
from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2


def get_safe_storage_password():
    """动态获取Chrome Safe Storage密码（不硬编码）"""
    r = subprocess.run(['security', 'find-generic-password', '-w', '-s', 'Chrome Safe Storage'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError('无法获取Chrome Safe Storage密码，请确认Chrome已运行过')
    return r.stdout.strip()


def extract_cookies(domain_keyword):
    password = get_safe_storage_password()
    key = PBKDF2(password, b"saltysalt", dkLen=16, count=1003)
    db = os.path.expanduser("~/Library/Application Support/Google/Chrome/Default/Cookies")
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT host_key, name, encrypted_value FROM cookies "
        "WHERE host_key LIKE ? ORDER BY host_key", (f'%{domain_keyword}%',)
    ).fetchall()
    cookies, seen = [], set()
    for host, name, enc in rows:
        if not enc or name in seen:
            continue
        try:
            raw = enc
            if raw[:3] == b"v10":
                nonce = raw[3:19]  # 每个cookie自带的16字节IV
                ct = raw[19:]
            else:
                nonce = b" " * 16
                ct = raw
            c = AES.new(key, AES.MODE_CBC, IV=nonce)
            val = c.decrypt(ct)
            pad = val[-1]
            if 0 < pad <= 16:
                val = val[:-pad]
            s = val.decode("utf-8", errors="replace").strip()
            if s:
                cookies.append((name, s))
                seen.add(name)
        except Exception:
            continue
    conn.close()
    return "; ".join(f"{n}={v}" for n, v in cookies)


def main():
    parser = argparse.ArgumentParser(description='提取Chrome Cookie为字符串')
    parser.add_argument('domain', help='域名关键词，如 douyin / weibo / baidu')
    parser.add_argument('--file', help='输出到文件（可选）')
    args = parser.parse_args()
    cookie_str = extract_cookies(args.domain)
    if not cookie_str:
        print(f"[ERROR] 未找到 {args.domain} 的Cookie，请先在Chrome登录该网站")
        sys.exit(1)
    print(f"提取到 {len(cookie_str)} 字符Cookie")
    if args.file:
        with open(args.file, 'w') as f:
            f.write(cookie_str)
        print(f"已保存到 {args.file}")
    else:
        print(cookie_str)


if __name__ == '__main__':
    main()
