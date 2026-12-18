# -*- coding: utf-8 -*-
"""从 index.html 的 #newsList 生成独立的资讯列表页 news/index.html。

页面自带兜底同步：若 index.html 里已有更新的文章（定时任务追加），
列表页加载后会通过同源 fetch 自动补齐，不依赖 CI。
用法：python tools/build_news_listing.py
"""
import re, sys, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'index.html')
DST = os.path.join(ROOT, 'news', 'index.html')
SITE = 'https://xn--vzwr7kdns.cn'

html = open(SRC, encoding='utf-8-sig').read()

start = html.index('<div class="news-grid" id="newsList">')
close = html.index('\n      </div>', start)
block = html[start:close]

card_re = re.compile(
    r'<a class="news-card" href="news/(?P<slug>[^"]+)">'
    r'\s*<span class="ntag">(?P<tag>[^<]*)</span>'
    r'\s*<h3>(?P<title>.*?)</h3>'
    r'\s*<p>(?P<desc>.*?)</p>'
    r'\s*<span class="ndate">(?P<date>[^<]*)</span>',
    re.S)

cards = []
for m in card_re.finditer(block):
    d = m.groupdict()
    cards.append({k: d[k].strip() for k in d})
if not cards:
    sys.exit('未从 index.html 抽取到任何资讯卡片，请检查 #newsList 结构')

latest = max(c['date'] for c in cards)
total = len(cards)

CARD = '''        <a class="ncard" href="{slug}">
          <span class="ntag">{tag}</span>
          <h3>{title}</h3>
          <p>{desc}</p>
          <span class="ndate">{date}</span>
        </a>
'''
card_html = ''.join(CARD.format(**c) for c in cards)

JS = r"""<script>
/* 资讯列表分页：每页 12 篇，页码写入 ?p=N（不使用 # 片段） */
(function(){
  const PER = 12;
  const grid = document.getElementById("newsGrid");
  const pager = document.getElementById("newsPager");
  const info = document.getElementById("newsInfo");
  const heroCount = document.getElementById("heroCount");
  let cards = Array.from(grid.querySelectorAll(".ncard"));
  let pages = Math.max(1, Math.ceil(cards.length / PER));

  function readPage(){
    const v = parseInt(new URLSearchParams(location.search).get("p") || "1", 10);
    return (isNaN(v) || v < 1) ? 1 : Math.min(v, pages);
  }

  function pageItems(cur){
    if(pages <= 7) return Array.from({length: pages}, (_,i)=>i+1);
    const items = [1];
    const start = Math.max(2, Math.min(cur-1, pages-3));
    const end = Math.min(pages-1, Math.max(cur+1, 3));
    if(start > 2) items.push("gap");
    for(let i=start;i<=end;i++) items.push(i);
    if(end < pages-1) items.push("gap");
    items.push(pages);
    return items;
  }

  function show(page, scroll){
    page = Math.min(Math.max(1, page), pages);
    const from = (page-1)*PER;
    cards.forEach(function(c,i){ c.hidden = (i < from || i >= from+PER); });

    var html = '<button type="button" class="pg-btn" data-page="'+(page-1)+'"'+(page===1?' disabled':'')+' aria-label="上一页">上一页</button>';
    pageItems(page).forEach(function(x){
      if(x === "gap"){ html += '<span class="pg-gap" aria-hidden="true">…</span>'; }
      else { html += '<button type="button" class="pg-btn'+(x===page?' on':'')+'" data-page="'+x+'"'+(x===page?' aria-current="page"':' aria-label="第'+x+'页"')+'>'+x+'</button>'; }
    });
    html += '<button type="button" class="pg-btn" data-page="'+(page+1)+'"'+(page===pages?' disabled':'')+' aria-label="下一页">下一页</button>';
    pager.innerHTML = html;
    info.textContent = "第 " + page + " / " + pages + " 页 · 共 " + cards.length + " 篇";

    var url = page === 1 ? location.pathname : location.pathname + "?p=" + page;
    if(location.pathname + location.search !== url) history.replaceState(null, "", url);
    if(scroll) window.scrollTo({top: 0, behavior: "smooth"});
  }

  /* 用首页资讯区的卡片重建列表 */
  function fromIndexCard(a){
    var el = document.createElement("a");
    el.className = "ncard";
    el.setAttribute("href", (a.getAttribute("href") || "").replace(/^news\//, ""));
    el.innerHTML = '<span class="ntag"></span><h3></h3><p></p><span class="ndate"></span>';
    var tag = a.querySelector(".ntag"), h3 = a.querySelector("h3"),
        p = a.querySelector("p"), date = a.querySelector(".ndate");
    el.querySelector(".ntag").textContent = tag ? tag.textContent : "";
    el.querySelector("h3").textContent = h3 ? h3.textContent : "";
    el.querySelector("p").textContent = p ? p.textContent : "";
    el.querySelector(".ndate").textContent = date ? date.textContent : "";
    return el;
  }

  function syncFromIndex(){
    var cur = readPage();
    fetch("../index.html", {cache: "no-store"}).then(function(r){
      return r.ok ? r.text() : Promise.reject(new Error("HTTP " + r.status));
    }).then(function(text){
      var doc = new DOMParser().parseFromString(text, "text/html");
      var block = doc.getElementById("newsList");
      if(!block) return;
      var src = Array.prototype.slice.call(block.querySelectorAll(".news-card"));
      if(src.length <= cards.length) return;
      grid.innerHTML = "";
      src.forEach(function(a){ grid.appendChild(fromIndexCard(a)); });
      cards = Array.prototype.slice.call(grid.querySelectorAll(".ncard"));
      pages = Math.max(1, Math.ceil(cards.length / PER));
      if(heroCount) heroCount.textContent = cards.length;
      show(Math.min(cur, pages), false);
    }).catch(function(){ /* 静默：保留静态快照 */ });
  }

  pager.addEventListener("click", function(e){
    var b = e.target.closest(".pg-btn");
    if(!b || b.disabled) return;
    var p = parseInt(b.getAttribute("data-page"), 10);
    if(!isNaN(p)) show(p, true);
  });

  show(readPage(), false);
  syncFromIndex();
})();
</script>
"""

PAGE = '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>蜂王浆资讯 - 行业动态、产地行情与选购知识 | 蜂王浆.cn</title>
<meta name="description" content="蜂王浆行业动态、产地行情、市场价格、真假鉴别、食用禁忌与选购知识，共 {total} 篇，持续更新。按发布时间排列，每页 12 篇。">
<link rel="canonical" href="{site}/news/">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cpolygon points='32,4 55,17 55,47 32,60 9,47 9,17' fill='%23B07B2E'/%3E%3Cpolygon points='32,16 46,24 46,40 32,48 18,40 18,24' fill='%23F4EBD9'/%3E%3Ccircle cx='32' cy='32' r='7' fill='%23D9A441'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://miaoda.feishu.cn">
<link href="https://miaoda.feishu.cn/fonts/css2?family=Noto+Serif+SC:wght@600;700;900&family=Noto+Sans+SC:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{--bg:#FBF7EE;--bg-2:#F3EAD6;--card:#FFFFFF;--ink:#2A1F11;--muted:#7C6B52;
--amber:#B07B2E;--amber-2:#D9A441;--amber-deep:#8A5A22;--dark:#231A0D;--line:rgba(138,98,36,.20);
--serif:"Noto Serif SC",serif;--sans:"Noto Sans SC",system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:var(--sans);background:var(--bg);color:var(--ink);line-height:1.75;font-size:15.5px;-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-decoration:none}}
.wrap{{max-width:1040px;margin:0 auto;padding:0 20px}}
[hidden]{{display:none!important}}
.top{{background:rgba(251,247,238,.95);backdrop-filter:blur(8px);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20}}
.top-in{{max-width:1040px;margin:0 auto;padding:0 20px;height:62px;display:flex;align-items:center;gap:12px}}
.logo{{display:flex;align-items:center;gap:9px;font-family:var(--serif);font-weight:900;font-size:19px}}
.logo svg{{width:24px;height:24px}}
.logo .dot{{color:var(--amber)}}
.top .back{{margin-left:auto;font-size:13.5px;font-weight:600;color:var(--amber);display:inline-flex;align-items:center;gap:6px;padding:8px 14px;border:1px solid var(--amber);border-radius:99px;transition:.15s}}
.top .back:hover{{background:var(--amber);color:#FFF7E6}}
.hero{{background:linear-gradient(160deg,var(--dark) 0%,#33260F 100%);color:#F6EBCF;padding:56px 0 46px}}
.hero .kicker{{font-size:12px;letter-spacing:.2em;color:var(--amber-2);font-weight:700;margin-bottom:12px}}
.hero h1{{font-family:var(--serif);font-weight:900;font-size:clamp(26px,4vw,40px);line-height:1.28;margin-bottom:14px}}
.hero p{{color:#C9B98F;font-size:14.5px;max-width:660px}}
.list{{padding:40px 0 10px}}
.grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}}
.ncard{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:22px 24px;display:flex;flex-direction:column;gap:10px;transition:.2s}}
.ncard:hover{{transform:translateY(-3px);box-shadow:0 12px 28px rgba(90,62,18,.10);border-color:rgba(176,123,46,.5)}}
.ncard .ntag{{font-size:11.5px;font-weight:700;letter-spacing:.12em;color:var(--amber-deep);background:var(--bg-2);border:1px solid var(--line);padding:3px 10px;border-radius:99px;align-self:flex-start}}
.ncard h3{{font-family:var(--serif);font-size:18px;font-weight:900;line-height:1.45}}
.ncard p{{font-size:13.5px;color:var(--muted);display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
.ncard .ndate{{font-size:12.5px;color:#9A8A6C;font-variant-numeric:tabular-nums}}
@media(max-width:820px){{.grid{{grid-template-columns:1fr}}}}
.pager{{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:8px;margin:36px 0 8px}}
.pg-btn{{min-width:42px;height:42px;padding:0 13px;border:1px solid var(--line);background:var(--card);color:var(--amber-deep);font-family:var(--sans);font-size:14px;font-weight:600;border-radius:10px;cursor:pointer;transition:transform .15s,border-color .15s,color .15s;display:inline-flex;align-items:center;justify-content:center}}
.pg-btn:hover:not(:disabled):not(.on){{border-color:var(--amber);color:var(--amber);transform:translateY(-1px)}}
.pg-btn.on{{background:var(--amber);border-color:var(--amber);color:#FFF7E6;box-shadow:0 6px 16px rgba(176,123,46,.24);cursor:default}}
.pg-btn:disabled{{opacity:.42;cursor:not-allowed}}
.pg-gap{{color:var(--muted);font-size:14px;padding:0 2px;letter-spacing:.06em}}
.pg-info{{text-align:center;font-size:13px;color:var(--muted);margin-top:6px;padding-bottom:30px}}
@media(max-width:520px){{.pg-btn{{min-width:38px;height:38px;padding:0 10px;font-size:13.5px}}}}
.footer{{background:var(--dark);color:#B4A47E;padding:34px 0 26px;font-size:13px}}
.footer .wrap{{display:flex;flex-wrap:wrap;gap:12px 26px;align-items:center;justify-content:space-between}}
.footer .mail{{color:var(--amber-2);font-weight:600}}
.footer .disc{{width:100%;color:#8F8266;font-size:12px;line-height:1.8;border-top:1px solid rgba(217,164,65,.18);padding-top:14px;margin-top:6px}}
a:focus-visible,.pg-btn:focus-visible{{outline:2px solid var(--amber);outline-offset:2px}}
</style>
</head>
<body>

<div class="top">
  <div class="top-in">
    <a class="logo" href="../index.html" aria-label="蜂王浆.cn 首页">
      <svg viewBox="0 0 64 64" aria-hidden="true"><polygon points="32,4 55,17 55,47 32,60 9,47 9,17" fill="#B07B2E"/><polygon points="32,16 46,24 46,40 32,48 18,40 18,24" fill="#F4EBD9"/><circle cx="32" cy="32" r="7" fill="#D9A441"/></svg>
      <span>蜂王浆<span class="dot">.cn</span></span>
    </a>
    <a class="back" href="../index.html">← 返回首页</a>
  </div>
</div>

<div class="hero">
  <div class="wrap">
    <div class="kicker">NEWS · 资讯</div>
    <h1>蜂王浆资讯</h1>
    <p>行业动态、产地行情、市场趋势与选购知识，共 <span id="heroCount">{total}</span> 篇，按发布时间排列，持续更新。</p>
  </div>
</div>

<div class="list">
  <div class="wrap">
    <div class="grid" id="newsGrid">
{cards}    </div>
    <nav class="pager" id="newsPager" aria-label="资讯分页"></nav>
    <p class="pg-info" id="newsInfo">共 {total} 篇</p>
  </div>
</div>

<footer class="footer">
  <div class="wrap">
    <span>蜂王浆.cn · 蜂王浆行业信息黄页</span>
    <a class="mail" href="mailto:mfujun@agent.qq.com">mfujun@agent.qq.com</a>
    <p class="disc">免责声明：本站为信息展示平台，资料整理自公开网络信息，不构成购买建议或医疗建议；保健食品不是药物，不能代替药物治疗疾病。</p>
  </div>
</footer>

__SCRIPT__
</body>
</html>
'''

out = PAGE.replace('{total}', str(total)).replace('{site}', SITE).replace('{cards}', card_html).replace('__SCRIPT__', JS).replace('{{', '{').replace('}}', '}')
os.makedirs(os.path.dirname(DST), exist_ok=True)
open(DST, 'w', encoding='utf-8', newline='\n').write(out)
print(f'已生成 {DST}：{total} 篇，最新 {latest}，大小 {len(out)} 字节')
