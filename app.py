"""短链接生成器 (Gradio app)

2026-12 重写 infer: 原依赖的 monojson.com/api/short-link 已失效,
改为由用户在界面下拉框中选择一个无需 API Key 的免费短链接服务。

供应商列表 (均免费、无需注册、无需 Key):
is.gd / v.gd (GET create.php?format=simple), tinyurl.com (GET api-create.php),
spoo.me (POST JSON), da.gd (GET s), clck.ru (GET --),
ulvis.net / chilp.it (GET, 部分机房 IP 可能被 Cloudflare 拦截)
"""

import os
import re
import json
import requests
import gradio as gr

EN_US = os.getenv("LANG") != "zh_CN.UTF-8"
HEADER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 Edg/132.0.0.0",
}
ZH2EN = {
    "输入长链接": "Input a long URL",
    "输出短链接": "Output short URL",
    "预览短链接": "Preview short URL",
    "将长链接转换为短的、易于共享的链接": "Convert long urls into short, easy-to-share links",
    "状态栏": "Status",
    "短链接生成": "URL Shortner",
    "短链接服务": "Shortener service",
}


def _L(zh_txt: str):
    return ZH2EN[zh_txt] if EN_US else zh_txt


def is_valid_url(url):
    # 定义 URL 的正则表达式
    pattern = re.compile(
        r"^(https?://)?"  # 协议（http 或 https，可选）
        r"([a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}"  # 域名
        r"(:\d+)?"  # 端口号（可选）
        r"(/[^ ]*)?$"  # 路径（可选）
    )
    # 使用正则表达式匹配 URL
    return bool(pattern.match(url))


def _shorten_get(api: str, params: dict):
    """GET 型接口: 成功返回纯文本短链接, 失败抛 ConnectionError。"""
    response = requests.get(api, params=params, headers=HEADER, timeout=15)
    if response.status_code != 200:
        raise ConnectionError("HTTP %s" % response.status_code)
    text = response.text.strip()
    if not text.startswith("http"):
        raise ConnectionError(text[:200])
    return text


def _shorten_isgd(long_url):
    return _shorten_get(
        "https://is.gd/create.php", {"format": "simple", "url": long_url}
    )


# def _shorten_vgd(long_url):
#     return _shorten_get(
#         "https://v.gd/create.php", {"format": "simple", "url": long_url}
#     )


def _shorten_tinyurl(long_url):
    return _shorten_get("https://tinyurl.com/api-create.php", {"url": long_url})


def _shorten_dagd(long_url):
    return _shorten_get("https://da.gd/s", {"url": long_url})


def _shorten_clckru(long_url):
    return _shorten_get("https://clck.ru/--", {"url": long_url})


# def _shorten_ulvis(long_url):
#     return _shorten_get("https://ulvis.net/api.php", {"url": long_url})


# def _shorten_chilp(long_url):
#     return _shorten_get("https://chilp.it/api.php", {"url": long_url})


def _shorten_spoome(long_url):
    """POST 型接口: spoo.me 免费, 无需 Key, 返回 JSON {"short_url": ...}。"""
    headers = dict(HEADER)
    headers["Accept"] = "application/json"
    response = requests.post(
        "https://spoo.me/", data={"url": long_url}, headers=headers, timeout=15
    )
    if response.status_code != 200:
        raise ConnectionError(
            "HTTP %s: %s" % (response.status_code, response.text[:200])
        )
    data = response.json()
    short = data.get("short_url")
    if not short:
        raise ConnectionError("响应异常: %s" % json.dumps(data)[:200])
    return short


# 免费短链接服务列表 (下拉框选项, 按所选供应商生成)
_PROVIDERS = [
    ("is.gd", _shorten_isgd),
    # ("v.gd", _shorten_vgd),
    ("tinyurl", _shorten_tinyurl),
    ("spoo.me", _shorten_spoome),
    ("da.gd", _shorten_dagd),
    ("clck.ru", _shorten_clckru),
    # ("ulvis", _shorten_ulvis),
    # ("chilp.it", _shorten_chilp),
]
_PROVIDER_DICT = dict(_PROVIDERS)


# outer func
def infer(longUrl: str, provider: str):
    status = "Success"
    shortUrl = preview = None
    try:
        if not longUrl or not is_valid_url(longUrl):
            raise ValueError("请输入有效的长链接")

        # 允许省略协议, 自动补全 https://
        if not re.match(r"^https?://", longUrl):
            longUrl = "https://" + longUrl

        # 按用户下拉框选择的供应商生成短链接
        shortener = _PROVIDER_DICT.get(provider)
        if not shortener:
            raise ValueError("未知的短链接服务: %s" % provider)

        shortUrl = shortener(longUrl)
        if not shortUrl or not is_valid_url(shortUrl):
            raise ConnectionError("%s 返回了无效短链接: %s" % (provider, shortUrl))

        if is_valid_url(shortUrl):
            preview = f"<{shortUrl}>"

    except Exception as e:
        status = f"{e}"

    return status, shortUrl, preview


def main():
    return gr.Interface(
        fn=infer,
        inputs=[
            gr.Textbox(
                label=_L("输入长链接"),
                placeholder=_L("将长链接转换为短的、易于共享的链接"),
            ),
            gr.Dropdown(
                label=_L("短链接服务"),
                choices=[name for name, _ in _PROVIDERS],
                value=_PROVIDERS[0][0],
            ),
        ],
        outputs=[
            gr.Textbox(label=_L("状态栏"), buttons=["copy"]),
            gr.Textbox(label=_L("输出短链接"), buttons=["copy"]),
            gr.Markdown(container=True),
        ],
        flagging_mode="never",
        examples=[
            ["https://www.bing.com", "is.gd"],
            ["https://www.baidu.com", "tinyurl"],
        ],
        cache_examples=False,
        title=_L("短链接生成"),
    )


if __name__ == "__main__":
    main().launch(css="#gradio-share-link-button-0 { display: none; }", ssr_mode=False)
