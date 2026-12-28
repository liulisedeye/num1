# -*- coding: utf-8 -*-
"""
基于 Streamlit + pyecharts 的文章 URL 词频可视化分析系统
功能对应作业要求：
    1. 文本输入框输入文章 URL
    2. 请求 URL 抓取网页文本内容（正则去 HTML 标签与标点）
    3. jieba 分词并统计词频
    4. pyecharts 绘制词云
    5. st.sidebar 单选框筛选 9 种图表类型（>=7 种）
    6. 交互滑块过滤低频词
    7. 展示词频排名前 20 的词汇

运行：streamlit run app.py
"""

import os
import re
from collections import Counter

import jieba
import requests
import streamlit as st
from bs4 import BeautifulSoup
from pyecharts import options as opts
from pyecharts.commons.utils import JsCode
from pyecharts.charts import Bar, Funnel, Line, Pie, Radar, Scatter, WordCloud
from streamlit.components.v1 import html as components_html

st.set_page_config(page_title="文章 URL 词频可视化分析", page_icon="📊", layout="wide")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_URL = "https://www.chinanews.com.cn/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
# 常见虚词/停用词（可在侧边栏开关，默认开启让词云更有意义）
STOPWORDS = set(
    "的 了 在 是 和 与 及 也 都 就 而 对 为 中 上 下 有 这 那 个 们 被 把 让 给 从 到 "
    "以 并 于 或 一个 我们 你们 他们 其 之 将 等 更 多 大 小 年 月 日 号 时 说 要 会 "
    "可以 因为 所以 但是 如果 已经 还 又 再 很 最 其 中 自 由 于 并 且 而 且 通过 进行".split()
)
CHART_TYPES = [
    "词云图", "柱状图", "折线图", "饼图", "玫瑰图",
    "漏斗图", "雷达图", "散点图", "横向条形图",
]
CDN_ECHARTS = "https://assets.pyecharts.org/assets/v6/echarts.min.js"
CDN_WORDCLOUD = "https://assets.pyecharts.org/assets/v6/echarts-wordcloud.min.js"


@st.cache_data(show_spinner="正在请求 URL、清洗文本并分词统计...")
def analyze_url(url: str):
    """2~3. 抓取网页文本 -> 正则清洗 -> jieba 分词统计词频"""
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"

    # 正则去除 HTML 标签（先去掉 script/style 中的 JS/CSS 噪音）
    html = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>|<!--.*?-->|<[^>]+>", " ", resp.text)
    soup = BeautifulSoup(html, "html.parser")
    plain = soup.get_text(" ", strip=True)
    # 还原常见 HTML 实体并去除标点符号
    plain = re.sub(r"&(?:nbsp|amp|lt|gt|quot|#160);", " ", plain)
    clean = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9\s]", " ", plain)

    # jieba 分词，过滤空白/纯数字/纯标点，英文统一小写
    tokens = [w.strip().lower() for w in jieba.lcut(clean)]
    tokens = [w for w in tokens if re.search(r"[\u4e00-\u9fffA-Za-z]", w)]
    return {
        "clean": clean,
        "tokens": tokens,
        "counter": Counter(tokens),
        "source_url": url,
    }


def filter_words(counter: Counter, min_freq: int, use_stopwords: bool, limit: int):
    """6. 按最小词频与停用词开关交互过滤，返回按词频降序排列的 (词, 频次) 列表"""
    pairs = [
        (word, freq) for word, freq in counter.most_common()
        if freq >= min_freq and (not use_stopwords or word not in STOPWORDS)
    ]
    return pairs[:limit]


def build_chart(chart_type: str, pairs: list):
    """4~5. 根据所选图型用 pyecharts 构建图表"""
    title = f"{chart_type}（Top {len(pairs)}）"
    if not pairs:
        return None

    if chart_type == "词云图":
        return (
            WordCloud(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add("", pairs, word_size_range=[20, 92], shape="circle",
                 word_gap=8, rotate_step=45)
            .set_global_opts(title_opts=opts.TitleOpts(title=title, subtitle="词频越高，字号越大"),
                             tooltip_opts=opts.TooltipOpts(is_show=True))
        )

    words = [w for w, _ in pairs[:30]]
    freqs = [f for _, f in pairs[:30]]

    if chart_type == "柱状图":
        return (
            Bar(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add_xaxis(words)
            .add_yaxis("词频", freqs, itemstyle_opts=opts.ItemStyleOpts(color="#5470c6"))
            .set_global_opts(title_opts=opts.TitleOpts(title=title),
                             xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=35)),
                             tooltip_opts=opts.TooltipOpts(trigger="axis"))
        )

    if chart_type == "横向条形图":
        return (
            Bar(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add_xaxis(words[:20])
            .add_yaxis("词频", freqs[:20], itemstyle_opts=opts.ItemStyleOpts(color="#91cc75"))
            .reversal_axis()
            .set_global_opts(title_opts=opts.TitleOpts(title=title),
                             yaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=0)),
                             tooltip_opts=opts.TooltipOpts(trigger="axis", axis_pointer_type="shadow"))
        )

    if chart_type == "折线图":
        return (
            Line(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add_xaxis(words)
            .add_yaxis("词频", freqs, is_smooth=True,
                       areastyle_opts=opts.AreaStyleOpts(opacity=0.2),
                       markpoint_opts=opts.MarkPointOpts(
                           data=[opts.MarkPointItem(type_="max", name="最高词频")]))
            .set_global_opts(title_opts=opts.TitleOpts(title=title),
                             xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=35)),
                             tooltip_opts=opts.TooltipOpts(trigger="axis"))
        )

    if chart_type in ("饼图", "玫瑰图"):
        is_rose = chart_type == "玫瑰图"
        return (
            Pie(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add("", pairs[:15], radius=["25%", "70%"] if not is_rose else [0, "72%"],
                 rosetype="radius" if is_rose else None,
                 center=["42%", "55%"])
            .set_global_opts(title_opts=opts.TitleOpts(title=title),
                             legend_opts=opts.LegendOpts(orient="vertical", pos_left="72%"),
                             tooltip_opts=opts.TooltipOpts(trigger="item", formatter="{b}: {c} ({d}%)"))
            .set_series_opts(label_opts=opts.LabelOpts(formatter="{b}: {c}"))
        )

    if chart_type == "漏斗图":
        return (
            Funnel(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add("", pairs[:10], sort_="descending", gap=2, label_opts=opts.LabelOpts(position="right"))
            .set_global_opts(title_opts=opts.TitleOpts(title=title),
                             legend_opts=opts.LegendOpts(is_show=False),
                             tooltip_opts=opts.TooltipOpts(trigger="item", formatter="{b}: {c}"))
        )

    if chart_type == "雷达图":
        top = pairs[:8]
        max_freq = max(f for _, f in top)
        return (
            Radar(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add_schema(
                schema=[{"name": w, "max": max_freq} for w, _ in top],
                shape="polygon",
            )
            .add("词频", [[f for _, f in top]],
                 color="#fac858", areastyle_opts=opts.AreaStyleOpts(opacity=0.25))
            .set_global_opts(title_opts=opts.TitleOpts(title=title),
                             legend_opts=opts.LegendOpts(is_show=False))
        )

    if chart_type == "散点图":
        points = [(i + 1, f) for i, (_, f) in enumerate(pairs[:40])]
        return (
            Scatter(init_opts=opts.InitOpts(width="100%", height="520px"))
            .add_xaxis([p[0] for p in points])
            .add_yaxis("词频", [p[1] for p in points], symbol_size=14,
                       itemstyle_opts=opts.ItemStyleOpts(color="#ee6666"))
            .set_global_opts(title_opts=opts.TitleOpts(title=title),
                             xaxis_opts=opts.AxisOpts(name="排名"),
                             yaxis_opts=opts.AxisOpts(name="词频"),
                             tooltip_opts=opts.TooltipOpts(
                                 formatter=JsCode(
                                     "function (p) { return '排名 ' + p.value[0] + '：词频 ' + p.value[1]; }")))
        )
    return None


def render_chart(chart, height: int = 520):
    """将 pyecharts 图表嵌入 Streamlit；若同目录有本地 JS 则内联，保证离线可渲染"""
    page = chart.render_embed()
    page = page.replace("width:900px", "width:100%").replace("height:500px", f"height:{height}px")
    for cdn, filename in [(CDN_ECHARTS, "echarts.min.js"), (CDN_WORDCLOUD, "echarts-wordcloud.min.js")]:
        local = os.path.join(BASE_DIR, filename)
        if os.path.isfile(local):
            with open(local, "r", encoding="utf-8") as f:
                js = f.read()
            page = page.replace(f'<script type="text/javascript" src="{cdn}"></script>',
                                f'<script type="text/javascript">{js}</script>')
    components_html(page, height=height + 35, scrolling=False)


# ---------------------------- 页面布局 ----------------------------
st.title("📊 文章 URL 词频可视化分析")
st.caption("输入文章链接 → 抓取正文 → 正则清洗 → jieba 分词 → pyecharts 图表展示")

# 1. 文本输入框 + 抓取按钮
with st.container():
    col_input, col_btn = st.columns([5, 1])
    with col_input:
        url = st.text_input("请输入文章 URL（http/https）", value=DEFAULT_URL,
                            placeholder="例如：https://www.chinanews.com.cn/")
    with col_btn:
        st.write("")
        clicked = st.button("开始分析", type="primary", use_container_width=True)

# 用 session_state 记住已分析的 URL，切换侧边栏图型/滑块时结果不会丢失
if clicked:
    st.session_state.analyzed_url = url.strip()

# 5~6. 侧边栏：图型单选筛选 + 交互过滤低频词
with st.sidebar:
    st.header("⚙️ 图表与筛选设置")
    chart_type = st.radio("选择图表类型（共 9 种）", CHART_TYPES, index=0)
    st.divider()
    st.subheader("低频词过滤")
    remove_stopwords = st.checkbox("过滤常见虚词/停用词", value=True)
    show_limit = st.slider("图表展示词条数", min_value=10, max_value=100, value=50, step=10)

analyzed_url = st.session_state.get("analyzed_url", "")
if not analyzed_url:
    st.info("👆 点击上方「开始分析」按钮，抓取 URL 内容并生成词频可视化结果。")
    st.stop()

if not analyzed_url.startswith(("http://", "https://")):
    st.error("请输入以 http:// 或 https:// 开头的有效 URL。")
    st.stop()

try:
    data = analyze_url(analyzed_url)
except Exception as exc:
    st.error(f"抓取失败：{exc}。请检查网址是否正确、网络是否可用。")
    st.stop()

counter = data["counter"]
if not counter:
    st.error("未提取到有效中文或英文词汇，请换一个正文更丰富的网页链接。")
    st.stop()

max_freq = max(counter.values())
min_freq = st.sidebar.slider("最低词频（过滤低频词）", min_value=1,
                             max_value=max(2, min(max_freq, 10)), value=1, step=1)
st.sidebar.caption(f"当前页面最高词频：{max_freq}；仅显示词频 ≥ {min_freq} 的词")

pairs = filter_words(counter, min_freq, remove_stopwords, show_limit)

# 指标卡片
m1, m2, m3, m4 = st.columns(4)
m1.metric("原文字符数", f"{len(data['clean']):,}")
m2.metric("分词总数", f"{len(data['tokens']):,}")
m3.metric("不同词汇数", f"{len(counter):,}")
m4.metric("当前展示词汇", f"{len(pairs)}")

if not pairs:
    st.warning("当前过滤条件下没有符合条件的词，请调低「最低词频」或关闭停用词过滤。")
else:
    # 4. 词云 / 所选 pyecharts 图表
    st.subheader(f"📈 {chart_type}")
    chart = build_chart(chart_type, pairs)
    if chart is not None:
        render_chart(chart)

# 7. 词频排名前 20（与当前过滤条件保持一致）
st.subheader("🏆 词频排名前 20 的词汇")
top20 = filter_words(counter, min_freq, remove_stopwords, limit=20)
total = len(data["tokens"])
rows = [
    {"排名": i, "词汇": w, "词频": f, "占比": f"{f / total * 100:.2f}%"}
    for i, (w, f) in enumerate(top20, 1)
]
st.dataframe(rows, use_container_width=True, hide_index=True, height=820)

with st.expander("查看清洗后的正文预览"):
    st.write(data["clean"][:2000])
