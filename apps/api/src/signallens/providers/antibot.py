# SPDX-License-Identifier: AGPL-3.0-only
# Ported verbatim (TypeScript → Python) from BraaMohammed/bricks,
# api/bricks-api/app/api/reader/route.ts (isCaptchaOrChallenge, FETCH_USER_AGENTS)。
# bricks is AGPL-3.0-only；完整条款见 LICENSES/AGPL-3.0.txt。
"""反爬细节：验证码挑战特征检测与真实浏览器 UA/Sec-CH-UA 表。"""
from __future__ import annotations

CAPTCHA_CHALLENGE_MARKERS = [
    "__cf$cv$params",
    "cf-browser-verification",
    "cf-challenge-form",
    "geo.captcha-delivery.com",  # Datadome
    "datadome",
    "px-captcha",
    "checking if the site connection is secure",
    "please verify you are a human",
]


def is_captcha_or_challenge(html: str, text_content: str = "") -> bool:
    """对应 bricks isCaptchaOrChallenge(html, textContent)。"""
    lower_html = html.lower()
    lower_text = text_content.lower()
    for marker in CAPTCHA_CHALLENGE_MARKERS:
        if marker in lower_html or marker in lower_text:
            return True
    return False


# 对应 bricks FETCH_USER_AGENTS（轮换真实浏览器 UA 并补齐 Sec-CH-UA/Sec-Fetch-*）
BROWSER_PROFILES = [
    {
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "sec_ch_ua": "'Chromium';v='124', 'Google Chrome';v='124', 'Not-A.Brand';v='99'",
        "sec_ch_ua_platform": "'Windows'",
    },
    {
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "sec_ch_ua": "'Chromium';v='122', 'Google Chrome';v='122', 'Not-A.Brand';v='24'",
        "sec_ch_ua_platform": "'Windows'",
    },
    {
        "ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "sec_ch_ua": "'Chromium';v='124', 'Google Chrome';v='124', 'Not-A.Brand';v='99'",
        "sec_ch_ua_platform": "'macOS'",
    },
    {
        "ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
        "sec_ch_ua": "'Safari';v='17'",
        "sec_ch_ua_platform": "'macOS'",
    },
]
