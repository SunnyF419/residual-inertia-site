"""Dependency-free static publisher. Only content/ and assets/ enter the website."""
import argparse
import html
import hashlib
import json
import math
import re
import shutil
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

try:
    from editorial import ribbon, sparkline, view_switch, artwork
    from market_modules import model_note, render_modules
except ModuleNotFoundError:
    from scripts.editorial import ribbon, sparkline, view_switch, artwork
    from scripts.market_modules import model_note, render_modules

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist'
CONFIG = json.loads((ROOT / 'site.json').read_text(encoding='utf-8'))
SNAPSHOT_INDEXING = json.loads((ROOT / 'content/snapshot-indexing.json').read_text(encoding='utf-8'))
assert SNAPSHOT_INDEXING.get('version') == 1 and isinstance(SNAPSHOT_INDEXING.get('overrides'), dict), 'Invalid snapshot indexing policy'
WATCH_VERSION = hashlib.sha256(b''.join((ROOT / 'assets' / name).read_bytes() for name in ('market-watch.css', 'market-watch.js'))).hexdigest()[:12]
LENS_VERSION = hashlib.sha256((ROOT / 'assets/factor-lens.js').read_bytes()).hexdigest()[:12]
EDITION_VERSION = hashlib.sha256(b''.join((ROOT / 'assets' / name).read_bytes() for name in ('edition.css', 'edition.js'))).hexdigest()[:12]
CSS_VERSION = hashlib.sha256((ROOT / 'assets/site.css').read_bytes()).hexdigest()[:12]
ACCOUNT_VERSION = hashlib.sha256((ROOT / 'assets/account.js').read_bytes()).hexdigest()[:12]
ACCOUNT_ORIGIN = CONFIG.get('accountServiceOrigin', 'https://global.residualinertia.com').rstrip('/')
assert ACCOUNT_ORIGIN in {'https://residualinertia.com', 'https://global.residualinertia.com'}, 'Unknown account service origin'
MOTION_VERSION = hashlib.sha256((ROOT / 'assets/site-motion.js').read_bytes()).hexdigest()[:12]
CHART_VERSION = hashlib.sha256((ROOT / 'assets/market-chart.js').read_bytes()).hexdigest()[:12]
ARCHIVE_VERSION = hashlib.sha256((ROOT / 'assets/archive-browser.js').read_bytes()).hexdigest()[:12]
INTRO_VERSION = hashlib.sha256(b''.join((ROOT / 'assets' / name).read_bytes() for name in ('home-intro.css', 'home-intro.js'))).hexdigest()[:12]
ICON_VERSION = hashlib.sha256(b''.join((ROOT / 'assets/brand' / name).read_bytes() for name in (
    'favicon.ico', 'favicon.svg', 'favicon-48x48.png', 'android-chrome-192x192.png',
    'android-chrome-512x512.png', 'apple-touch-icon.png'))).hexdigest()[:12]
E = lambda value: html.escape(str(value if value is not None else '—'), quote=True)

# ── Bilingual support ─────────────────────────────────────────────────────
LANG = 'zh'  # 'zh' or 'en'; set by main() before each build pass

def account_url(path):
    return E(ACCOUNT_ORIGIN + path + ('&' if '?' in path else '?') + 'lang=' + LANG)

I18N = {
    # Nav
    'nav_home': ('首页', 'Home'),
    'nav_overview': ('市场概览', 'Market Overview'),
    'nav_global': ('全球态势', 'Global Pulse'),
    'account_login': ('登录', 'Sign in'),
    'account_manage': ('报告管理', 'Manage reports'),
    'account_label': ('账户', 'Account'),
    'import_report': ('导入报告', 'Import report'),
    'formal_reports_pending': ('正式报告将于作者发布后显示，周报每周六更新。', 'Author-published reports will appear here. Weekly letters are published on Saturdays.'),
    'nav_research': ('研究观点', 'Insights'),
    'nav_about': ('关于', 'About'),
    'skip': ('跳转正文', 'Skip to content'),
    'nav_aria': ('主导航', 'Main navigation'),
    'global_title': ('全球态势', 'Global Pulse'),
    'global_intro': ('在地图上查看全球事件和航运动态。', 'Explore global events and shipping activity on the map.'),
    'global_open': ('全屏打开 ↗', 'Open full screen ↗'),
    'global_login': ('管理登录', 'Admin login'),
    'global_note': ('若嵌入页面未显示，请全屏打开。管理登录在新窗口中进行。', 'If the embedded view is unavailable, open the full-screen version. Management login opens in a new tab.'),
    # Footer
    'footer_system': ('独立投资研究与决策系统', 'Independent Investment Research & Systems'),
    'footer_disclosure': ('披露', 'Disclosure'),
    'footer_disclaimer': ('仅供研究，不构成投资建议。历史结果不代表未来表现。', 'For research purposes only. Not investment advice. Past results do not guarantee future performance.'),
    # Redirect page
    'redirect_text': ('页面地址已更新。', 'Page address has been updated.'),
    'redirect_continue': ('继续阅读', 'Continue'),
    # Cover / homepage
    'cover_system': ('独立投资研究', 'Independent investment research'),
    'cover_system_sub': ('Independent Investment Research & Systems', '独立投资研究与决策系统'),
    'cover_read': ('浏览观点', 'Explore insights'),
    'cover_overview': ('市场概览', 'Market overview'),
    'home_title': ('Residual Inertia 余势｜独立投资研究、量化市场观察与决策系统', 'Residual Inertia | Independent Investment Research & Decision Systems'),
    'home_desc': ('Residual Inertia（余势）是由 Taiyang Feng（Sunny）创立的独立投资研究与决策系统平台，聚焦量化投资、资产定价、宏观市场、市场风险与研究基础设施。', 'Residual Inertia is an independent investment research and decision systems platform founded by Taiyang Feng (Sunny), focused on quantitative investing, asset pricing, macro markets, market risk, and research infrastructure.'),
    'featured_research': ('精选研究', 'Featured insights'),
    'browse_research': ('全部研究 ↗', 'All insights ↗'),
    'recent_updates': ('最近更新', 'Recent Updates'),
    'research_all': ('全部', 'All'),
    'research_categories': ('研究分类', 'Insight categories'),
    'latest_snapshot': ('市场观察归档', 'Market Observation Archive'),
    'composite_cutoff': ('状态数据截至', 'As of'),
    'score_ranges': ('分数区间', 'Score Ranges'),
    'archive_older': ('更早的观察记录', 'Earlier Observations'),
    'archive_search': ('搜索历史记录', 'Search observations'),
    'archive_search_hint': ('输入日期或市场状态，例如 2026-09、防御', 'Date or market state, e.g. 2026-09, Defensive'),
    'site_search': ('全站搜索', 'Search'),
    'site_search_hint': ('搜索研究、市场状态、日期或作者', 'Search by topic, author, market regime or date'),
    'site_search_scope': ('搜索范围', 'Search scope'),
    'search_all': ('全部', 'All'),
    'search_research': ('研究观点', 'Insights'),
    'search_snapshots': ('历史快照', 'Snapshots'),
    'search_pages': ('主要页面', 'Pages'),
    'search_explore': ('浏览网站内容，或输入关键词查找。', 'Explore the site or enter a keyword to search.'),
    'search_loading': ('正在加载搜索内容…', 'Loading search…'),
    'search_error': ('搜索暂时不可用，请重试。', 'Search is unavailable. Please try again.'),
    'search_retry': ('重试', 'Retry'),
    'search_clear': ('清除', 'Clear'),
    'search_empty': ('没有找到匹配的内容，请试试其他关键词。', 'No matches. Try another keyword.'),
    'search_results': ('找到 {count} 条结果', '{count} results'),
    'search_page_status': ('第 {page} / {pages} 页', 'Page {page} of {pages}'),
    'dialog_close': ('关闭', 'Close'),
    'home_founder': ('创始人', 'Founder'),
    # Principles
    'principles_eyebrow': ('OUR PRINCIPLES', 'OUR PRINCIPLES'),
    'principles_title': ('研究的四个原则', 'Our principles'),
    'principle_evidence': ('证据', 'Evidence'),
    'principle_simplicity': ('简洁', 'Simplicity'),
    'principle_system': ('系统', 'System'),
    'principle_independence': ('独立', 'Independence'),
    'principle_evidence_desc': ('以数据与可检验的依据形成判断，也保留结论的边界。', 'We test ideas against data and spell out what the evidence can support.'),
    'principle_simplicity_desc': ('理解复杂性之后做取舍，让重要的问题与判断清楚可见。', 'We keep the details that change a decision and leave out the rest.'),
    'principle_system_desc': ('把观察、研究与复盘连接起来，让方法可以积累、检验与修正。', 'We record what we observe, test it and revisit earlier conclusions.'),
    'principle_independence_desc': ('保持独立思考，在新的证据出现时保留改变观点的能力。', 'We form our own views and change them when new evidence warrants it.'),
    # Metrics
    'm_risk': ('风险等级', 'Risk Level'),
    'm_risk_d': ('周度风险模型', 'Weekly risk model'),
    'm_state': ('市场状态', 'Market State'),
    'm_target': ('模型目标仓位', 'Model Target Exposure'),
    'm_target_d': ('模型输出 · 非实际持仓', 'Model output · not actual positions'),
    'm_breadth': ('市场宽度', 'Market breadth'),
    'm_breadth_d': ('原市场研究指标', 'Original market research indicator'),
    'data_as_of': ('数据截至', 'Data as of'),
    'not_provided': ('未提供', 'N/A'),
    # Pillars
    'pillars_title': ('风险分解', 'Risk breakdown'),
    'pillars_caption': ('每项分数衡量不同的风险，不能用同一分值判断买卖。', 'Each score measures a different risk. The four scores have no common trading threshold.'),
    # History chart
    'chart_title': ('市场状态的变化', 'Change in Market State'),
    'chart_rolling': ('滚动 5 年', 'Rolling 5-Year'),
    'chart_svg_title': ('过去五年的市场状态分数', 'Market State Scores Over Five Years'),
    'chart_caption_suffix': ('个模型数据点。窗口随最新有效数据的截止日向前滚动。来源：市场研究 Dashboard 历史序列。', 'model data points. Window rolls forward with the latest valid data cutoff. Source: Market Research Dashboard historical series.'),
    # Snapshot page
    'snapshot_suffix': ('市场快照', 'Market Snapshot'),
    'snapshot_lede': ('历史观察记录。归档日期与数据截止日期分别展示。', 'Historical observation record. Archive date and data cutoff date are shown separately.'),
    'back_overview': ('← 市场概览 · 每日快照', '← Market Overview · Daily Snapshots'),
    'archived_at': ('归档于', 'Archived'),
    'archive_note': ('时间为 UTC；观察日按北京时间记录。以下状态均指归档时点。', 'Time in UTC; observation date in Beijing time. All states refer to the archive moment.'),
    'summary_eyebrow': ('归档摘要', 'Archive Summary'),
    'summary_caption': ('风险提示来自原始研究门户。模型目标仓位不是投资者实际仓位。', 'Risk alerts from the original research portal. Model target exposure is not actual investor positions.'),
    'sources_title': ('数据来源与截止日期', 'Data Sources & Cutoff Dates'),
    'sources_caption': ('最新性沿用归档时的交易日历检查，不能解读为今天仍然最新。', 'Freshness follows the trading calendar check at archive time and should not be interpreted as current.'),
    'th_source': ('来源', 'Source'),
    'th_asof': ('数据截至', 'Data as of'),
    'th_freshness': ('归档时最新性', 'Freshness at archive'),
    'th_quality': ('质量检查', 'Quality check'),
    'provenance_summary': ('快照来源与核验标识', 'Snapshot source & verification'),
    'src_label': ('源快照：', 'Source snapshot: '),
    'hash_label': ('原始快照内容哈希（非本网页文件哈希）：', 'Original snapshot content hash (not this page hash): '),
    'pager_latest': ('最新归档', 'Latest'),
    # Overview page
    'overview_title': ('市场概览', 'Market Overview'),
    'ov_eyebrow': ('RESEARCH OBSERVATORY / 市场观测', 'RESEARCH OBSERVATORY'),
    'ov_hero': ('市场留下的信号', 'Signals the Market Leaves Behind'),
    'ov_lede': ('查看每日风险评分、市场广度和历史快照。', 'Track daily risk scores, market breadth and historical snapshots.'),
    'reading_eyebrow': ('综合状态', 'Market regime'),
    'score_label': ('综合风险评分', 'Composite risk score'),
    'read_full': ('阅读完整快照 ↗', 'Read full snapshot ↗'),
    'archived_label': ('归档', 'Archived'),
    'updated_label': ('同步于', 'Synced'),
    'current_title': ('最新市场观察', 'Latest Market Reading'),
    'current_lede': ('已通过质量检查的最新模型数据。各项指标按自身截止日期展示，每日历史记录单独保留。', 'Latest model data that passed quality checks. Each metric shows its own cutoff date; daily historical records are kept separately.'),
    'current_read': ('查看最新数据 ↗', 'View latest data ↗'),
    'ov_pillars_eyebrow': ('WHAT WE WATCH / 四个维度', 'WHAT WE WATCH'),
    'ov_pillars_title': ('风险与结构的持续跟踪', 'Continuous Tracking of Risk & Structure'),
    'ov_pillars_intro': ('从金融压力、市场脆弱度、风险与参与度四个角度理解状态。分数越高，越需要关注。', 'Understanding market state through financial stress, fragility, risk, and participation. Higher scores warrant more attention.'),
    'ov_trend_eyebrow': ('TREND / 变化', 'TREND'),
    'ov_trend_title': ('市场风险走势', 'Market risk over time'),
    'ov_trend_intro': ('滚动 5 年的模型综合分数变化，窗口随数据截止日向前滚动。', 'Rolling 5-year composite score changes; window rolls forward with data cutoff dates.'),
    'ov_archive_eyebrow': ('ARCHIVE / 每日快照', 'ARCHIVE'),
    'ov_archive_title': ('每日快照', 'Daily snapshots'),
    'ov_archive_intro': ('共 {0} 份历史记录', '{0} archived observations'),
    'ov_research_eyebrow': ('RESEARCH / 研究', 'RESEARCH'),
    'ov_research_title': ('近期市场研究', 'Market insights'),
    'snapshot_view': ('查看 →', 'View →'),
    # Research
    'research_title': ('研究观点', 'Insights'),
    'research_head': ('研究观点', 'Insights'),
    'research_sub': ('从市场观察到独立专题，按研究方向阅读。', 'From market observations to independent studies, organized by research direction.'),
    'research_pagination': ('研究分页', 'Insights pagination'),
    'research_page_label': ('第 {0} 页', 'Page {0}'),
    'research_page_range': ('第 {0}–{1} 篇，共 {2} 篇', '{0}–{1} of {2} reports'),
    'research_previous': ('← 上一页', '← Previous'),
    'research_next': ('下一页 →', 'Next →'),
    'read_full_article': ('阅读全文 ↗', 'Read full text ↗'),
    'view_ssrn': ('查看 SSRN 原文 ↗', 'View on SSRN ↗'),
    'view_pdf': ('浏览 PDF', 'Read PDF'),
    'intro_heading': ('简介', 'Introduction'),
    'author_label': ('作者：', 'Author: '),
    'report_id_label': ('正式编号：', 'Report ID: '),
    'sources_heading': ('来源与局限', 'Sources & Limitations'),
    'not_advice': ('仅供研究，不构成投资建议。历史表现不代表未来结果。', 'For research purposes only. Not investment advice. Past performance does not guarantee future results.'),
    'empty_title': ('研究档案待整理', 'No insights yet'),
    'empty_text': ('这一目录尚未发布报告，整理完成后将在这里收录。', 'No reports published in this section yet. They will appear here once organized.'),
    'back_research': ('← 全部观点', '← All insights'),
    'data_through': ('数据截至', 'Data through'),
    'published_at': ('发表于', 'Published'),
    'report_date': ('原报告生成日', 'Original report date'),
    'revised_at': ('修订于', 'Revised'),
    # Collections
    'col_market': ('市场周报与月报', 'Market Letters'),
    'col_weekly': ('市场周报', 'Weekly'),
    'col_monthly': ('市场月报', 'Monthly'),
    'col_weekly_desc': ('每周回看市场结构、风险与下一期观察条件。', 'A weekly review of market structure, risk, and conditions to watch next.'),
    'col_monthly_desc': ('按月整理市场变化与中期研究判断。', 'Monthly reviews of market developments and medium-term research.'),
    'col_market_label': ('MARKET LETTERS', 'MARKET LETTERS'),
    'col_market_desc': ('沿着周度与月度的时间刻度，梳理市场变化、风险与观察。', 'Tracking market changes, risk, and observations along weekly and monthly intervals.'),
    'col_personal': ('专题研究', 'In Depth'),
    'col_personal_label': ('THEMATIC RESEARCH', 'THEMATIC RESEARCH'),
    'col_personal_desc': ('围绕具体问题展开研究，包括 WQS 等策略与风险专题。', 'Research around specific questions, including WQS and other strategy and risk topics.'),
    'col_fomc': ('美联储政策', 'Fed Policy'),
    'col_fomc_label': ('POLICY RESEARCH', 'POLICY RESEARCH'),
    'col_fomc_desc': ('关注美联储政策、沟通及其与市场的关系。', 'Examining Fed policy, communication, and their relationship with markets.'),
    'reports_count': ('份报告', 'reports'),
    'reports_pending': ('报告待整理', 'Reports pending'),
    'open_folder': ('打开目录 ↗', 'Open ↗'),
    # About
    'about_title': ('关于余势', 'About Residual Inertia'),
    'about_lede': ('从复杂中提炼判断，为思考留下空间。', 'Distilling judgment from complexity, leaving room for thought.'),
    'founder_eyebrow': ('创始人', 'Founder'),
    'founder_bio': ('创建 Residual Inertia｜余势，致力于把市场观察、实证研究与决策系统整合为可重复、可验证的研究基础设施。', 'Founded Residual Inertia, dedicated to integrating market observation, empirical research, and decision systems into repeatable, verifiable research infrastructure.'),
    'founder_role': ('Residual Inertia 创始人、研究者与研究作者。', 'Founder and researcher at Residual Inertia.'),
    'founder_focus': ('研究方向涵盖量化投资、资产定价、宏观市场、市场风险、金融数据与 AI 辅助研究基础设施。', 'His work spans quantitative investing, asset pricing, macroeconomics, market risk and the use of AI in financial research.'),
    'founder_works': ('研究与外部论文记录', 'Selected publications'),
    'paper_external': ('外部发表／工作论文记录', 'External publication / working paper record'),
    'paper_local_version': ('本站版本', 'Local version'),
    'author_manuscript': ('作者稿', 'Author manuscript'),
    'working_paper_draft': ('工作论文草稿', 'Working paper draft'),
    'view_doi': ('查看 DOI 论文记录', 'View DOI publication'),
    'hub_directions': ('研究方向与作者', 'Topics and authors'),
    'research_desc': ('Residual Inertia（余势）的研究档案，收录 Taiyang Feng 与合著者的市场周报、专题论文和 FOMC 政策研究，保留作者、数据截止日、版本与原始资料链接。', 'Weekly market commentary, in-depth analysis and Federal Reserve policy insights from Taiyang Feng and contributors at Residual Inertia.'),
    'scholarly_label': ('学术研究', 'Scholarly Research'),
    'scholarly_desc': ('专题研究中的学术论文，保留合著署名、作者稿版本与 SSRN 外部记录。', 'Academic papers within thematic research, with coauthorship, manuscript versions and external SSRN records.'),
    'related_research': ('相关研究与观察', 'Related insights'),
    'research_process': ('研究流程与市场系统', 'How we work'),
    'research_process_desc': ('市场概览保留模型状态及各项数据日期；每日快照记录当时的公开读数、来源质量与核验标识。周报和政策研究结合这些观察形成文字判断，学术论文保留各自的方法、作者及版本说明。模型读数不等同于实际持仓，也不替代研究中的假设与局限。', 'Every market snapshot records the date, source quality and an identifier for verification. Our weekly letters and policy analysis draw on these observations. Papers document the authors, methodology and revisions. Model readings describe market conditions and should be read alongside the limits of each study.'),
    'selected_work': ('研究与系统入口', 'Explore our work'),
    'founder_card_label': ('切换创始人照片', 'Toggle founder portrait'),
    'founder_portrait': ('肖像', 'portrait'),
    'disclosure_title': ('披露', 'Disclosure'),
    'disclosure_text': ('内容仅用于独立研究和信息分享，不构成针对任何个人的投资建议。模型仓位不代表实际账户仓位。回测、估算及历史表现均不能保证未来结果。', 'Content is for independent research and information sharing only, and does not constitute personalized investment advice. Model positions do not represent actual account positions. Backtests, estimates, and historical performance cannot guarantee future results.'),
    # 404
    '404_title': ('页面未找到', 'Page Not Found'),
    '404_lede': ('请从快照档案或研究目录继续阅读。', 'Please continue from the snapshot archive or research directory.'),
    'back_home': ('返回首页', 'Back to home'),
    'snapshots_redirect': ('每日快照 · 市场概览', 'Daily Snapshots · Market Overview'),
}

# Market state / pillar / source translations (data-driven content)
STATES = {'建设性': 'Constructive', '谨慎': 'Cautious', '中性': 'Neutral', '防御': 'Defensive', '压力': 'Stressed'}
PILLAR_ZH = {'Financial Stress': '金融压力', 'Fragility': '市场脆弱度', 'Market Risk': '市场风险', 'Participation': '市场参与度'}
SOURCES = {'市场研究': 'Market Research', '策略表现': 'Strategy Performance', '持仓档案': 'Holdings Archive', 'FOMC 政策研究': 'FOMC Policy Research', '全球态势': 'Global Situation', 'ACM 利率观察台': 'ACM Rate Observatory'}
STATUS = {'current': ('当时已覆盖', 'Covered'), 'stale': ('当时滞后', 'Lagged'),
          'waiting': ('当时待补齐', 'Pending')}
QUALITY = {'pass': ('通过', 'Pass'), 'warning': ('存在提示', 'Warning'), 'fail': ('未通过', 'Fail')}
CATEGORIES = {'周报': ('周报', 'Weekly'), '月报': ('月报', 'Monthly'), '专题研究': ('专题研究', 'In Depth'), 'SSRN 论文': ('SSRN 论文', 'SSRN Paper'), 'FOMC研究': ('美联储政策', 'Fed Policy')}


def L(key):
    """Look up a bilingual UI string by key for the current language."""
    entry = I18N.get(key)
    if entry is None:
        return key
    return entry[1] if LANG == 'en' else entry[0]


def state_label(value):
    """Translate a market state for display."""
    if LANG == 'en':
        return STATES.get(value, value)
    return value


def source_label(value):
    """Translate a source name for display."""
    if LANG == 'en':
        return SOURCES.get(value, value)
    return value


def category_label(value):
    """Translate a research category for display."""
    entry = CATEGORIES.get(value)
    if entry is None:
        return value
    return entry[1] if LANG == 'en' else entry[0]


def status_label(value):
    entry = STATUS.get(value)
    if entry is None:
        return value
    return entry[1] if LANG == 'en' else entry[0]


def quality_label(value):
    entry = QUALITY.get(value)
    if entry is None:
        return value
    return entry[1] if LANG == 'en' else entry[0]


def rfield(r, base):
    """Get a research field with language fallback (title → title_en)."""
    if LANG == 'en':
        return r.get(base + '_en', r[base])
    return r[base]


SMART_NAV_JS = '''<script>
(function(){
  const header=document.querySelector('.masthead');
  const flipCard=document.querySelector('.founder-flip-card');
  const workspace=document.querySelector('.factor-frame');
  function trackScroll(view){
    let lastY=view.scrollY,ticking=false;
    function update(){
      ticking=false;
      const y=Math.max(0,view.scrollY);
      if(header.matches('.menu-visible')||header.querySelector('details[open]')){lastY=y;return;}
      if(y>lastY&&y>header.offsetHeight)header.classList.add('masthead--hidden');
      else if(y<lastY){
        // Growing the embedded viewport can clamp scrollY at the bottom.
        const atEnd=workspace&&y>0&&y+view.innerHeight>=view.document.scrollingElement.scrollHeight-1;
        if(!atEnd)header.classList.remove('masthead--hidden');
      }
      lastY=y;
    }
    view.addEventListener('scroll',function(){if(!ticking){requestAnimationFrame(update);ticking=true;}},{passive:true});
  }
  if(header)header.addEventListener('focusin',()=>header.classList.remove('masthead--hidden'));
  if(header&&workspace){
    const reveal=()=>header.classList.remove('masthead--hidden');
    const measure=()=>header.style.setProperty('--header-height',header.offsetHeight+'px');
    measure();
    new ResizeObserver(measure).observe(header);
    let attached;
    function connect(){
      const doc=workspace.contentDocument;
      if(!doc||doc===attached)return;
      attached=doc;
      reveal();
      trackScroll(doc.defaultView);
    }
    workspace.addEventListener('load',connect);
    connect();
  }else if(header)trackScroll(window);
  if(flipCard){
    function toggleFlip(){flipCard.setAttribute('aria-pressed',String(flipCard.classList.toggle('flipped')));}
    flipCard.addEventListener('click',toggleFlip);
    flipCard.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();toggleFlip();}});
  }
})();
</script>'''
ROUTE = 'index.html'
PATHS = []
ALL_PAGES = []  # (lang, path) for sitemap across both languages
PAGE_SEO = {}  # (lang, path) -> indexability and availability of translated content


def url(path):
    """Generate a URL; English pages get /en/ prefix, assets stay at root."""
    page, marker, fragment = path.partition('#')
    if page.endswith('index.html'):
        page = page[:-10]
    elif page.endswith('.html') and page != '404.html':
        page = page[:-5] + '/'
    result = '/' + page.lstrip('/') + (marker + fragment if marker else '')
    is_asset = path.startswith('assets/') or path.startswith('favicon')
    if LANG == 'en' and not is_asset:
        result = '/en' + result
    return result


def production_url(route, lang):
    """Absolute clean page URL, independent of the current rendering language."""
    path = route.removesuffix('index.html')
    return 'https://' + CONFIG['domain'] + '/' + ('en/' if lang == 'en' else '') + path


def research_authors(record):
    """Normalize confirmed aliases only; preserve coauthors and their order."""
    origin = 'https://' + CONFIG['domain'] + '/'
    authors = []
    for name in re.split(r'[;；]', record.get('author') or 'Residual Inertia'):
        name = name.strip()
        if not name:
            continue
        if name.casefold() in {'sunny', 'sunny feng', 'taiyang feng', 'taiyang feng (sunny)', 'taiyang feng（sunny）'}:
            author = {'@id': origin + '#taiyang-feng', '@type': 'Person', 'name': 'Taiyang Feng'}
        elif name.casefold() in {'residual inertia', 'residual inertia research', 'residual inertia | 余势', 'admin'}:
            author = {'@id': origin + '#organization', '@type': 'Organization', 'name': 'Residual Inertia'}
        else:
            key = hashlib.sha256(name.casefold().encode('utf-8')).hexdigest()[:16]
            author = {'@id': origin + '#author-' + key, '@type': 'Person', 'name': name}
        if author['@id'] not in {a['@id'] for a in authors}:
            authors.append(author)
    return authors or [{'@id': origin + '#organization', '@type': 'Organization', 'name': 'Residual Inertia'}]


def author_display(record):
    return ('; ' if LANG == 'en' else '；').join(a['name'] for a in research_authors(record))


def author_links(record):
    names = []
    for author in research_authors(record):
        if author['@id'].endswith('#taiyang-feng'):
            names.append(f'<a rel="author" href="{url("about.html#founder")}">{E(author["name"])}</a>')
        elif author['@type'] == 'Organization':
            names.append(anchor('index.html', E(author['name'])))
        else:
            names.append(E(author['name']))
    return ('; ' if LANG == 'en' else '；').join(names)


def external_publications(record):
    """Only use recorded landing pages/identifiers; never infer a DOI from an SSRN ID."""
    links = []
    if record.get('ssrnUrl'):
        target = record['ssrnUrl']
        parsed = urlsplit(target)
        identifier = parse_qs(parsed.query).get('abstract_id', [''])[0]
        assert parsed.scheme == 'https' and parsed.netloc == 'papers.ssrn.com'
        assert parsed.path == '/sol3/papers.cfm' and identifier.isdigit(), 'Expected SSRN landing page'
        links.append({'kind': 'SSRN', 'url': target, 'value': identifier})
    if record.get('doi') or record.get('doiUrl'):
        value = record.get('doi') or record['doiUrl']
        if value.startswith('https://doi.org/'):
            value = value.removeprefix('https://doi.org/')
        assert re.fullmatch(r'10\.\d{4,9}/[^\s<>"#?]+', value), 'Invalid recorded DOI'
        links.append({'kind': 'DOI', 'url': 'https://doi.org/' + value, 'value': value})
    return links


def snapshot_index_decision(snapshot, earlier=()):
    """Index verified new data vintages or meaningful state/commentary changes, not numeric noise."""
    overrides = SNAPSHOT_INDEXING.get('overrides', {})
    override = overrides.get(snapshot['observationDate'])
    if override:
        assert override.get('index') in (True, False) and isinstance(override.get('index'), bool)
        assert str(override.get('reason', '')).strip(), 'Snapshot overrides require an editorial reason'
        if not override['index']:
            return False, 'editorial: ' + override['reason']

    def complete(s):
        m = s.get('market', {})
        if not isinstance(m, dict) or not isinstance(s.get('brief'), dict):
            return False
        valid = lambda x, lower, upper: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and lower <= x <= upper
        try:
            date.fromisoformat(s['observationDate'])
            datetime.fromisoformat(s['capturedAt'].replace('Z', '+00:00'))
            for key in ('signalDate', 'effectiveDate', 'regimeDate', 'breadthDate'):
                date.fromisoformat(m[key][:10])
        except (KeyError, ValueError, TypeError):
            return False
        pillars = m.get('pillars', [])
        if not isinstance(pillars, list) or not all(isinstance(p, dict) for p in pillars):
            return False
        sources = s.get('sources', [])
        if not isinstance(sources, list) or not all(isinstance(p, dict) for p in sources):
            return False
        verified_sources = []
        for source in sources:
            try:
                date.fromisoformat(source.get('asOf', '')[:10])
            except (ValueError, TypeError):
                continue
            if source.get('id') == 'marketResearch' and source.get('qualityStatus') in ('pass', 'warning'):
                verified_sources.append(source)
        return bool(s.get('snapshotId') and re.fullmatch(r'[a-f0-9]{64}', str(s.get('contentHash') or '')) and
                    m.get('riskLevel') and m.get('regimeState') and
                    valid(m.get('regimeScore'), 0, 100) and valid(m.get('targetExposure'), 0, 1) and valid(m.get('breadth'), 0, 1) and
                    len(pillars) == 4 and {p.get('name') for p in pillars} == {'Financial Stress', 'Fragility', 'Market Risk', 'Participation'} and
                    all(p.get('state') and valid(p.get('score'), 0, 100) for p in pillars) and
                    verified_sources and
                    str(s.get('brief', {}).get('posture', '')).strip())

    if not complete(snapshot):
        return False, 'incomplete-data-or-verification'
    if override:
        return True, 'editorial: ' + override['reason']
    vintage = lambda s: tuple(s['market'][k][:10] for k in ('signalDate', 'effectiveDate', 'regimeDate', 'breadthDate'))
    peers = [s for s in earlier if s['observationDate'] < snapshot['observationDate'] and complete(s) and vintage(s) == vintage(snapshot)]
    if not peers:
        return True, 'new-verified-data-vintage'
    def signature(s):
        m = s['market']
        states = (m['riskLevel'], m['regimeState'], tuple(sorted((p['name'], p['state']) for p in m['pillars'])))
        texts = [s.get('brief', {}).get(k, '') for k in ('headline', 'posture')]
        texts += sorted('|'.join(str(a.get(k, '')) for k in ('severity', 'title', 'detail')) for a in s.get('alerts', []))
        # Replacing number tokens distinguishes prose/state changes from re-filled templates.
        commentary = tuple(re.sub(r'\d+(?:\.\d+)?', '{number}', str(text)).strip() for text in texts)
        return states, commentary
    if all(signature(snapshot) != signature(s) for s in peers):
        return True, 'new-state-or-commentary'
    return False, 'repeated-vintage-and-template-commentary'


def should_index_snapshot(snapshot, earlier=()):
    return snapshot_index_decision(snapshot, earlier)[0]


def breadcrumb_node(title, record=None):
    crumb = lambda label, route: (label, production_url(route, LANG))
    items = [crumb(L('nav_home'), 'index.html')]
    if ROUTE.startswith('research/'):
        items.append(crumb(L('nav_research'), 'research/index.html'))
        if record:
            kind = report_variant(record)
            items.append(crumb(L('col_' + kind), 'research/' + kind + '/index.html'))
            items.append(crumb(rfield(record, 'title'), ROUTE))
        else:
            parts = ROUTE.split('/')
            kind = parts[1] if len(parts) > 2 and parts[1] != 'page' else None
            if kind:
                items.append(crumb(L('col_' + kind), 'research/' + kind + '/index.html'))
            if 'page' in parts:
                number = parts[parts.index('page') + 1]
                items.append(crumb(('第 ' + number + ' 页') if LANG == 'zh' else 'Page ' + number, ROUTE))
    elif ROUTE.startswith('snapshots/') or ROUTE == 'overview/index.html':
        items.append(crumb(L('nav_overview'), 'overview/index.html'))
        items.append((L('ov_archive_title'), production_url('overview/index.html', LANG) + '#daily-snapshots'))
        if ROUTE.startswith('snapshots/'):
            items.append(crumb(ROUTE.split('/')[1], ROUTE))
    elif ROUTE.startswith('market/'):
        items += [crumb(L('nav_overview'), 'overview/index.html'), crumb(title, ROUTE)]
    else:
        return None
    return {'@type': 'BreadcrumbList', '@id': production_url(ROUTE, LANG) + '#breadcrumb',
            'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': name, 'item': target}
                                for i, (name, target) in enumerate(items, 1)]}


def research_nodes(record):
    canonical = production_url(ROUTE, LANG)
    origin = 'https://' + CONFIG['domain'] + '/'
    scholarly = bool(record.get('ssrnUrl') or record.get('doi') or record.get('doiUrl'))
    authors = research_authors(record)
    article = {'@type': 'ScholarlyArticle' if scholarly else 'Article', '@id': canonical + '#article',
               'headline': rfield(record, 'title'), 'description': rfield(record, 'summary'),
               'datePublished': record['published'], 'author': [{'@id': a['@id']} for a in authors],
               'mainEntityOfPage': {'@id': canonical}, 'url': canonical,
               'inLanguage': 'en' if LANG == 'en' else 'zh-CN'}
    if record.get('updated'):
        article['dateModified'] = record['updated']
    if record.get('version'):
        article['version'] = record['version']
    if record.get('dataThrough'):
        article['temporalCoverage'] = record['dataThrough']
    if scholarly:
        article.update(name=rfield(record, 'title'), abstract=rfield(record, 'summary'))
        external = external_publications(record)
        article['sameAs'] = [p['url'] for p in external]
        article['identifier'] = [{'@type': 'PropertyValue', 'propertyID': p['kind'], 'value': p['value'], 'url': p['url']} for p in external]
        if record.get('keywords'):
            article['keywords'] = record['keywords']
        # RI publishes the website presentation, not a claim to have published the external paper.
        page = {'@type': 'WebPage', '@id': canonical, 'url': canonical,
                'mainEntity': {'@id': article['@id']}, 'publisher': {'@id': origin + '#organization'}}
        nodes = [page, article]
    else:
        article['publisher'] = {'@id': origin + '#organization'}
        if record.get('researchId'):
            article['identifier'] = record['researchId']
        nodes = [article]
    nodes += [a for a in authors if a['@id'] not in (origin + '#taiyang-feng', origin + '#organization')]
    return nodes


def snapshot_nodes(snapshot):
    canonical = production_url(ROUTE, LANG)
    origin = 'https://' + CONFIG['domain'] + '/'
    market = snapshot['market']
    fields = [('Risk level', market['riskLevel']), ('Composite risk score', market['regimeScore']),
              ('Model target exposure', market['targetExposure']), ('Market breadth', market['breadth'])]
    fields += [(p['name'], p['score']) for p in market['pillars']]
    return [{'@type': 'Dataset', '@id': canonical + '#dataset',
             'name': snapshot['observationDate'] + (' · 市场快照' if LANG == 'zh' else ' · Market snapshot'),
             'description': snapshot['brief']['posture'], 'url': canonical,
             'mainEntityOfPage': {'@id': canonical}, 'creator': {'@id': origin + '#organization'},
             'publisher': {'@id': origin + '#organization'}, 'dateCreated': snapshot['capturedAt'],
             'temporalCoverage': snapshot['observationDate'], 'inLanguage': 'en' if LANG == 'en' else 'zh-CN',
             'isPartOf': {'@id': origin + 'overview/#daily-snapshots-dataset'},
             'identifier': [snapshot['snapshotId'], {'@type': 'PropertyValue', 'propertyID': 'SHA-256', 'value': snapshot['contentHash']}],
             'variableMeasured': [{'@type': 'PropertyValue', 'name': name, 'value': value} for name, value in fields]}]


def organization_node():
    origin = 'https://' + CONFIG['domain'] + '/'
    return {'@type': 'Organization', '@id': origin + '#organization',
            'name': 'Residual Inertia', 'alternateName': '余势', 'url': origin,
            'description': L('home_desc'), 'logo': origin + 'assets/brand/RI-horizontal-color.svg',
            'founder': {'@id': origin + '#taiyang-feng'}}


def structured_data(home=False, extra_nodes=()):
    origin = 'https://' + CONFIG['domain'] + '/'
    organization_id = origin + '#organization'
    person_id = origin + '#taiyang-feng'
    graph = [
        organization_node(),
        {'@type': 'Person', '@id': person_id, 'name': 'Taiyang Feng',
         'alternateName': 'Sunny', 'url': origin + 'about/#founder',
         'jobTitle': 'Founder and Researcher',
         'description': L('founder_role') + ' ' + L('founder_focus'),
         'knowsAbout': ['Quantitative investing', 'Asset pricing', 'Macro markets', 'Market risk',
                        'Financial data', 'Research infrastructure', 'AI-assisted research infrastructure']},
    ]
    if home:
        graph.append({'@type': 'WebSite', '@id': origin + '#website',
                      'url': origin, 'name': 'Residual Inertia', 'alternateName': '余势',
                      'publisher': {'@id': organization_id}, 'inLanguage': ['zh-CN', 'en'],
                      'hasPart': [{'@id': production_url(route, LANG)} for route in
                                  ('research/index.html', 'overview/index.html', 'global/index.html', 'about/index.html')]})
    graph += list(extra_nodes)
    assert len({node['@id'] for node in graph}) == len(graph), 'Duplicate graph entity'
    # Google rejects the custom founderOf reverse term. Organization.founder
    # already links the same stable Person ID using the standard vocabulary.
    payload = {'@context': 'https://schema.org', '@graph': graph}
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c')
    return '<script type="application/ld+json">' + data + '</script>'


def add_language_alternates():
    """Only pair generated, indexable pages whose content has a translated variant."""
    for lang, route in ALL_PAGES:
        counterpart = ('en' if lang == 'zh' else 'zh', route)
        if not all(PAGE_SEO.get(key, {}).get('indexable') and
                   PAGE_SEO.get(key, {}).get('translated') for key in [(lang, route), counterpart]):
            continue
        zh = production_url(route, 'zh')
        en = production_url(route, 'en')
        links = ''.join(f'<link rel="alternate" hreflang="{code}" href="{E(target)}">'
                        for code, target in [('zh-CN', zh), ('en', en), ('x-default', zh)])
        page = OUT / ('en' if lang == 'en' else '') / route
        assert page.is_file() and (OUT / ('en' if counterpart[0] == 'en' else '') / route).is_file()
        page.write_text(page.read_text(encoding='utf-8').replace('</head>', links + '\n</head>', 1), encoding='utf-8')


def write_sitemap():
    pages = [key for key in dict.fromkeys(ALL_PAGES) if PAGE_SEO[key]['indexable']]
    entries = ''.join('<url><loc>' + E(production_url(route, lang)) + '</loc></url>' for lang, route in pages)
    (OUT/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + entries + '</urlset>', encoding='utf-8')


def number(value, pct=False):
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return '—'
    return f'{value * 100:.1f}%' if pct else f'{value:.1f}'


def score_tone(value):
    """Same raw-score boundaries as the dashboard's Market Regime _color()."""
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        return 'unknown'
    for threshold, tone in [(35, 'constructive'), (50, 'neutral'), (65, 'caution'), (80, 'defensive')]:
        if value < threshold:
            return tone
    return 'stress'


def score_legend():
    states = [('constructive', '建设性', '<35'), ('neutral', '中性', '35–<50'),
              ('caution', '谨慎', '50–<65'), ('defensive', '防御', '65–<80'), ('stress', '压力', '≥80')]
    return '<ul class="score-legend" aria-label="' + L('score_ranges') + '">' + ''.join(
        f'<li class="tone-{tone}"><i aria-hidden="true"></i>{E(state_label(state))} <span class="mono">{E(bounds)}</span></li>'
        for tone, state, bounds in states) + '</ul>'


def shortdate(value):
    return E(str(value)[:10]) if value else L('not_provided')


def anchor(target, text, cls=''):
    return f'<a class="{cls}" href="{E(url(target))}">{text}</a>'


def action_content(label):
    backward = label.startswith('← ')
    label = label.removeprefix('← ').removesuffix(' ↗').removesuffix(' →')
    icon = '<svg class="action-icon' + (' action-icon-back' if backward else '') + '" width="20" height="20" viewBox="0 0 20 20" aria-hidden="true" focusable="false"><path d="M7 3l6 7-6 7" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    return f'<span>{E(label)}</span>{icon}'


def action_link(target, label, cls='', *, external=False):
    classes = ('action-link ' + cls).strip()
    if external:
        return f'<a class="{classes}" href="{E(target)}" target="_blank" rel="noopener noreferrer">{action_content(label)}</a>'
    return anchor(target, action_content(label), classes)


def other_lang_url():
    """URL for the same page in the other language, for the nav toggle."""
    if ROUTE == '404.html':
        return '/en/404.html' if LANG == 'zh' else '/404.html'
    route = ROUTE.replace('index.html', '').replace('.html', '')
    route = route.rstrip('/') + '/' if route else ''
    if LANG == 'zh':
        return '/en/' + route
    return '/' + route


def out_dir():
    """Output directory for current language."""
    return OUT / 'en' if LANG == 'en' else OUT


ACTIVE_COLUMNS = set()


def footer(home=False):
    text = lambda cn, en: cn if LANG == 'zh' else en
    research = ''.join(anchor(f'research/{kind}/index.html', L('col_'+kind)) for kind in ('weekly', 'monthly', 'personal', 'fomc') if kind in ACTIVE_COLUMNS)
    market = anchor('overview.html', L('nav_overview')) + anchor('overview.html#daily-snapshots', text('每日快照档案', 'Daily snapshots')) + anchor('global/index.html', L('nav_global'))
    market += anchor('market-watch/index.html', text('市场追踪', 'Market Watch')) + anchor('factors/index.html', text('因子查询', 'Factor Lens'))
    account = f'''<a data-account-link data-login="{L('account_login')}" data-account="{L('account_label')}" href="{account_url("/auth/login?next=/account")}">{L('account_login')}</a>
<a href="{account_url("/auth/register")}">{text('注册读者账户', 'Create an account')}</a>
<a data-import-report hidden href="{account_url("/auth/login?next=/research/manage")}">{text('报告管理', 'Manage Reports')}</a>'''
    about = anchor('about.html', L('nav_about')) + anchor('about.html#founder', L('home_founder')) + anchor('about.html#principles', text('品牌理念', 'Our Principles')) + anchor('about.html#disclosure', L('footer_disclosure'))
    columns = [(L('nav_research'), research), (text('市场与系统', 'Markets'), market), ('MyRI', account), ('Residual Inertia', about)]
    navigation = ''.join(f'<section class="footer-column"><h2>{E(title)}</h2><div>{links}</div></section>' for title, links in columns)
    replay = f'<button type="button" class="intro-replay" data-intro-replay hidden aria-haspopup="dialog" aria-controls="home-intro">{text("重播开场", "Replay introduction")}<span aria-hidden="true">↻</span></button>' if home else ''
    top = f'<a class="footer-top" href="#top"><span>{text("返回顶部", "Back to top")}</span><span aria-hidden="true">↑</span></a>'
    controls = f'<div class="footer-controls">{replay}{top}</div>' if home else top
    return f'''<footer class="site-footer"><div class="wrap footer-inner">
<nav class="footer-navigation" aria-label="{text('页脚导航', 'Footer navigation')}">{navigation}</nav>
<div class="footer-signature">{anchor('index.html', '<img src="'+url('assets/brand/RI-symbol-reverse.svg')+'" alt="Residual Inertia | 余势" width="116" height="82">', 'footer-logo')}<p class="footer-brandline">{E(CONFIG['brandLine'])}</p><p class="footer-motto">{E(CONFIG['motto'])}</p></div>
<div class="footer-bottom"><div><p class="footer-descriptor">{L('footer_system')}</p><p class="footer-disclaimer">{L('footer_disclaimer')}</p><small>© Residual Inertia | 余势</small></div>{controls}</div>
</div></footer>'''


def shell(title, content, section='', description=None, indexable=True, schema_nodes=(), record=None):
    full_workspace = ROUTE == 'factors/workspace/index.html'
    lang_attr = 'en' if LANG == 'en' else 'zh-CN'
    text = lambda zh, en: zh if LANG == 'zh' else en
    def nav_link(key, path, label):
        attrs = ' class="active" aria-current="page"' if section == key else ''
        return f'<a href="{url(path)}"{attrs}>{E(label)}</a>'
    def nav_group(label, items):
        active = any(section == key for key, _, _ in items)
        links = ''.join(nav_link(*item) for item in items)
        return f'<details class="nav-group{" is-current" if active else ""}"><summary>{E(label)}<span aria-hidden="true"><svg viewBox="0 0 16 16" width="12" height="12" fill="none"><path d="m4 6 4 4 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></span></summary><div class="nav-dropdown">{links}</div></details>'
    nav = '<div id="site-links" class="primary-navigation">' + nav_link('research', 'research/index.html', L('nav_research'))
    nav += nav_group(text('市场观察', 'Markets'), [
        ('overview', 'overview.html', text('市场概览', 'Market Overview')),
        ('global', 'global/index.html', L('nav_global')),
        ('market-watch', 'market-watch/index.html', text('市场追踪', 'Market Watch'))])
    nav += nav_link('factors', 'factors/index.html', text('因子查询', 'Factor Lens'))
    nav += nav_link('about', 'about.html', L('nav_about'))
    nav += f'<a class="mobile-signin" data-account-link data-login="{L("account_login")}" data-account="{L("account_label")}" href="{account_url("/auth/login?next=/account")}">{L("account_login")}</a></div>'
    menu = f'<button type="button" class="menu-trigger" aria-label="{text("导航菜单","Navigation menu")}" aria-expanded="false" aria-controls="site-links" hidden><svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><path d="M2 8H22"/><path d="M2 16H22"/></svg></button>'
    toggle_label = 'EN' if LANG == 'zh' else '中文'
    canonical = production_url(ROUTE, LANG)
    desc = description or CONFIG.get('description_en' if LANG == 'en' else 'description', CONFIG['description'])
    seo_title = title if section == 'home' else (title + (' | 余势' if '余势' not in title else '') if 'Residual Inertia' in title else title + ' · Residual Inertia | 余势')
    og_title = seo_title if section == 'home' else (title if 'Residual Inertia' in title else title + ' · Residual Inertia')
    article_meta = ''
    if record:
        article_meta = f'<meta name="author" content="{E(author_display(record))}"><meta property="article:published_time" content="{E(record["published"])}">'
        if record.get('updated'):
            article_meta += f'<meta property="article:modified_time" content="{E(record["updated"])}">'
    return f'''<!doctype html>
<html lang="{lang_attr}" data-account-origin="{E(ACCOUNT_ORIGIN)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="preload" href="{url('assets/brand/fonts/IBMPlexSans.woff2')}" as="font" type="font/woff2" crossorigin>
{f'<link rel="preload" href="{url("assets/brand/fonts/NotoSansSC.woff2")}" as="font" type="font/woff2" crossorigin>' if LANG == 'zh' else ''}
<title>{E(seo_title)}</title><meta name="description" content="{E(desc)}">
<meta name="robots" content="{'index, follow' if indexable else 'noindex, follow'}">
<link rel="canonical" href="{E(canonical)}"><meta property="og:title" content="{E(og_title)}">
<meta property="og:description" content="{E(desc)}"><meta property="og:type" content="{'article' if record else 'website'}"><meta property="og:url" content="{E(canonical)}">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{E(og_title)}"><meta name="twitter:description" content="{E(desc)}"><meta name="twitter:url" content="{E(canonical)}">{article_meta}
{structured_data(home=section == 'home', extra_nodes=schema_nodes) if indexable or schema_nodes else ''}
<link rel="icon" href="{url('favicon.ico')}?v={ICON_VERSION}" sizes="16x16 32x32 48x48 64x64 128x128 256x256" type="image/x-icon">
<link rel="icon" href="{url('assets/brand/favicon-48x48.png')}?v={ICON_VERSION}" sizes="48x48" type="image/png">
<link rel="icon" href="{url('assets/brand/android-chrome-192x192.png')}?v={ICON_VERSION}" sizes="192x192" type="image/png">
<link rel="icon" href="{url('assets/brand/android-chrome-512x512.png')}?v={ICON_VERSION}" sizes="512x512" type="image/png">
<link rel="icon" href="{url('assets/brand/favicon.svg')}?v={ICON_VERSION}" sizes="any" type="image/svg+xml">
<link rel="apple-touch-icon" href="{url('assets/brand/apple-touch-icon.png')}?v={ICON_VERSION}" sizes="180x180"><link rel="stylesheet" href="{url('assets/site.css')}?v={CSS_VERSION}">
{f'<link rel="stylesheet" href="{url("assets/home-intro.css")}?v={INTRO_VERSION}"><script defer src="{url("assets/home-intro.js")}?v={INTRO_VERSION}"></script>' if section == 'home' else ''}
{f'<link rel="stylesheet" href="{url("assets/market-watch.css")}?v={WATCH_VERSION}">' if section == 'market-watch' else ''}
<script defer src="{url('assets/account.js')}?v={ACCOUNT_VERSION}"></script>
<script defer src="{url('assets/site-motion.js')}?v={MOTION_VERSION}"></script>
{f'<script defer src="{url("assets/market-chart.js")}?v={CHART_VERSION}"></script>' if 'data-market-chart' in content else ''}
<script defer src="{url('assets/archive-browser.js')}?v={ARCHIVE_VERSION}"></script>
<link rel="stylesheet" href="{url('assets/edition.css')}?v={EDITION_VERSION}"><script defer src="{url('assets/edition.js')}?v={EDITION_VERSION}"></script>
</head><body id="top" data-section="{section}"{' data-article' if record else ''}{' class="global-page"' if section == 'global' else ' class="home-page"' if section == 'home' else ' class="factors-page"' if full_workspace else ' class="lens-page"' if section == 'factors' else ' class="research-page"' if section == 'research' else ''}>{home_intro() if section == 'home' else ''}<a class="skip" href="#main">{L('skip')}</a><header class="masthead"><div class="wrap header-inner">
{anchor('index.html', '<img src="'+url('assets/brand/RI-horizontal-white.svg')+'" alt="Residual Inertia | 余势" width="260" height="64">', 'brand')}
<nav aria-label="{L('nav_aria')}">{menu}{nav}<button type="button" class="site-search-toggle" data-site-search-open aria-label="{L('site_search')}" aria-haspopup="dialog" aria-controls="site-search-dialog" aria-expanded="false" hidden>{search_icon()}</button><a class="account-link" data-account-link data-login="{L('account_login')}" data-account="{L('account_label')}" data-manage="{L('account_label')}" href="{account_url("/auth/login?next=/account")}">{L('account_login')}</a><a class="lang-toggle" href="{E(other_lang_url())}">{toggle_label}</a></nav></div></header><main id="main" class="wrap{' global-main' if section == 'global' else ' factors-main' if full_workspace else ''}">{content}</main>
{site_search_dialog()}{footer(home=section == 'home')}{SMART_NAV_JS}</body></html>'''


def home_intro():
    headline = E(CONFIG["hero_en" if LANG == "en" else "hero"]).replace(", ", ",</span> <span>", 1)
    """A decorative, optional opening; the real homepage stays server-rendered."""
    text = lambda cn, en: cn if LANG == 'zh' else en
    # Animate the actual brand geometry, preserving its cut-out and proportions.
    symbol = (ROOT / 'assets/brand/RI-symbol-reverse.svg').read_text(encoding='utf-8')
    symbol = symbol.replace('role="img" aria-label="Residual Inertia | 余势"', 'class="intro-logo" aria-hidden="true" focusable="false"')
    symbol = symbol.replace('bar-cut', 'intro-bar-cut').replace('fill="#F2F2EB"', 'fill="currentColor"')
    symbol = symbol.replace('<rect ', '<rect class="intro-logo-bar" ')
    symbol = symbol.replace('<path fill="currentColor"', '<path class="intro-logo-arc" fill="currentColor"')
    return f'''<dialog class="home-intro" id="home-intro" data-home-intro aria-labelledby="intro-title" aria-describedby="intro-description">
<h2 class="intro-sr-only" id="intro-title">{text('Residual Inertia 余势 · 品牌开场', 'Residual Inertia · Introduction')}</h2>
<p class="intro-sr-only" id="intro-description">{text('短暂的品牌动画。可立即进入网站，或按 Escape 跳过。', 'A brief brand animation. Enter the website at any time, or press Escape to skip.')}</p>
<div class="intro-layout" aria-hidden="true"><div class="intro-wordmark"><strong>RESIDUAL<br>INERTIA<span> / 余势</span></strong><p>INVESTMENT RESEARCH<br>&amp; DECISION SYSTEMS</p></div>
<div class="intro-center"><p class="intro-access mono"><span data-intro-access data-text="OBSERVE. RESEARCH. DECIDE."></span><span class="intro-caret"></span></p>
<div class="intro-brand-stage"><div class="intro-mark"><svg class="intro-orbits" viewBox="0 0 360 360" fill="none"><circle class="intro-orbit-outer" cx="180" cy="180" r="156" pathLength="1"/><circle class="intro-orbit-inner" cx="180" cy="180" r="132" pathLength="1"/><path class="intro-axis" d="M180 12v20m0 296v20M12 180h20m296 0h20"/><g class="intro-orbit-dot"><circle cx="180" cy="24" r="3" fill="currentColor" stroke="none"/></g></svg>{symbol}<p class="intro-mark-caption">RESIDUAL INERTIA</p></div>
<div class="intro-research"><p class="intro-status mono"><span class="intro-status-dot"></span><span data-intro-status data-text="{text('独立研究 · 从简出发', 'INDEPENDENT RESEARCH')}"></span></p><p>{text('Residual Inertia | 余势', 'Residual Inertia')}</p><span class="intro-research-rule"></span></div></div>
<div class="intro-welcome"><p class="intro-welcome-label">RESIDUAL INERTIA{ ' / 余势' if LANG == 'zh' else ''}</p><p class="intro-headline"><span>{headline}</span></p><p class="intro-welcome-caption">{text('独立投资研究与决策系统', 'Independent Investment Research &amp; Decision Systems')}</p></div></div>
<div class="intro-foot"><div class="intro-steps"><span data-intro-step="observe"><i>01</i>{text('观察', 'OBSERVE')}</span><span data-intro-step="research"><i>02</i>{text('研究', 'RESEARCH')}</span><span data-intro-step="decide"><i>03</i>{text('决策', 'DECIDE')}</span></div><p>What remains persists.</p></div></div>
<button type="button" class="intro-enter action-link" data-intro-skip autofocus>{action_content(text('进入网站', 'Enter website'))}</button>
</dialog>'''


def search_icon():
    return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/></svg>'


def site_search_dialog():
    tabs = ''.join('<button type="button" data-site-search-kind="' + key + '" aria-pressed="' + ('true' if key == 'all' else 'false') + '">' + L('search_' + key) + '<span class="mono" data-site-search-count></span></button>' for key in ('all', 'research', 'snapshots', 'pages'))
    return ('<dialog class="site-search-dialog" id="site-search-dialog" data-site-search data-source="' + url('assets/search-' + LANG + '.json') + '?v=SITE_SEARCH_INDEX_VERSION" aria-labelledby="site-search-title"><div class="wrap site-search-inner">'
            + '<div class="site-search-heading"><h2 id="site-search-title">' + L('site_search') + '</h2><button type="button" class="dialog-close" data-dialog-close aria-label="' + L('dialog_close') + '">×</button></div>'
            + '<div class="site-search-field">' + search_icon() + '<label class="sr-only" for="site-search-input">' + L('site_search') + '</label><input type="search" id="site-search-input" data-search-input placeholder="' + E(L('site_search_hint')) + '" autocomplete="off"><button type="button" class="search-clear" data-search-clear hidden>' + L('search_clear') + '</button></div>'
            + '<div class="site-search-tools"><nav class="site-search-kinds" aria-label="' + L('site_search_scope') + '">' + tabs + '</nav><p class="search-status" data-search-status role="status" aria-live="polite" data-count-label="' + E(L('search_results')) + '" data-explore="' + E(L('search_explore')) + '" data-loading="' + E(L('search_loading')) + '" data-error="' + E(L('search_error')) + '"></p></div>'
            + '<div class="site-search-scroll" data-site-search-scroll><ul class="site-search-results" data-site-search-results></ul><p class="search-empty" data-search-empty hidden>' + L('search_empty') + '</p><button type="button" class="action-link" data-search-retry hidden>' + L('search_retry') + '</button></div>'
            + '<nav class="search-pagination" data-search-pagination hidden aria-label="' + L('research_pagination') + '"><button type="button" class="action-link" data-search-previous>' + action_content(L('research_previous')) + '</button><span class="mono" data-search-page data-page-label="' + E(L('search_page_status')) + '"></span><button type="button" class="action-link" data-search-next>' + action_content(L('research_next')) + '</button></nav></div></dialog>')


def write(route, title, render, section='', description=None, indexable=True, translated=True, record=None, snapshot=None, archive_snapshots=None, archive_research=None):
    global ROUTE
    destination = route if route.endswith('index.html') or route == '404.html' else route[:-5] + '/index.html'
    ROUTE = destination
    p = out_dir() / destination
    p.parent.mkdir(parents=True, exist_ok=True)
    nodes = []
    breadcrumb = breadcrumb_node(title, record)
    if breadcrumb:
        nodes.append(breadcrumb)
    if record:
        nodes.extend(research_nodes(record))
    if snapshot:
        nodes.extend(snapshot_nodes(snapshot))
    if archive_snapshots:
        origin = 'https://' + CONFIG['domain'] + '/'
        nodes.append({'@type': 'Dataset', '@id': origin + 'overview/#daily-snapshots-dataset',
                      'name': 'Residual Inertia Daily Market Snapshots',
                      'description': L('ov_archive_intro').format(len(archive_snapshots)),
                      'url': production_url(destination, LANG) + '#daily-snapshots',
                      'creator': {'@id': origin + '#organization'},
                      'publisher': {'@id': origin + '#organization'},
                      'temporalCoverage': archive_snapshots[0]['observationDate'] + '/' + archive_snapshots[-1]['observationDate'],
                      'inLanguage': 'en' if LANG == 'en' else 'zh-CN'})
    if section == 'about':
        nodes.append({'@type': 'AboutPage', '@id': production_url(destination, LANG),
                      'url': production_url(destination, LANG),
                      'about': [{'@id': 'https://' + CONFIG['domain'] + '/#organization'},
                                {'@id': 'https://' + CONFIG['domain'] + '/#taiyang-feng'}],
                      'mainEntity': {'@id': 'https://' + CONFIG['domain'] + '/#taiyang-feng'}})
    origin = 'https://' + CONFIG['domain'] + '/'
    if archive_research is not None:
        canonical = production_url(destination, LANG)
        nodes.extend([{'@type': 'CollectionPage', '@id': canonical, 'url': canonical, 'name': title,
                       'publisher': {'@id': origin + '#organization'}, 'isPartOf': {'@id': origin + '#website'},
                       'mainEntity': {'@id': canonical + '#reports'}},
                      {'@type': 'ItemList', '@id': canonical + '#reports',
                       'itemListElement': [{'@type': 'ListItem', 'position': i,
                                            'item': {'@id': production_url('research/' + r['slug'] + '/index.html', LANG) + '#article',
                                                     'url': production_url('research/' + r['slug'] + '/index.html', LANG),
                                                     'name': rfield(r, 'title')}} for i, r in enumerate(archive_research, 1)]}])
    if section == 'global':
        nodes.extend([{'@type': 'WebPage', '@id': production_url(destination, LANG),
                       'url': production_url(destination, LANG), 'name': title,
                       'isPartOf': {'@id': origin + '#website'},
                       'publisher': {'@id': origin + '#organization'},
                       'mainEntity': {'@id': 'https://global.residualinertia.com/#application'}},
                      {'@type': 'WebApplication', '@id': 'https://global.residualinertia.com/#application',
                       'name': 'Global Pulse', 'alternateName': '全球态势',
                       'url': 'https://global.residualinertia.com/',
                       'creator': {'@id': origin + '#organization'}, 'description': L('global_intro')}])
    if destination == 'overview/index.html':
        nodes.append({'@type': 'WebPage', '@id': production_url(destination, LANG),
                      'name': title, 'url': production_url(destination, LANG),
                      'isPartOf': {'@id': origin + '#website'},
                      'publisher': {'@id': origin + '#organization'},
                      'mainEntity': {'@id': origin + 'overview/#daily-snapshots-dataset'},
                      'relatedLink': production_url('global/index.html', LANG)})
    p.write_text(shell(title, render(), section, description, indexable=indexable, schema_nodes=nodes, record=record), encoding='utf-8')
    PATHS.append(destination)
    ALL_PAGES.append((LANG, destination))
    PAGE_SEO[(LANG, destination)] = {'indexable': indexable, 'translated': translated}
    if destination != route:
        redirect(route, url(destination), title)


def redirect(route, target, title):
    lang_attr = 'en' if LANG == 'en' else 'zh-CN'
    p = out_dir() / route
    p.parent.mkdir(parents=True, exist_ok=True)
    origin = 'https://' + CONFIG['domain']
    canonical = (target if target.startswith(origin + '/') else origin + target).split('#')[0]
    p.write_text(f'''<!doctype html><html lang="{lang_attr}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)} · 余势</title>
<meta name="robots" content="noindex, follow">
<meta http-equiv="refresh" content="0;url={E(target)}"><link rel="canonical" href="{E(canonical)}">
</head><body><h1>{E(title)}</h1><p>{L('redirect_text')}<a href="{E(target)}">{L('redirect_continue')}</a></p></body></html>''', encoding='utf-8')


def head(kicker, title, text=''):
    return f'<div class="pagehead"><p class="eyebrow">{E(kicker)}</p><h1>{E(title)}</h1><p class="lede">{E(text)}</p></div>'


def cover():
    headline = E(CONFIG['hero_en' if LANG == 'en' else 'hero']).replace(', ', ',</span> <span>', 1)
    return f'''<section class="frontispiece" id="hero" aria-label="Residual Inertia">
<div class="lead-copy"><p class="lead-label">{L('cover_system')}</p>
<h1><span>{headline}</span></h1>
<div class="lead-actions">{anchor('research/index.html', E(L('cover_read')), 'edition-button')}{anchor('overview.html', E(L('cover_overview')), 'edition-button')}</div>
</div>{ribbon()}</section>'''


def homepage(latest, research):
    text = lambda zh, en: zh if LANG == 'zh' else en
    featured = sorted(research, key=lambda r: r['published'], reverse=True)[:3]
    content = cover()
    if featured:
        cards = []
        for i, r in enumerate(featured):
            title = E(rfield(r, 'title'))
            summary = f'<p class="home-story-summary">{E(rfield(r, "summary"))}</p>' if i == 0 else ''
            image = report_image(r, eager=True) if i == 0 else ''
            cards.append(f'<article class="home-story{" home-story-lead" if i == 0 else ""}"><a href="{url("research/"+r["slug"]+".html")}">{image}<div class="home-story-copy"><div class="home-story-meta"><span>{E(category_label(r["category"]))}</span><time datetime="{E(r["published"])}">{E(r["published"])}</time></div><h3>{title}</h3>{summary}</div></a></article>')
        content += f'<section class="home-editorial" aria-labelledby="featured-title"><div class="editorial-heading"><h2 id="featured-title">{text("最新观点", "Latest insights")}</h2>{action_link("research/index.html", text("全部观点", "All insights"))}</div><div class="home-stories">{"".join(cards)}</div></section>'
    m = latest['market']
    series = json.loads((ROOT/'content/market/regime-history.json').read_text(encoding='utf-8'))
    mini = sparkline(series['points'], m['regimeDate'], LANG)
    content += f'''<section class="reading-strip" aria-labelledby="home-market-title"><a href="{url("overview.html")}"><div><h2 id="home-market-title">{text('市场观察', 'Market snapshot')}</h2><time datetime="{E(m["regimeDate"])}">{shortdate(m["regimeDate"])}</time></div><div class="strip-regime"><span>{text('市场状态', 'Market regime')}</span><strong class="tone-{score_tone(m['regimeScore'])}">{E(state_label(m['regimeState']))}</strong></div><div class="strip-score"><span>{text('风险评分', 'Risk score')}</span><strong>{number(m['regimeScore'])}<small> / 100</small></strong></div>{mini}</a></section>'''
    tools = [
        ('factors/index.html', text('因子查询', 'Factor Lens'), text('查询公司画像、因子评分与历史排名。', 'Compare company profiles, factor scores and rankings over time.')),
        ('market-watch/index.html', text('市场追踪', 'Market Watch'), text('追踪内部人交易与交割失败披露。', 'Track insider trades and failures to deliver.')),
        ('global/index.html', text('全球态势', 'Global Pulse'), text('从地图观察全球事件与航运变化。', 'Map global events and changes in shipping activity.'))]
    tool_icons = [
        '<path d="M4 28V18h6v10m7 0V10h6v18m7 0V3h6v25"/>',
        '<path d="M2 25l9-11 8 5L31 4m-1 15h7M33.5 15.5v7"/><circle cx="10" cy="14" r="3"/>',
        '<circle cx="20" cy="16" r="14"/><ellipse cx="20" cy="16" rx="7" ry="14"/><path d="M6 16h28M9 7h22M9 25h22"/>']
    entries = ''.join(f'<a href="{url(route)}"><svg class="tool-mark" viewBox="0 0 40 32" aria-hidden="true">{icon}</svg><h3>{E(title)}</h3><p>{E(desc)}</p></a>' for (route, title, desc), icon in zip(tools, tool_icons))
    content += f'<section class="home-tools" aria-labelledby="home-tools-title"><h2 id="home-tools-title">{text("研究与观察工具", "Research tools")}</h2><div>{entries}</div></section>'
    content += f'<section class="home-about"><h2>{text("关于余势", "About Residual Inertia")}</h2><div><p>{text("以市场观察、实证研究与可验证的方法，建立独立的投资研究与决策系统。", "We study financial markets with data and build tools to test how investment ideas hold up over time.")}</p>{action_link("about.html", text("了解我们", "Our approach"))}</div></section>'
    return content


def principles():
    items = [
        ('Evidence', L('principle_evidence'), L('principle_evidence_desc')),
        ('Simplicity', L('principle_simplicity'), L('principle_simplicity_desc')),
        ('System', L('principle_system'), L('principle_system_desc')),
        ('Independence', L('principle_independence'), L('principle_independence_desc')),
    ]
    def card(en, cn, text):
        return f'<div><h3>{E(cn if LANG == "zh" else en)}</h3><p>{E(text)}</p></div>'
    return '<section class="principles" id="principles" aria-labelledby="principles-title"><h2 id="principles-title">' + L('principles_title') + '</h2><div class="principle-grid">' + ''.join(card(*item) for item in items) + '</div></section>'


def metrics(s):
    m = s['market']
    specs = [(L('m_risk'), m['riskLevel'], L('m_risk_d'), m['signalDate']),
             (L('m_state'), state_label(m['regimeState']), f"{L('score_label')} {number(m['regimeScore'])} / 100", m['regimeDate']),
             (L('m_target'), number(m['targetExposure'], True), L('m_target_d'), m['signalDate']),
             (L('m_breadth'), number(m['breadth'], True), L('m_breadth_d'), m['breadthDate'])]
    return '<div class="metrics">' + ''.join(f'<section class="metric"><p>{E(label)}</p><strong>{E(value)}</strong><span class="{"score-value tone-" + score_tone(m["regimeScore"]) if i == 1 else ""}">{E(detail)}</span><small>{L("data_as_of")} {shortdate(asof)}</small></section>' for i, (label, value, detail, asof) in enumerate(specs)) + '</div>'


def pillars(s):
    rows = ''
    for p in s['market'].get('pillars', []):
        score = p.get('score')
        width = min(100, max(0, score)) if isinstance(score, (int, float)) and math.isfinite(score) else 0
        tone = 'tone-' + score_tone(score)
        label = p['name'] if LANG == 'en' else PILLAR_ZH.get(p['name'], p['name'])
        rows += f'<div class="pillar"><div><span>{E(label)}</span><span>{E(state_label(p["state"]))} <b>{number(score)}</b></span></div><div class="track"><span class="{tone}" style="width:{width:.4f}%"></span></div></div>'
    return f'<section class="panel"><div class="section-title"><h2>{L("pillars_title")}</h2><span class="mono">/ 100</span></div>{rows}<p class="caption">{L("pillars_caption")}</p></section>'


def history_chart(snapshots, embedded=False):
    history = json.loads((ROOT/'content/market/regime-history.json').read_text(encoding='utf-8'))
    usable = history['points']
    start = date.fromisoformat(history['windowStart']).toordinal()
    end = date.fromisoformat(history['windowEnd']).toordinal()
    latest = usable[-1]
    states = [('constructive', '建设性', 0, 35), ('neutral', '中性', 35, 50),
              ('caution', '谨慎', 50, 65), ('defensive', '防御', 65, 80), ('stress', '压力', 80, 100)]
    x = lambda day: 40 + (date.fromisoformat(day).toordinal()-start)/max(end-start,1)*1140
    y = lambda score: 266-score*2.42
    points = ' '.join(f'{"M" if i == 0 or p.get("breakBefore") else "L"}{x(p["date"]):.2f},{y(p["score"]):.2f}' for i, p in enumerate(usable))
    bands = ''.join(f'<rect class="market-band tone-{tone}" x="40" y="{y(hi)}" width="1140" height="{(hi-lo)*2.42}"/>' for tone, _, lo, hi in states)
    grid = ''.join(f'<line x1="40" y1="{y(v)}" x2="1180" y2="{y(v)}"/><text x="30" y="{y(v)+4}" text-anchor="end">{v}</text>' for v in [0, 35, 50, 65, 80, 100])
    ticks = ''.join(f'<text x="{x(date(yr,1,1).isoformat())}" y="292" text-anchor="middle">{yr}</text>' for yr in range(date.fromordinal(start).year+1, date.fromordinal(end).year+1))
    svg = f'<svg class="market-svg" viewBox="0 0 1200 300" preserveAspectRatio="none" role="img" aria-labelledby="history-title history-desc"><title id="history-title">{L("chart_svg_title")}</title><desc id="history-desc">{history["windowStart"]} — {history["windowEnd"]}, {len(usable)} {L("chart_caption_suffix")}</desc><g data-chart-bands>{bands}</g><g class="market-grid" data-chart-grid>{grid}</g><path class="market-series" data-chart-series d="{points}"/><g data-chart-ticks>{ticks}</g><circle class="market-endpoint tone-{score_tone(latest["score"])}" data-chart-endpoint cx="{x(latest["date"])}" cy="{y(latest["score"])}" r="4"/><g data-chart-cursor hidden><line class="market-cursor"/><circle r="4"/></g></svg>'
    zh = LANG == 'zh'
    text = lambda cn, en: cn if zh else en
    buttons = ''.join(f'<button type="button" data-chart-range="{months}" aria-pressed="{"true" if months == 60 else "false"}">{label}</button>' for months, label in [(1,text('近 1 月','1M')), (6,text('近半年','6M')), (12,text('近 1 年','1Y')), (60,text('近 5 年','5Y'))])
    legend = ''.join(f'<li class="tone-{tone}"><i aria-hidden="true"></i>{E(state_label(state))}<span>{"≥80" if lo == 80 else "<35" if lo == 0 else str(lo)+"–<"+str(hi)}</span></li>' for tone, state, lo, hi in states)
    payload = json.dumps({'windowStart':history['windowStart'], 'windowEnd':history['windowEnd'],
                          'points':[dict(p, label=state_label(p['state'])) for p in usable],
                          'rangeLabel':text('所选范围','Selected range'), 'countLabel':text('个数据点','data points'),
                          'scoreLabel':text('综合分数','Composite score')}, ensure_ascii=False, separators=(',',':')).replace('<','\\u003c')
    return f'''<div class="market-panel" data-market-chart>
<div class="market-toolbar"><div class="market-latest"><span>{text('历史序列最新值','Latest in history')}</span><strong class="score-value tone-{score_tone(latest['score'])}">{number(latest['score'])}<small> / 100</small></strong><span class="market-status score-value tone-{score_tone(latest['score'])}">{E(state_label(latest['state']))}</span><time class="mono" datetime="{latest['date']}">{latest['date']}</time></div><div class="market-ranges" data-chart-controls hidden role="group" aria-label="{text('图表时间范围','Chart time range')}">{buttons}</div></div>
<div class="market-plot">{svg}<div class="market-tooltip" data-chart-tooltip hidden></div></div>
<div class="market-browse" data-chart-controls hidden><label for="market-day">{text('逐日查看','Explore by date')}</label><input id="market-day" data-chart-slider type="range" min="0" max="{len(usable)-1}" value="{len(usable)-1}" aria-label="{text('用方向键查看历史日期和分数','Use arrow keys to explore historical dates and scores')}"><output data-chart-readout for="market-day" aria-live="polite"></output></div>
<ul class="market-legend" aria-label="{L('score_ranges')}">{legend}</ul>
<p class="market-window mono" data-chart-window>{history['windowStart']} — {history['windowEnd']} · {len(usable)} {text('个数据点','data points')}</p><p class="market-source">{text('来源：市场研究 Dashboard 历史序列。滚动 5 年；分数越高，越需要关注。色带按原始分数区间划分。','Source: Market Research Dashboard historical series. Rolling 5-year window; higher scores warrant more attention. Bands use raw score thresholds.')}</p>
<p class="market-source">{text('同版估算输入历史；休市日正常连线，缺失交易日数据才断线。不填补分数、不拼接旧版历史。','History uses the same estimate-input model. Lines span market closures; missing trading-session observations remain gaps. No scores are filled or older model versions spliced in.') if history.get('modelVersion') else ''}</p><script type="application/json" data-chart-data>{payload}</script></div>'''


def snapshot_rows(snapshots, limit=None):
    rows = []
    for s in list(reversed(snapshots))[:limit]:
        m = s['market']
        rows.append(f'<tr><td>{anchor("snapshots/"+s["observationDate"]+".html", E(s["observationDate"]), "mono")}</td><td>{E(m["riskLevel"])}</td><td>{E(state_label(m["regimeState"]))}</td><td class="numeric score-value tone-{score_tone(m["regimeScore"])}">{number(m["regimeScore"])}</td><td class="numeric">{number(m["breadth"],True)}</td><td>{shortdate(m["signalDate"])}</td></tr>')
    return '<div class="table-scroll" tabindex="0" role="region" aria-label="Daily snapshots"><table><thead><tr><th>observation</th><th>risk</th><th>state</th><th class="numeric">score</th><th class="numeric">breadth</th><th>signal</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>'


def overview_pillars(s):
    items = []
    for p in s['market'].get('pillars', []):
        score = p.get('score')
        width = min(100, max(0, score)) if isinstance(score, (int, float)) and math.isfinite(score) else 0
        tone = 'tone-' + score_tone(score)
        label = p['name'] if LANG == 'en' else PILLAR_ZH.get(p['name'], p['name'])
        items.append(f'<div class="overview-pillar"><div class="pillar-label"><span>{E(label)}</span><span>{E(state_label(p["state"]))}</span></div><div class="pillar-track"><span class="{tone}" style="width:{width:.4f}%"></span></div><div class="pillar-value score-value {tone}">{number(score)}</div></div>')
    return '<div class="overview-pillar-grid">' + ''.join(items) + '</div>'


def overview_snapshot_list(snapshots):
    items = []
    for s in reversed(snapshots):
        m = s['market']
        items.append(f'<li class="snapshot-item"><a href="{url("snapshots/"+s["observationDate"]+".html")}"><time datetime="{E(s["observationDate"])}" class="snapshot-date mono">{E(s["observationDate"])}</time><span class="snapshot-state">{E(state_label(m["regimeState"]))}</span><span class="snapshot-score mono score-value tone-{score_tone(m["regimeScore"])}">{number(m["regimeScore"])}</span><span class="snapshot-link">{L("snapshot_view")}</span></a></li>')
    result = '<ul class="snapshot-list">' + ''.join(items[:6]) + '</ul>'
    if len(items) > 6:
        label = L('archive_older') + f' · {len(items)-6}'
        result += '<div data-snapshot-archive>'
        result += '<button type="button" class="action-link archive-open" data-archive-open aria-haspopup="dialog" aria-controls="snapshot-archive-dialog" hidden>' + action_content(label) + '</button>'
        # Keep every archive link accessible when JavaScript or native dialogs are unavailable.
        result += '<details class="archive-more" data-archive-fallback><summary>' + label + '</summary><ul class="snapshot-list">' + ''.join(items[6:]) + '</ul></details>'
        result += '<dialog class="archive-dialog" id="snapshot-archive-dialog" data-archive-dialog aria-labelledby="archive-dialog-title"><div class="archive-dialog-header"><h2 id="archive-dialog-title">' + L('archive_older') + '</h2><button type="button" class="dialog-close" data-archive-close aria-label="' + L('dialog_close') + '">×</button></div>'
        result += search_control('archive', L('archive_search'), L('archive_search_hint'))
        result += '<p class="search-status" data-search-status role="status" aria-live="polite" data-count-label="' + E(L('search_results')) + '"></p><div class="archive-dialog-scroll" data-archive-scroll><p class="search-empty" data-search-empty hidden>' + L('search_empty') + '</p></div></dialog></div>'
    return result


def search_control(key, label, placeholder):
    return '<div class="archive-search-control"><label for="' + key + '-search">' + E(label) + '</label><div class="archive-search-field"><input type="search" id="' + key + '-search" data-search-input placeholder="' + E(placeholder) + '" autocomplete="off"><button type="button" class="search-clear" data-search-clear hidden>' + L('search_clear') + '</button></div></div>'


def reading_route(s):
    return 'market/latest.html' if s.get('kind') == 'current' else 'snapshots/' + s['observationDate'] + '.html'


def latest_reading(snapshots):
    archived = snapshots[-1]
    path = ROOT/'content/market/latest.json'
    if not path.exists():
        return archived
    current = json.loads(path.read_text(encoding='utf-8'))
    if all(current['market'][key][:10] >= archived['market'][key][:10] for key in ('regimeDate', 'signalDate', 'breadthDate')):
        return current
    return archived


def overview_reading(s, *, on_detail=False):
    m = s['market']
    tone = 'tone-' + score_tone(m['regimeScore'])
    as_of = shortdate(m['regimeDate'])
    current = s.get('kind') == 'current'
    if current:
        stamp = datetime.fromisoformat(s['capturedAt'].replace('Z', '+00:00'))
        formatted = stamp.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M UTC') if stamp.tzinfo else stamp.strftime('%Y-%m-%d %H:%M')
        status = f'{L("updated_label")} <time datetime="{E(s["capturedAt"])}" title="{E(s["capturedAt"])}">{formatted}</time>'
    else:
        status = E(s['observationDate']) + ' ' + L('archived_label')
    rollup = '' if on_detail else action_link(reading_route(s), L('current_read') if current else L('read_full'))
    breadth_date = shortdate(m['breadthDate'])
    breadth_date = ' · ' + breadth_date if breadth_date != as_of else ''
    return f'''<section class="reading-card {tone}">
<div class="reading-main"><p class="eyebrow">{L('reading_eyebrow')}</p><h2 class="reading-state">{E(state_label(m["regimeState"]))}</h2>
<p class="reading-posture">{L('m_breadth')} <b>{number(m['breadth'], True)}</b>{breadth_date}</p>
<p class="reading-caption">{L("composite_cutoff")} <time datetime="{as_of}">{as_of}</time></p></div>
<div class="reading-score"><span class="score-label">{L("score_label")}</span><div><span class="mono score-value">{number(m['regimeScore'])}</span><small> / 100</small></div></div>
<div class="reading-foot"><span>{status}</span>{rollup}</div></section>'''


def report_image(report, eager=False):
    variant = report_variant(report)
    subject = {'weekly':'mountain', 'monthly':'topography', 'personal':'topography', 'fomc':'policy'}[variant]
    if not eager:
        photo, drawing = artwork(variant, report.get('dataThrough'), report['slug'])
        if drawing:
            return f'<div class="story-art story-art-{variant} graphic" aria-hidden="true">{drawing}</div>'
        subject = photo or subject
    src = url(f'assets/brand/research-cover-{subject}.jpg')
    loading = 'eager' if eager else 'lazy'
    return f'<div class="story-art story-art-{variant}" aria-hidden="true"><img src="{src}" alt="" loading="{loading}" decoding="async" width="800" height="500"></div>'


def published_cover(r, title):
    """Keep the original cover artwork, titles and series badges in the archive."""
    labels = {'专题研究': ('专题研究','Thematic Research'), 'FOMC研究': ('FOMC 政策研究','FOMC Policy Research')}
    label = labels.get(r['category'])
    category = label[1 if LANG == 'en' else 0] if label else category_label(r['category'])
    variant = report_variant(r)
    series = {'weekly':'WEEKLY REVIEW','monthly':'MONTHLY LETTER','personal':'THEMATIC RESEARCH','fomc':'POLICY / FOMC'}[variant]
    issue, separator, cover_title = title.partition(': ' if LANG == 'en' else '：')
    if not separator:
        issue, cover_title = '', title
    identity = r.get('researchId', '')
    if not identity and r.get('ssrnUrl'):
        match = re.search(r'abstract_id=(\d+)', r['ssrnUrl'])
        identity = 'SSRN / ' + match[1] if match else 'SSRN'
    if r.get('dataThrough'):
        date_note = L('data_through') + ' ' + r['dataThrough']
    else:
        date_note = (r.get('dateLabel_en', L('published_at')) if LANG == 'en' else r.get('dateLabel', L('published_at'))) + ' ' + r['published']
    return f'''<div class="report-cover report-cover-{variant}">
<div class="report-cover-top"><span class="report-brand">Residual Inertia | 余势</span><span class="report-category">{E(category)}</span></div>
<div class="report-title-block"><p class="report-series">{series}</p>{('<p class="report-issue">'+E(issue)+'</p>') if issue else ''}<h3>{E(cover_title)}</h3></div>
<div class="report-cover-bottom"><span class="mono">{E(identity)}</span><span>{E(date_note)}</span></div></div>'''


def research_cards(research, *, archive=False):
    cards = []
    for r in research:
        title = rfield(r, 'title')
        summary = rfield(r, 'summary')
        assert collection(r) in COLLECTIONS, 'Unknown research collection'
        series = category_label(r['category'])
        cutoff = r.get('dataThrough')
        publication_date = f'<time datetime="{E(r["published"])}">{E(r["published"])}</time>'
        stamp = f'<span class="story-cutoff">{L("data_through")} {E(cutoff)}</span>' if cutoff and cutoff != r['published'] else ''
        cards.append(f'''<article class="research-card report-card">
<a class="report-card-link" href="{url("research/"+r["slug"]+".html")}" aria-label="{E(title)}">
{published_cover(r, title) if archive else report_image(r)}
<div class="story-meta"><span>{E(series)}</span>{publication_date}</div>
<div class="insight-copy"><h3>{E(title)}</h3><p class="insight-excerpt">{E(summary)}</p></div>
<div class="insight-byline"><span>{E(author_display(r))}</span>{stamp}{publication_date if archive else ''}</div>
</a></article>''')
    return '<div class="research-grid">' + ''.join(cards) + '</div>'


COLLECTIONS = {
    'market': ('col_market', 'col_market_label', 'col_market_desc'),
    'personal': ('col_personal', 'col_personal_label', 'col_personal_desc'),
    'fomc': ('col_fomc', 'col_fomc_label', 'col_fomc_desc'),
}


def collection(r):
    return r.get('collection', 'market' if r['category'] in ('周报', '月报') else 'personal')


def report_variant(r):
    if r['category'] == '周报':
        return 'weekly'
    if r['category'] == '月报':
        return 'monthly'
    return 'fomc' if collection(r) == 'fomc' else 'personal'


def research_navigation(research, active='all'):
    items = [('all', 'research/index.html', L('research_all'), len(research))]
    items += [(key, f'research/{key}/index.html', L('col_'+key), sum(report_variant(r) == key for r in research)) for key in ('weekly','monthly','personal','fomc')]
    items = [item for item in items if item[-1] or item[0] in (active, 'all')]
    links = ''.join(f'<a class="filter-{key}" href="{url(route)}"' + (' aria-current="page"' if key == active else '') + f'>{E(label)}<span class="mono">{count}</span></a>' for key, route, label, count in items)
    return f'<div class="library-bar"><nav class="research-filter" aria-label="{L("research_categories")}">{links}</nav></div>'


RESEARCH_PAGE_SIZE = 6


def research_page_count(reports):
    return max(1, (len(reports) + RESEARCH_PAGE_SIZE - 1) // RESEARCH_PAGE_SIZE)


def research_page_route(base, page):
    return f'{base}/index.html' if page == 1 else f'{base}/page/{page}/index.html'


def research_library(reports, page=1, base='research', empty=''):
    total_pages = research_page_count(reports)
    assert 1 <= page <= total_pages, 'Invalid research page'
    start = (page - 1) * RESEARCH_PAGE_SIZE
    body = '<section class="research-library" aria-label="' + L('research_title') + '">' + (research_cards(reports[start:start + RESEARCH_PAGE_SIZE], archive=True) if reports else empty)
    if total_pages > 1:
        def page_link(number, label, cls=''):
            return f'<a class="{cls}" href="{url(research_page_route(base, number))}" aria-label="{E(L("research_page_label").format(number))}"' + (' aria-current="page"' if number == page else '') + f'>{label}</a>'
        previous = page_link(page - 1, L('research_previous'), 'research-page-direction') if page > 1 else f'<span class="research-page-direction" aria-disabled="true">{L("research_previous")}</span>'
        following = page_link(page + 1, L('research_next'), 'research-page-direction') if page < total_pages else f'<span class="research-page-direction" aria-disabled="true">{L("research_next")}</span>'
        numbers = sorted({1, total_pages} | set(range(max(1, page - 2), min(total_pages, page + 2) + 1)))
        links = []
        for i, number in enumerate(numbers):
            if i and number > numbers[i - 1] + 1:
                links.append('<span class="research-page-gap" aria-hidden="true">…</span>')
            links.append(page_link(number, str(number)))
        body += f'<div class="research-pagination"><p class="caption">{L("research_page_range").format(start + 1, min(start + RESEARCH_PAGE_SIZE, len(reports)), len(reports))}</p><nav aria-label="{L("research_pagination")}">{previous}<div class="research-page-numbers">' + ''.join(links) + f'</div>{following}</nav></div>'
    return body + '</section>'


def insight_header(research, key='all'):
    title = L('research_head') if key != 'market' else L('col_market')
    return f'<div class="section-head insight-head"><h1>{E(title)}</h1>{view_switch(LANG)}</div>' + research_navigation(research, key)


def research_landing(research, page=1):
    body = insight_header(research)
    body += f'<p class="library-actions"><a class="report-import" data-import-report href="{account_url("/auth/login?next=/research/manage")}" hidden>{L("import_report")}</a></p>'
    body += research_library(research, page)
    if page == 1:
        items = []
        for key in ('weekly', 'monthly', 'personal', 'fomc', 'scholarly'):
            scholarly = key == 'scholarly'
            reports = [r for r in research if (bool(external_publications(r)) if scholarly else report_variant(r) == key)]
            if not reports:
                continue
            latest = max(reports, key=lambda r: r.get('dataThrough') or r['published'])
            route = 'research/personal/index.html#scholarly-research' if scholarly else 'research/' + key + '/index.html'
            label, desc = (L('scholarly_label'), L('scholarly_desc')) if scholarly else (L('col_' + key), L('col_' + key + '_desc'))
            latest_link = action_link('research/' + latest['slug'] + '.html', rfield(latest, 'title')) if latest else L('empty_text')
            byline = ('<br><span class="caption">' + L('author_label') + author_links(latest) + '</span>') if latest else ''
            items.append('<li><h3>' + action_link(route, label) + '</h3><p>' + E(desc) + '</p>' + latest_link + byline + '</li>')
        body += '<details class="archive-more" id="research-directions"><summary>' + L('hub_directions') + '</summary><ul class="action-list research-directions">' + ''.join(items) + '</ul></details>'
    return body


def research_folders(research):
    cards = []
    for i, (key, (tkey, lkey, dkey)) in enumerate(COLLECTIONS.items(), 1):
        count = sum(collection(r) == key for r in research)
        status = f'{count} {L("reports_count")}' if count else L('reports_pending')
        cards.append(anchor(f'research/{key}/index.html', f'<span class="folder-tab mono">0{i} / {L(lkey)}</span><h2>{L(tkey)}</h2><p>{L(dkey)}</p><div class="folder-foot"><span>{status}</span><span>{L("open_folder")}</span></div>', 'folder-card'))
    return '<div class="folder-grid">' + ''.join(cards) + '</div>'


def about(research=()):
    works = []
    for report in research:
        publications = external_publications(report)
        if publications and any(a['@id'].endswith('#taiyang-feng') for a in research_authors(report)):
            works.append('<li>' + action_link('research/' + report['slug'] + '.html', rfield(report, 'title')) + '<p class="caption">' + E(author_display(report)) + '</p></li>')
    works_markup = ('<div class="founder-works"><h3>' + L('founder_works') + '</h3><ul class="action-list publication-list">' + ''.join(works) + '</ul></div>') if works else ''
    founder_intro = f'''<section class="founder-section" id="founder" aria-labelledby="founder-title">
<div class="founder-card">
<div class="founder-flip-card" role="button" tabindex="0" aria-pressed="false" aria-label="{L('founder_card_label')}">
<div class="founder-flip-inner">
<div class="founder-flip-front">
<img src="{url('assets/brand/RI-symbol-reverse.svg')}" alt="Residual Inertia" width="120" height="85">
</div>
<div class="founder-flip-back">
<img src="{url('assets/brand/founder-sunny.jpg')}" alt="{E(CONFIG['founder'])} {L('founder_portrait')}" width="320" height="400">
</div>
</div>
</div>
<div class="founder-bio">
<p class="eyebrow">{L('founder_eyebrow')}</p>
<h2 id="founder-title">{E(CONFIG['founder'])}</h2>
<p>{L('founder_role')}</p><p>{L('founder_focus')}</p>
</div>
</div>
{works_markup}
</section>'''
    if LANG == 'en':
        statement = 'We study how markets change and what those changes mean for investors.'
        focus = f'{E(CONFIG["founder"])} founded Residual Inertia as an independent platform for investment research. We bring together quantitative investing, asset pricing and macroeconomics.'
        process_text = 'We start with a market observation, turn it into a question and test it against data. Publishing our methods lets readers retrace each step and revisit the results.'
    else:
        statement = '我们研究市场如何变化，以及这些变化对投资者意味着什么。'
        focus = f'余势是由 {E(CONFIG["founder"])} 创立的独立投资研究平台，研究方向涵盖量化投资、资产定价与宏观市场。'
        process_text = '我们从市场观察中提出问题，用数据检验判断。每项研究都记录所用的方法，方便读者回看、复核。'
    parts = [('principles', '研究原则', 'Principles'), ('founder', '创始人', 'Founder'), ('research-process', '研究方法', 'Process'), ('disclosure', '披露', 'Disclosure')]
    links = ''.join(f'<a href="#{key}">{cn if LANG=="zh" else en}</a>' for key,cn,en in parts)
    intro_text = f'''<div class="section-head about-head"><h1>{L("about_title")}</h1><nav aria-label="{L("nav_about")}" class="jump">{links}</nav></div>
<article class="about-intro"><p>{statement}</p><div><p>{focus}</p><p>{process_text}</p></div></article>'''
    selected = [('research/weekly/index.html', L('col_weekly')), ('research/fomc/index.html', L('col_fomc')),
                ('research/personal/index.html', L('col_personal')), ('research/personal/index.html#scholarly-research', L('scholarly_label')),
                ('overview.html', L('nav_overview')), ('global/index.html', L('nav_global'))]
    process = '<article class="prose"><h2 id="research-process">' + L('research_process') + '</h2><p>' + L('research_process_desc') + '</p>'
    process += '<h3>' + L('selected_work') + '</h3><ul class="action-list">' + ''.join('<li>' + action_link(route, label) + '</li>' for route, label in selected) + '</ul></article>'
    return intro_text + principles() + founder_intro + process + f'''<article class="prose">
<h2 id="disclosure">{L('disclosure_title')}</h2><p>{L('disclosure_text')}</p></article>'''


def inline(text):
    return re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', E(text))


def related_reports(record, research):
    """Use actual period, manuscript references and academic keywords; never add generic link blocks."""
    related = []
    if report_variant(record) in ('weekly', 'monthly'):
        cutoff = record.get('dataThrough')
        previous = [r for r in research if r['slug'] != record['slug'] and report_variant(r) == report_variant(record)
                    and cutoff and r.get('dataThrough') and r['dataThrough'] < cutoff]
        if previous:
            related.append(max(previous, key=lambda r: r['dataThrough']))
        manuscript = record.get('articleBody') or record.get('markdown') or ''
        if 'FOMC' in manuscript:
            policies = [r for r in research if report_variant(r) == 'fomc' and cutoff and r.get('dataThrough', '') <= cutoff]
            if policies:
                related.append(max(policies, key=lambda r: r.get('dataThrough', '')))
    if external_publications(record):
        keywords = {k.casefold() for k in record.get('keywords', [])}
        related += [r for r in research if r['slug'] != record['slug'] and external_publications(r)
                    and keywords.intersection(k.casefold() for k in r.get('keywords', []))][:2]
    return list({r['slug']: r for r in related}.values())


def research_article(r, research=()):
    back_key = report_variant(r) if r['category'] in ('周报', '月报') else collection(r)
    body = f'<nav class="article-path" aria-label="{L("research_categories")}">{anchor("research/index.html", L("nav_research"))}<span aria-hidden="true">/</span>{anchor("research/" + back_key + "/index.html", L("col_" + back_key))}</nav>'
    date_label = rfield(r, 'dateLabel') or L('report_date')
    dates = f'{date_label} {r["published"]}'
    if r.get('updated'):
        dates += f' · {L("revised_at")} {r["updated"]}'
    if r.get('dataThrough'):
        dates += f' · {L("data_through")} {r["dataThrough"]}'
    body += '<div class="pagehead"><h1>' + E(rfield(r, 'title')) + '</h1><p class="lede">' + E(dates) + '</p></div>'
    if r.get('subtitle'):
        body += '<p class="paper-subtitle">' + E(rfield(r, 'subtitle')) + '</p>'
    intro_label = rfield(r, 'introLabel') if r.get('introLabel') else (('本期判断' if LANG == 'zh' else 'Our view') if r.get('articleBody') else L('intro_heading'))
    body += '<article class="prose"><section class="article-intro"><h2>' + intro_label + '</h2><p>' + E(rfield(r, 'summary')) + '</p>'
    body += '<p class="caption">' + L('author_label') + author_links(r) + '</p>'
    if r.get('researchId'):
        body += '<p class="caption">' + L('report_id_label') + '<span class="mono">' + E(r['researchId']) + ((' · v' + E(r['version'])) if r.get('version') else '') + '</span></p>'
    if r.get('pdf'):
        pdf = rfield(r, 'pdf')
        local = (ROOT / pdf).resolve()
        assert local.is_relative_to((ROOT/'assets/papers').resolve()) and local.is_file(), 'PDF must be a published asset'
        assert local.read_bytes().startswith(b'%PDF-'), 'Invalid PDF file'
        size = local.stat().st_size / 1024 / 1024
        full_digest = hashlib.sha256(local.read_bytes()).hexdigest()
        expected_digest = rfield(r, 'pdfSha256') if r.get('pdfSha256') else None
        assert not expected_digest or full_digest == expected_digest, 'PDF checksum does not match its language edition'
        digest = full_digest[:12]
        pdf_url = url(pdf) + '?v=' + digest
        pdf_language = rfield(r, 'pdfLanguage') if r.get('pdfLanguage') else None
        edition_label = {'en': 'English', 'zh-CN': '中文'}.get(pdf_language, '')
        edition_label = (' · ' + edition_label) if edition_label else ''
        body += f'<div class="paper-actions"><a class="cover-primary" href="{E(pdf_url)}">{action_content(L("view_pdf"))}</a><span class="caption">PDF{edition_label} · {size:.1f} MB</span></div>'
    cover_image = r.get('coverImage_en', r.get('coverImage')) if LANG == 'en' else r.get('coverImage')
    if cover_image:
        cover_path = (ROOT / cover_image).resolve()
        assert cover_path.is_relative_to((ROOT/'assets/papers').resolve()) and cover_path.is_file(), 'Cover must be a published asset'
        assert cover_path.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'), 'Cover must be PNG'
        cover_version = hashlib.sha256(cover_path.read_bytes()).hexdigest()[:12]
        cover_asset = cover_image + '?v=' + cover_version
        cover_label = '下载本期封面 · 高清 PNG' if LANG == 'zh' else 'Download cover · High-resolution PNG'
        body += '<figure class="paper-cover"><img src="' + E(url(cover_asset)) + '" alt="' + E(rfield(r, 'title')) + '" width="2160" height="2880" loading="lazy"><figcaption>' + action_link(cover_asset, cover_label) + '</figcaption></figure>'
    publications = external_publications(r)
    if publications:
        body += '<p class="caption">' + L('paper_external') + '</p>'
        if r.get('manuscriptStatus'):
            body += '<p class="caption">' + L('paper_local_version') + '：' + L(r['manuscriptStatus']) + '</p>'
        for publication in publications:
            label = L('view_ssrn') if publication['kind'] == 'SSRN' else L('view_doi')
            body += '<div class="paper-actions">' + action_link(publication['url'], label, external=True) + '</div>'
    body += '</section>'
    if rfield(r, 'note'):
        body += '<div class="notice">' + E(rfield(r, 'note')) + '</div>'
    manuscript = (rfield(r, 'articleBody') if r.get('articleBody') else rfield(r, 'markdown')) or ''
    notes = ''
    if LANG == 'zh' and '\n## 数据口径\n' in manuscript:
        manuscript, notes = manuscript.split('\n## 数据口径\n',1)
        notes = '## 数据口径\n'+notes
    elif LANG == 'zh' and '\n## 方法与数据\n' in manuscript and r.get('articleBody'):
        manuscript, notes = manuscript.split('\n## 方法与数据\n',1)
        notes = '## 方法与数据\n'+notes
    elif LANG == 'en' and '\n## Methods and data\n' in manuscript and r.get('articleBody'):
        manuscript, notes = manuscript.split('\n## Methods and data\n',1)
        notes = '## Methods and data\n'+notes
    body += markdown(manuscript)
    if notes:
        notes_label = '数据说明与参考来源' if LANG == 'zh' else 'Data notes and methodology'
        body += '<details class="report-notes"><summary>' + notes_label + '</summary>' + markdown(notes) + '</details>'
    source = rfield(r, 'sourceNote') or ( '来源：Residual Inertia 研究门户的历史报告。' if LANG == 'zh' else 'Source: historical reports from the Residual Inertia research portal.')
    body += '<h2>' + L('sources_heading') + '</h2><p>' + E(source) + '</p>'
    if r.get('references'):
        body += '<ul class="action-list">' + ''.join('<li>' + action_link(ref['url'], '[' + str(i) + '] ' + rfield(ref, 'name'), external=True) + '</li>' for i, ref in enumerate(r['references'], 1)) + '</ul>'
    body += '<p>' + L('not_advice') + '</p></article>'
    related = related_reports(r, research)
    if related or report_variant(r) in ('weekly', 'monthly'):
        links = []
        if report_variant(r) in ('weekly', 'monthly'):
            links.append('<li>' + action_link('overview.html', L('nav_overview')) + '</li>')
        links += ['<li>' + action_link('research/' + report['slug'] + '.html', rfield(report, 'title')) + '</li>' for report in related]
        body += '<section class="prose"><h2>' + L('related_research') + '</h2><ul class="action-list">' + ''.join(links) + '</ul></section>'
    return body


def markdown(text):
    # Intentionally limited: raw HTML is escaped; imported reports use headings, lists and tables.
    lines = text.splitlines(); out = []; i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line: i += 1; continue
        figure = re.fullmatch(r'!\[([^\]]+)\]\((assets/insights/[A-Za-z0-9_./-]+\.svg)\)', line)
        if figure:
            caption, asset = figure.groups()
            local = (ROOT / asset).resolve()
            assert local.is_relative_to((ROOT/'assets/insights').resolve()) and local.is_file(), 'Figure must be a published insight asset'
            version = hashlib.sha256(local.read_bytes()).hexdigest()[:12]
            body_image = '<img src="' + E(url(asset + '?v=' + version)) + '" alt="' + E(caption) + '" loading="lazy" decoding="async">'
            out.append('<figure class="insight-figure">' + body_image + '<figcaption>' + inline(caption) + '</figcaption></figure>')
            i += 1; continue
        if line.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-+:?', c) for c in cells): rows.append(cells)
                i += 1
            out.append('<div class="table-scroll" tabindex="0" role="region" aria-label="research data table"><table><thead><tr>' + ''.join('<th>' + inline(c) + '</th>' for c in rows[0]) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join('<td>' + inline(c) + '</td>' for c in row) + '</tr>' for row in rows[1:]) + '</tbody></table></div>'); continue
        if line.startswith('- '):
            items = []
            while i < len(lines) and lines[i].strip().startswith('- '):
                items.append('<li>' + inline(lines[i].strip()[2:]) + '</li>'); i += 1
            out.append('<ul>' + ''.join(items) + '</ul>'); continue
        if line.startswith('## '): out.append('<h2>' + inline(line[3:]) + '</h2>')
        elif line.startswith('> '): out.append('<blockquote>' + inline(line[2:]) + '</blockquote>')
        else: out.append('<p>' + inline(line) + '</p>')
        i += 1
    return ''.join(out)


def snapshot_page(s, previous, following, research=()):
    m = s['market']
    body = action_link('overview.html#daily-snapshots', L('back_overview'), 'back') + head('DAILY SNAPSHOT', s['observationDate'] + ' · ' + L('snapshot_suffix'), L('snapshot_lede'))
    body += f'<div class="notice"><strong>{L("archived_at")} {E(s["capturedAt"])}</strong><span>{L("archive_note")}</span></div>' + metrics(s)
    alerts = ''.join(f'<p><strong>{E(a["title"])}</strong> · {E(a["detail"])}</p>' for a in s['alerts'])
    body += f'<div class="two-col">{pillars(s)}<section class="panel"><p class="eyebrow">{L("summary_eyebrow")}</p><h2>{E(state_label(m["regimeState"]))} · {L("score_label")} {number(m["regimeScore"])}</h2><p>{E(s["brief"]["posture"])}</p>{alerts}<p class="caption">{L("summary_caption")}</p></section></div>'
    rows = ''.join(f'<tr><td>{E(source_label(src["name"]))}</td><td>{shortdate(src["asOf"])}</td><td>{E(status_label(src["status"]))}</td><td>{E(quality_label(src["qualityStatus"]))}</td></tr>' for src in s['sources'])
    body += '<section class="section"><h2>' + L('sources_title') + '</h2><p class="caption">' + L('sources_caption') + '</p><div class="table-scroll" tabindex="0" role="region" aria-label="data sources"><table><thead><tr><th>' + L('th_source') + '</th><th>' + L('th_asof') + '</th><th>' + L('th_freshness') + '</th><th>' + L('th_quality') + '</th></tr></thead><tbody>' + rows + '</tbody></table></div></section>'
    body += f'<details class="provenance"><summary>{L("provenance_summary")}</summary><p>{L("src_label")}<code>{E(s["snapshotId"])}</code></p><p>{L("hash_label")}<code>{E(s["contentHash"])}</code></p></details>'
    matching = [r for r in research if r.get('dataThrough') == m['regimeDate'][:10] and report_variant(r) in ('weekly', 'monthly')]
    if matching:
        body += '<section class="section"><h2>' + L('related_research') + '</h2><ul class="action-list">' + ''.join('<li>' + action_link('research/' + r['slug'] + '.html', rfield(r, 'title')) + '</li>' for r in matching) + '</ul></section>'
    body += '<div class="pager">' + (action_link('snapshots/' + previous['observationDate'] + '.html', '← ' + previous['observationDate']) if previous else '<span></span>') + (action_link('snapshots/' + following['observationDate'] + '.html', following['observationDate'] + ' →') if following else '<span>' + L('pager_latest') + '</span>') + '</div>'
    return body


def current_market_page(s):
    body = action_link('overview.html', '← ' + L('nav_overview'), 'back') + head('', L('current_title'), L('current_lede'))
    body += overview_reading(s, on_detail=True) + model_note(s['market'], LANG) + metrics(s) + pillars(s) + render_modules(s['market'], LANG)
    body += '<p class="caption">' + L('summary_caption') + '</p>'
    body += action_link('overview.html#daily-snapshots', L('ov_archive_title'))
    return body


def global_pulse():
    return f'''<div class="sr-only"><h1>{L('global_title')}</h1></div>
<link rel="stylesheet" href="/assets/globe-opening.css">
<div class="globe-opening" hidden role="status"><div class="globe-stage" aria-hidden="true">
<div class="globe-ring"></div><div class="globe-track back"><i></i></div><div class="globe-land"></div><div class="globe-track front"><i></i></div></div>
<span>{'Loading globe…' if LANG == 'en' else '正在载入地球…'}</span></div>
<script defer src="/assets/globe-opening.js"></script>
<iframe class="global-frame" src="https://global.residualinertia.com/?embed=1&amp;lang={'en' if LANG == 'en' else 'zh'}&amp;intro=host" title="{L('global_title')}" width="1280" height="800" allow="fullscreen; camera https://global.residualinertia.com" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>'''



def factor_lens():
    """Build the public search and coverage layout. Values come from the live service."""
    tr = lambda cn, en: en if LANG == 'en' else cn
    factors = {
        'value': ('价值', 'Value'), 'growth': ('成长', 'Growth'),
        'quality': ('质量', 'Quality'), 'momentum': ('动量', 'Momentum'),
        'lowvol': ('低波动', 'Low volatility'), 'size': ('规模', 'Size'),
        'investment': ('投资', 'Investment'), 'bab': ('低贝塔', 'Betting against beta'),
    }
    pools = [('all', tr('全市场', 'All companies')), ('ex_microcap10', tr('剔除微盘', 'Excluding microcaps'))]
    controls = ''.join(f'<button type="button" data-pool="{pool}" aria-controls="pool-{i}" aria-pressed="{str(i == 0).lower()}">{label}</button>'
                       for i, (pool, label) in enumerate(pools))
    rows = ''.join(f'<div><span data-factor-name="{key}">{tr(*name)}</span><strong></strong>'
                   '<span class="pool-bar"><i></i></span><span></span></div>'
                   for key, name in factors.items())
    heading = tr('各因子历史覆盖公司数', 'Companies by factor')
    loading = tr('正在读取股票池…', 'Loading universe…')
    panels = ''.join(f'<section id="pool-{i}"'+ (' hidden' if i else '') +
                     f' class="pool-panel"><p role="status">{loading}</p>'
                     f'<div hidden><h2>{heading}</h2><div class="coverage-list">{rows}</div></div></section>'
                     for i in range(len(pools)))
    hint = tr('输入股票代码或公司名', 'Ticker or company name')
    return f'''<div class="section-head"><h1>{tr('因子查询', 'Factor Lens')}</h1>
      <a class="ink-link" target="_blank" rel="noopener" href="{url('factors/workspace/index.html')}">{tr('打开完整版', 'Open full workspace')}</a></div>
    <div class="lens-toolbar">
      <form role="search" class="lens-form">
        <input type="search" maxlength="64" required aria-label="{hint}" placeholder="{hint}" autocomplete="off">
        <button type="submit">{tr('搜索', 'Search')}</button>
      </form>
      <div class="coverage-controls" aria-label="{tr('股票池','Universe')}" role="group">{controls}</div>
    </div>
    <div class="lens-response"><p role="status" hidden></p><div class="lens-suggestions" hidden></div></div>
    <section class="lens-result" hidden>
      <div class="company-bar"><div><h2 tabindex="-1"></h2><p></p></div>
        <button type="button" class="lens-back">{tr('查看股票池', 'View universe')}</button>
      </div>
      <div class="lens-grid"></div>
      <div class="lens-period"><time></time><input type="range" min="0" step="1" aria-label="{tr('历史截面日期','Historical date')}"><time></time></div>
    </section>
    <div class="coverage-all">{panels}</div>
    <script src="{url('assets/factor-lens.js')}?v={LENS_VERSION}" defer></script>'''


def build_language(snapshots, research, latest):
    """Build all pages for the current LANG."""
    PATHS.clear()

    def overview():
        jump = (('risk-history', '风险走势', 'Risk history'), ('market-indicators', '市场指标', 'Indicators'), ('daily-snapshots', '每日快照', 'Daily snapshots'))
        shortcuts = ''.join(f'<a href="#{key}">{zh if LANG == "zh" else en}</a>' for key,zh,en in jump if key != 'market-indicators' or latest['market'].get('modules'))
        intro = f'<div class="section-head overview-head"><h1>{L("overview_title")}</h1><nav class="jump" aria-label="{L("overview_title")}">{shortcuts}</nav></div>'
        intro += '<div class="overview-current">' + overview_reading(latest)
        intro += f'<section class="overview-pillars"><h2>{L("pillars_title")}</h2>{overview_pillars(latest)}<p class="caption">{L("pillars_caption")}</p></section></div>'
        intro += score_legend() + model_note(latest['market'], LANG)
        intro += f'<section class="overview-trend" id="risk-history"><div class="editorial-heading"><h2>{L("ov_trend_title")}</h2><span class="mono">{L("chart_rolling")}</span></div>{history_chart(snapshots, embedded=True)}</section>'
        more = action_link(reading_route(latest), '全部指标' if LANG == 'zh' else 'All indicators')
        intro += render_modules(latest['market'], LANG, compact=True, more=more)
        intro += f'<section class="overview-archive" id="daily-snapshots"><div class="editorial-heading"><h2>{L("ov_archive_title")}</h2><p class="section-intro">{L("ov_archive_intro").format(len(snapshots))}</p></div>{overview_snapshot_list(snapshots)}</section>'
        market_reports = [r for r in research if collection(r) == 'market'][:2]
        if market_reports:
            intro += f'<section class="overview-research"><div class="editorial-heading"><h2>{L("ov_research_title")}</h2>{action_link("research/market/index.html", L("col_market"))}</div>{research_cards(market_reports)}</section>'
        return intro

    write('index.html', L('home_title'), lambda: homepage(latest, research), 'home', L('home_desc'))
    write('overview.html', L('overview_title'), overview, 'overview', archive_snapshots=snapshots)
    if latest.get('kind') == 'current':
        write('market/latest.html', L('current_title'), lambda: current_market_page(latest), 'overview')
    write('global/index.html', L('global_title'), global_pulse, 'global', L('global_intro'))
    def market_watch_page():
        title = '市场追踪' if LANG == 'zh' else 'Market Watch'
        return f'''<section class="mw" data-market-watch><h1>{title}</h1><p>{'正在读取 SEC 披露…' if LANG == 'zh' else 'Loading SEC disclosures…'}</p><noscript>{'请开启 JavaScript 查看最新数据。' if LANG == 'zh' else 'Enable JavaScript to view the latest data.'}</noscript></section><script defer src="{url('assets/market-watch.js')}?v={WATCH_VERSION}"></script>'''
    write('market-watch/index.html', '市场追踪' if LANG == 'zh' else 'Market Watch', market_watch_page, 'market-watch')
    def factor_access_page():
        text=lambda cn,en:cn if LANG=='zh' else en
        workspace=account_url('/account?view=factors&embed=1')
        full=account_url('/account?view=factors')
        return f'''<div class="sr-only"><h1>{text('因子查询','Factor Lens')}</h1><p>{text('完整公司画像、八因子历史曲线、全市场排名、公司对比与方法数据。无需登录。','Full company profiles, eight-factor history, market rankings, comparisons and methodology. No sign-in required.')}</p></div><iframe class="factor-frame" src="{workspace}" title="{text('完整公司因子研究台','Full company factor research dashboard')}" width="1280" height="800" style="display:block;flex:1;min-height:0;width:100%;height:0;border:0" allowfullscreen referrerpolicy="same-origin"></iframe><p class="factor-fallback"><span>{text('只读研究台 · 数据与方法由作者维护','Read-only workspace · Data and methods maintained by the author')}</span><a href="{full}">{text('独立窗口打开完整研究台 ↗','Open the full workspace in a separate page ↗')}</a></p>'''
    write('factors/index.html', '因子查询' if LANG == 'zh' else 'Factor Lens', factor_lens, 'factors', indexable=False)
    write('factors/workspace/index.html', '完整因子研究台' if LANG == 'zh' else 'Factor Lens Workspace',
          factor_access_page, 'factors', indexable=False)
    redirect('factor-query/index.html',url('factors/index.html'),'因子查询' if LANG=='zh' else 'Factor Lens')
    redirect('snapshots/index.html', url('overview.html#daily-snapshots'), L('snapshots_redirect'))
    for i, s in enumerate(snapshots):
        # Archive commentary has no English translation yet; do not claim a translated pair.
        write('snapshots/' + s['observationDate'] + '.html', s['observationDate'] + ' ' + L('snapshot_suffix'), lambda s=s, i=i: snapshot_page(s, snapshots[i-1] if i else None, snapshots[i+1] if i+1 < len(snapshots) else None, research), 'overview', description=s['brief']['posture'], translated=False, indexable=should_index_snapshot(s, snapshots[:i]), snapshot=s)
    for page in range(1, research_page_count(research) + 1):
        write(research_page_route('research', page), L('research_title'), lambda page=page: research_landing(research, page), 'research', L('research_desc'), archive_research=research[(page-1)*RESEARCH_PAGE_SIZE:page*RESEARCH_PAGE_SIZE])
    for key, (tkey, lkey, dkey) in COLLECTIONS.items():
        def folder(page, key=key, lkey=lkey, dkey=dkey):
            reports = [r for r in research if collection(r) == key]
            empty = '<div class="empty-research"><h2>' + L('empty_title') + '</h2><p>' + (L('formal_reports_pending') if key == 'market' else L('empty_text')) + '</p></div>'
            papers = [r for r in reports if external_publications(r)]
            scholarly = ('<section id="scholarly-research"><h2>' + L('scholarly_label') + '</h2><ul class="action-list">' + ''.join('<li>' + action_link('research/'+r['slug']+'.html', rfield(r, 'title')) + '</li>' for r in papers) + '</ul></section>') if key == 'personal' and papers and page == 1 else ''
            return insight_header(research, key) + (f'<p class="library-actions"><a class="report-import" data-import-report href="{account_url("/auth/login?next=/research/manage")}" hidden>{L("import_report")}</a></p>' if key == 'market' else '') + research_library(reports, page, f'research/{key}', empty) + scholarly
        reports = [r for r in research if collection(r) == key]
        for page in range(1, research_page_count(reports) + 1):
            write(research_page_route(f'research/{key}', page), L(tkey), lambda page=page: folder(page), 'research', L(dkey), archive_research=reports[(page-1)*RESEARCH_PAGE_SIZE:page*RESEARCH_PAGE_SIZE])
    for kind, label in [('weekly','WEEKLY LETTERS'),('monthly','MONTHLY LETTERS')]:
        def period_folder(page, kind=kind, label=label):
            reports = [r for r in research if report_variant(r) == kind]
            empty = '<div class="empty-research"><h2>' + L('empty_title') + '</h2><p>' + L('empty_text') + '</p></div>'
            return insight_header(research, kind) + '<p class="library-actions"><a class="report-import" data-import-report href="' + account_url("/auth/login?next=/research/manage") + '" hidden>' + L('import_report') + '</a></p>' + research_library(reports, page, f'research/{kind}', empty)
        reports = [r for r in research if report_variant(r) == kind]
        for page in range(1, research_page_count(reports) + 1):
            write(research_page_route(f'research/{kind}', page), L('col_'+kind), lambda page=page: period_folder(page), 'research', L('col_'+kind+'_desc'), indexable=kind != 'monthly' or bool(reports), archive_research=reports[(page-1)*RESEARCH_PAGE_SIZE:page*RESEARCH_PAGE_SIZE])
    for r in research:
        translated = bool(r.get('summary_en') and (r.get('articleBody_en') or r.get('markdown_en')))
        write('research/' + r['slug'] + '.html', rfield(r, 'title'), lambda r=r: research_article(r, research), 'research', rfield(r, 'summary'), translated=translated, record=r)
    write('about.html', L('about_title'), lambda: about(research), 'about', L('home_desc'))
    write('404.html', L('404_title'), lambda: head('404', L('404_title'), L('404_lede')) + action_link('index.html', L('back_home')), indexable=False)


class SearchableMain(HTMLParser):
    """Index only public page content, excluding shared navigation and scripts."""
    def __init__(self, text):
        super().__init__()
        self.in_main = False
        self.skipped = 0
        self.parts = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        if tag == 'main':
            self.in_main = True
        if self.in_main and tag in ('script', 'style'):
            self.skipped += 1

    def handle_endtag(self, tag):
        if self.in_main and tag in ('script', 'style'):
            self.skipped = max(0, self.skipped - 1)
        if tag == 'main':
            self.in_main = False

    def handle_data(self, data):
        if self.in_main and not self.skipped:
            self.parts.append(data)


def write_site_search_indexes(snapshots, research, latest):
    global LANG
    original_lang = LANG
    reports = {'research/' + r['slug'] + '/index.html': r for r in research}
    archives = {'snapshots/' + s['observationDate'] + '/index.html': s for s in snapshots}
    try:
        for lang in ('zh', 'en'):
            LANG = lang
            text = lambda cn, en: cn if lang == 'zh' else en
            core = {'index.html': ('Residual Inertia | 余势', L('home_desc')),
                    'research/index.html': (L('research_title'), L('research_desc')),
                    'overview/index.html': (L('overview_title'), L('ov_lede')),
                    'global/index.html': (L('global_title'), L('global_intro')),
                    'market-watch/index.html': (text('市场追踪', 'Market Watch'),
                        text('查看 SEC 内部人申报和未交割数据（FTD）。', 'Browse SEC insider filings and fails to deliver (FTD).')),
                    'factors/index.html': (text('因子查询', 'Factor Lens'),
                        text('按公司查询历史因子评分与排名。', 'Look up historical factor scores and rankings by company.')),
                    'about/index.html': (L('about_title'), L('home_desc'))}
            if latest.get('kind') == 'current':
                core['market/latest/index.html'] = (L('current_title'), L('current_lede'))
            for kind in ('weekly', 'monthly', 'personal', 'fomc'):
                core['research/' + kind + '/index.html'] = (L('col_' + kind), L('col_' + kind + '_desc'))
            entries = []
            # Archives remain searchable for readers even when excluded from Google indexing.
            routes = [r for r in core if r in ('factors/index.html', 'market-watch/index.html')
                      or PAGE_SEO.get((lang, r), {}).get('indexable')]
            routes += list(reports) + list(reversed(archives))
            for route in routes:
                full_text = ' '.join(SearchableMain((out_dir() / route).read_text(encoding='utf-8')).parts)
                fields = []
                stamp = ''
                if route in reports:
                    report = reports[route]
                    title, summary, kind = rfield(report, 'title'), rfield(report, 'summary'), 'research'
                    stamp = report['published']
                    fields = [report.get(key, '') for key in ('title', 'title_en', 'subtitle', 'subtitle_en', 'summary', 'summary_en', 'published', 'dataThrough', 'researchId', 'ssrnUrl')]
                    fields += report.get('keywords', []) + [author_display(report)]
                    if any(a['@id'].endswith('#taiyang-feng') for a in research_authors(report)):
                        fields.append('Sunny')
                    category = category_label(report['category'])
                elif route in archives:
                    snapshot = archives[route]
                    market = snapshot['market']
                    stamp = snapshot['observationDate']
                    title, kind, category = stamp + ' ' + L('snapshot_suffix'), 'snapshots', L('search_snapshots')
                    summary = snapshot['brief']['posture'] if lang == 'zh' else f"{state_label(market['regimeState'])} · {number(market['regimeScore'])} / 100 · {L('m_breadth')} {number(market['breadth'], True)}"
                else:
                    title, summary = core[route]
                    kind, category = 'pages', L('search_pages')
                    if route == 'market-watch/index.html':
                        fields.append('Market Watch SEC Form 3 Form 4 Form 5 insider trading FTD 市场追踪 内部人交易 交割观察')
                    elif route == 'factors/index.html':
                        fields.append('Factor Lens Factor research 因子查询 公司画像 公司对比 因子排名')
                    elif route == 'research/index.html':
                        fields.append('Research Insights 研究观点')
                    elif route == 'global/index.html':
                        fields.append('Global Pulse 全球态势')
                    elif route == 'overview/index.html':
                        fields.append('Market Overview 市场概览')
                entries.append({'title': title, 'description': summary, 'kind': kind, 'category': category,
                                'date': stamp, 'url': url(route),
                                'text': re.sub(r'\s+', ' ', ' '.join([title, summary, full_text] + [str(field) for field in fields]))})
            assert len({entry['url'] for entry in entries}) == len(entries), 'Duplicate search destination'
            payload = json.dumps({'version': 1, 'language': lang, 'records': entries}, ensure_ascii=False, allow_nan=False)
            version = hashlib.sha256(payload.encode('utf-8')).hexdigest()[:12]
            (OUT / 'assets' / ('search-' + lang + '.json')).write_text(payload, encoding='utf-8')
            for page_lang, route in ALL_PAGES:
                if page_lang == lang:
                    path = out_dir() / route
                    page = path.read_text(encoding='utf-8')
                    path.write_text(page.replace('SITE_SEARCH_INDEX_VERSION', version), encoding='utf-8')
    finally:
        LANG = original_lang


def main():
    global LANG
    ALL_PAGES.clear()
    PAGE_SEO.clear()
    snapshots = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((ROOT/'content/snapshots').glob('*.json'))]
    research = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((ROOT/'content/research').glob('*.json'), reverse=True)]
    research.sort(key=lambda r: r['published'], reverse=True)
    ACTIVE_COLUMNS.clear()
    ACTIVE_COLUMNS.update(report_variant(report) for report in research)
    assert snapshots, 'Import snapshots before building.'
    # Delete only generated output in this checkout; never touch source archives.
    assert OUT.resolve().parent == ROOT.resolve() and OUT.name == 'dist' and not OUT.is_symlink()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT/'assets', OUT/'assets')
    shutil.copy2(ROOT/'assets/brand/favicon.ico', OUT/'favicon.ico')
    latest = latest_reading(snapshots)

    for lang in ('zh', 'en'):
        LANG = lang
        build_language(snapshots, research, latest)
    add_language_alternates()
    write_site_search_indexes(snapshots, research, latest)

    (OUT/'.nojekyll').write_text('', encoding='utf-8')
    (OUT/'CNAME').write_text(CONFIG['domain'] + '\n', encoding='utf-8')
    origin = 'https://' + CONFIG['domain']
    (OUT/'assets/brand/entity.json').write_text(json.dumps({'version': 1, 'organization': organization_node()}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUT/'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: ' + origin + '/sitemap.xml\n', encoding='utf-8')
    write_sitemap()
    print(f'Built {len(ALL_PAGES)} HTML pages ({len(ALL_PAGES)//2} per language) from {len(snapshots)} snapshots and {len(research)} research reports.')


if __name__ == '__main__':
    main()
