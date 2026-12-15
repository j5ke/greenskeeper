"""Dependency-free static site builder. Content is text, never executable HTML."""
import argparse
from tools import build_tools, TOOLS
import html
import json
import math
import os
from pathlib import Path
import re
from datetime import date, datetime, timezone
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ('Bucket lists', 'Destinations', 'Trip planning')
TONES = ('sage', 'coast', 'terracotta')

def esc(value):
    return html.escape(str(value), quote=True)

def safe_url(value):
    parsed = urlparse(value)
    if parsed.scheme != 'https' or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError('Source URLs must be absolute HTTPS URLs')
    return value

def validate(post):
    for field in ('slug', 'title', 'description', 'date', 'category', 'intro', 'sections'):
        if field not in post:
            raise ValueError(f'Missing {field}')
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', post['slug']):
        raise ValueError('Invalid slug')
    for field in ('title', 'description', 'intro'):
        if not isinstance(post[field], str) or not post[field].strip():
            raise ValueError(f'Invalid {field}')
    if date.fromisoformat(post['date']) > datetime.now(timezone.utc).date():
        raise ValueError('Publication date cannot be in the future')
    if post['category'] not in CATEGORIES or post.get('tone', 'sage') not in TONES:
        raise ValueError('Invalid category or artwork tone')
    if not isinstance(post['sections'], list) or len(post['sections']) < 3:
        raise ValueError('At least three useful sections required')
    for section in post['sections']:
        if not isinstance(section.get('heading'), str) or not section['heading'].strip():
            raise ValueError('Section heading required')
        if not isinstance(section.get('paragraphs'), list) or not section['paragraphs']:
            raise ValueError('Section paragraphs required')
        if any(not isinstance(p, str) or not p.strip() for p in section['paragraphs']):
            raise ValueError('Empty paragraph')
        for source in section.get('sources', []):
            safe_url(source['url'])
            if not source.get('title'):
                raise ValueError('Source title required')
    return post

def read_posts(root=ROOT):
    posts = [validate(json.loads(p.read_text())) for p in (root / 'content/posts').glob('*.json')]
    if len({p['slug'] for p in posts}) != len(posts):
        raise ValueError('Duplicate article slug')
    return sorted(posts, key=lambda p: (p['date'], p['slug']), reverse=True)

def minutes(post):
    words = len((' '.join([post['intro']] + [p for s in post['sections'] for p in s['paragraphs']])).split())
    return max(1, math.ceil(words / 200))

def artwork(post, prefix):
    location = post.get('location', post['category'])
    scene = 'pacific'
    if any(place in location for place in ('Bend', 'Denver', 'Colorado')):
        scene = 'alpine'
    elif any(place in location for place in ('Palm Springs', 'Scottsdale', 'Arizona')):
        scene = 'desert'
    return f"""<div class="post-art" aria-hidden="true"><img src="{prefix}images/{scene}.jpg" loading="lazy" alt=""><span>{esc(location)}</span></div>"""

def card(post, prefix=''):
    return f'''<article class="post-card" data-post data-category="{esc(post['category'])}" data-search="{esc((post['title']+' '+post['description']+' '+post.get('location','')).lower())}"><a href="{prefix}blog/{esc(post['slug'])}/">{artwork(post, prefix)}<span class="post-meta">{esc(post['category'])} &nbsp; / &nbsp; {minutes(post)} min read</span><h3>{esc(post['title'])}</h3><p>{esc(post['description'])}</p><span class="read-link">Read the guide ↗</span></a></article>'''

def page(title, description, body, config, path='', prefix='', schema=None, journal=False, article=False):
    base = config.get('url', '').rstrip('/')
    canonical = base + '/' + path if base else ''
    meta = f'<link rel="canonical" href="{esc(canonical)}"><meta property="og:url" content="{esc(canonical)}">' if base else ''
    organization = {'@type':'Organization', '@id':base+'/#organization', 'name':'Greenskeeper', 'url':base+'/', 'logo':base+'/images/greenskeeper-ios.png', 'sameAs':['https://www.swingalysis.com/']}
    graph = [organization, {'@type':'WebSite', '@id':base+'/#website', 'name':'Greenskeeper', 'url':base+'/', 'publisher':{'@id':base+'/#organization'}}]
    graph.append({'@type':'WebPage', '@id':canonical+'#webpage', 'name':title, 'description':description, 'url':canonical, 'isPartOf':{'@id':base+'/#website'}})
    if schema:
        graph.append({k:v for k,v in schema.items() if k != '@context'})
    if path:
        crumbs = [('Home', base+'/')]
        if path.startswith('tools/'):
            crumbs.append(('Free golf tools', base+'/tools/'))
        elif path.startswith('blog/'):
            crumbs.append(('Golf journal', base+'/blog/'))
        if crumbs[-1][1] != canonical:
            crumbs.append((title.split(' | ')[0], canonical))
        graph.append({'@type':'BreadcrumbList', 'itemListElement':[{'@type':'ListItem', 'position':i+1, 'name':name, 'item':url} for i,(name,url) in enumerate(crumbs)]})
    structured = '<script type="application/ld+json">'+json.dumps({'@context':'https://schema.org','@graph':graph}, ensure_ascii=False).replace('<', '\\u003c')+'</script>'
    meta += f'<script defer src="{prefix}assets/analytics.js"></script>'
    viewport = '' if path else ',viewport-fit=cover'
    if not path:
        meta += '<meta name="theme-color" content="#0c1c13">'
    social_image = esc(base+'/images/greenskeeper-coast.jpg')
    social_title = esc(title if path else 'Greenskeeper — Your golf memory book')
    social_description = esc(description if path else 'Save your favorite rounds, collect course badges, and plan where to play next on iPhone.')
    social_alt = 'Greenskeeper. Your golf story, beautifully kept. A sunlit green above the Pacific Ocean.'
    meta += (
        f'<meta property="og:image" content="{social_image}">'
        '<meta property="og:image:type" content="image/jpeg">'
        '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="600">'
        f'<meta property="og:image:alt" content="{social_alt}">'
        '<meta name="twitter:card" content="summary_large_image">'
        f'<meta name="twitter:title" content="{social_title}">'
        f'<meta name="twitter:description" content="{social_description}">'
        f'<meta name="twitter:image" content="{social_image}">'
        f'<meta name="twitter:image:alt" content="{social_alt}">'
        '<meta name="robots" content="index,follow,max-image-preview:large">'
    )
    if not path:
        meta += '<link rel="preload" as="image" href="images/flight/portrait/poster.webp" media="(max-aspect-ratio:92/100)"><link rel="preload" as="image" href="images/flight/wide/poster.webp" media="(aspect-ratio > 92/100)"><link rel="stylesheet" href="assets/story.css?v=3">'
    download_nav = '' if article else f'<a class="button small" href="{esc(config["app_store_url"])}">Get the app <span aria-hidden="true">↗</span></a>'
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1{viewport}"><title>{esc(title)}</title><meta name="description" content="{esc(description)}">{meta}<meta property="og:title" content="{social_title}"><meta property="og:description" content="{social_description}"><meta property="og:type" content="{'article' if article else 'website'}"><meta property="og:site_name" content="Greenskeeper"><link rel="icon" href="{prefix}images/greenskeeper-ios.png"><link rel="apple-touch-icon" sizes="180x180" href="{prefix}images/greenskeeper-ios.png"><link rel="stylesheet" href="{prefix}assets/site.css?v=2">{structured}{'<script defer src="'+prefix+'assets/journal.js"></script>' if journal else ''}</head>
<body class="{'inside' if path else 'landing'}"><a class="skip" href="#main">Skip to content</a><header class="wrap"><nav class="nav" aria-label="Main navigation"><a class="brand" href="{prefix or './'}"><img src="{prefix}images/greenskeeper-mark.webp" width="36" height="36" alt="">Greenskeeper</a><div class="nav-links"><a class="about-link" href="{prefix}#your-game">The app</a><a href="{prefix}tools/">Free tools</a><a href="{prefix}blog/" {'aria-current="page"' if journal else ''}>Journal</a><a href="{prefix}#faq">FAQ</a></div>{download_nav}</nav></header><main id="main">{body}</main><footer class="wrap"><div class="footer"><a class="brand" href="{prefix or './'}"><img src="{prefix}images/greenskeeper-mark.webp" width="36" height="36" alt="">Greenskeeper</a><div class="footer-links"><a href="{prefix}tools/">Free tools</a><a href="{prefix}blog/">Journal</a><a href="{prefix}support.html">Support</a><a href="{prefix}privacy.html">Privacy</a><a href="{prefix}terms.html">Terms</a></div></div><div class="copyright">© {date.today().year} Greenskeeper. For the love of the game.</div></footer></body></html>'''

def article_page(post, posts, config):
    prefix = '../../'
    toc = ''.join(f'<a href="#section-{i}">{esc(s["heading"])}</a>' for i,s in enumerate(post['sections']))
    sections = ''.join(f'<section id="section-{i}"><h2>{esc(s["heading"])}</h2>'+''.join(f'<p>{esc(p)}</p>' for p in s['paragraphs'])+''.join(f'<p><a class="source-link" href="{esc(source["url"])}">{esc(source["title"])} ↗</a></p>' for source in s.get('sources',[]))+'</section>' for i,s in enumerate(post['sections']))
    note = '<p class="editor-note">This guide was created with AI assistance using the linked sources. Course access, rates, and conditions can change; confirm details directly before booking.</p>' if post.get('ai_assisted') else '<p class="editor-note">Our guides are editorial starting points, not official rankings. Confirm current access, rates, and course conditions directly before booking.</p>'
    body = f'''<div class="wrap"><div class="breadcrumb"><a href="../">Journal</a> / {esc(post['category'])}</div><header class="article-head"><span class="eyebrow">{esc(post['category'])}</span><h1>{esc(post['title'])}</h1><p>{esc(post['description'])}</p><span class="post-meta">Greenskeeper Journal · <time datetime="{post['date']}">{date.fromisoformat(post['date']).strftime('%B %d, %Y')}</time> · {minutes(post)} min read</span></header><div class="article-layout"><aside class="toc" aria-label="In this guide"><strong>IN THIS GUIDE</strong>{toc}</aside><article class="article-body"><p>{esc(post['intro'])}</p>{sections}{note}<section><h2>Put the trip together</h2><p>Build a <a href="../../tools/golf-trip-planner/">golf trip itinerary</a>, estimate your <a href="../../tools/golf-trip-budget-calculator/">group’s golf trip budget</a>, and check your <a href="../../tools/golf-daylight-calculator/">latest tee time before sunset</a>.</p></section><aside class="article-cta"><p>A few more courses for your “one day” list?</p><a href="{esc(config['app_store_url'])}">Keep your golf bucket list in Greenskeeper ↗</a></aside></article></div><section class="related"><h2>A little more inspiration.</h2>{{RELATED}}</section></div>'''
    body = body.replace('{RELATED}', '<div class="journal-grid">'+''.join(card(p,prefix) for p in [p for p in posts if p['slug'] != post['slug']][:3])+'</div>')
    schema = {'@context':'https://schema.org','@type':'BlogPosting','headline':post['title'],'description':post['description'],'datePublished':post['date'],'dateModified':post['date'],'author':{'@type':'Organization','name':'Greenskeeper Journal'},'publisher':{'@id':config['url'].rstrip('/')+'/#organization'},'image':config['url'].rstrip('/')+'/images/greenskeeper-coast.jpg','articleSection':post['category']}
    if config.get('url'):
        schema['mainEntityOfPage'] = config['url'].rstrip('/')+'/blog/'+post['slug']+'/'
    return page(post['title']+' | Greenskeeper Journal',post['description'],body,config,'blog/'+post['slug']+'/',prefix,schema,article=True)

def build(root=ROOT, output=None):
    output = output or root
    config = json.loads((root/'site.json').read_text())
    config['url'] = os.environ.get('SITE_URL', config.get('url','')).rstrip('/')
    if config['url']:
        safe_url(config['url'])
    posts = read_posts(root)
    download = f'<a class="button" href="{esc(config["app_store_url"])}"><svg width="19" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.1 0c.2 2.5-1.9 5.3-4.8 5.4C12 3 14.2.3 17.1 0ZM21.7 8.1c-4.2 2.5-3.5 8 .6 9.5-1 2.8-3.2 6.3-5.4 6.3-1.7 0-2.5-1.1-4.5-1.1s-3 1.1-4.6 1.1C5.3 23.9 1.5 18 1.5 13c0-4.3 2.8-7.2 6.2-7.2 1.8 0 3.3 1.2 4.5 1.2 1.1 0 3-1.3 5-1.3 1.6 0 3.4.7 4.5 2.4Z"/></svg>Download for iPhone</a>'
    home = (root/'templates/home.html').read_text()
    for key,value in {'DOWNLOAD':download,'APP_URL':esc(config['app_store_url']),'POSTS':''.join(card(p) for p in posts[:3])}.items():
        home = home.replace('{{'+key+'}}',value)
    output.mkdir(parents=True,exist_ok=True)
    home = page('Golf Course Tracker & Bucket List App | Greenskeeper','Track golf courses you’ve played, build a course bucket list, and keep your golf memories. Get Greenskeeper for iPhone and explore free golf planning tools.',home,config)
    (output/'index.html').write_text(home)
    (output/'home.html').write_text(home)
    filters = ''.join(f'<button class="filter" data-filter="{c}" aria-pressed="{str(c=="All").lower()}">{c}</button>' for c in ('All',)+CATEGORIES)
    body = f'''<section class="wrap"><header class="journal-header"><span class="eyebrow">The Greenskeeper Journal</span><h1>Good golf.<br>Great places.</h1><p>Bucket-list courses, destinations worth the detour, and ideas for your next golf trip. Find your next “I have to play there.”</p></header><div class="journal-tools" hidden><div class="filters" aria-label="Filter guides">{filters}</div><label><span class="sr-only">Search golf guides</span><input class="search" type="search" id="journal-search" placeholder="Search places, courses…"></label></div><p class="sr-only" id="result-count" aria-live="polite"></p><div class="journal-grid journal-list">{''.join(card(p,'../') for p in posts)}</div><p class="empty" id="empty-results" hidden>No guides found. Try another destination or choose “All.”</p></section>'''
    (output/'blog').mkdir(exist_ok=True)
    (output/'blog/index.html').write_text(page('Golf Bucket Lists & Destination Guides | Greenskeeper Journal','Discover bucket-list golf courses, destination guides, and ideas for your next golf trip in the Greenskeeper Journal.',body,config,'blog/','../',journal=True))
    for post in posts:
        folder = output/'blog'/post['slug']
        folder.mkdir(exist_ok=True)
        (folder/'index.html').write_text(article_page(post,posts,config))
    build_tools(output, root, config, page)
    (output/'.nojekyll').write_text('')
    if config['url']:
        xml = ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
        for path in ['', 'blog/', 'tools/', 'support.html', 'privacy.html', 'terms.html']+[f'tools/{t[0]}/' for t in TOOLS]+[f'blog/{p["slug"]}/' for p in posts]:
            item=ET.SubElement(xml,'url')
            ET.SubElement(item,'loc').text=config['url']+'/'+path
        (output/'sitemap.xml').write_bytes(ET.tostring(xml,encoding='utf-8',xml_declaration=True))
        (output/'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {config["url"]}/sitemap.xml\n')
    else:
        (output/'robots.txt').write_text('User-agent: *\nAllow: /\n')
    print(f'Built homepage, journal, and {len(posts)} articles.')

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    build(output=args.output)
