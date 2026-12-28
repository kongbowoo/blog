#!/usr/bin/env python3
"""Validate an explicitly reviewed public-blog manifest and optionally sync a site snapshot."""
import argparse, hashlib, json, re, urllib.request
from datetime import date
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from xml.etree import ElementTree as ET
CATS={'01-网络安全':'网络安全','02-性能优化':'性能优化','03-开发技术':'开发技术','04-学习资源':'学习资源'}
SECRET=re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|sb_secret_[A-Za-z0-9_-]+|https?://chatgpt\.com/(?:c|share|space)/|(?:未公开专利|内部机密|禁止外传)|\b(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b',re.I)
SVG_NS='{http://www.w3.org/2000/svg}'
SVG_TAGS={'svg','g','rect','circle','ellipse','line','polyline','polygon','path','text','tspan','title','desc','defs','marker','linearGradient','radialGradient','stop'}
def require(cond,msg):
    if not cond: raise ValueError(msg)
def check_path(p):
    q=PurePosixPath(p)
    require(not q.is_absolute() and str(q)==p and '..' not in q.parts and '\\' not in p and q.parts[0] in CATS,'unsafe path: '+p)
    return q
def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':'TechLab-public-blog-sync','Accept':'application/vnd.github+json'})
    with urllib.request.urlopen(req,timeout=25) as res: return res.read(8_000_001)
def main():
    ap=argparse.ArgumentParser(); src=ap.add_mutually_exclusive_group(required=True);src.add_argument('--blog',type=Path);src.add_argument('--remote',action='store_true');ap.add_argument('--site',type=Path);args=ap.parse_args()
    if args.remote:
        sha=json.loads(fetch('https://api.github.com/repos/kongbowoo/blog/git/ref/heads/master'))['object']['sha']
        require(re.fullmatch('[0-9a-f]{40}',sha),'invalid remote ref')
        def get(p):return fetch('https://raw.githubusercontent.com/kongbowoo/blog/'+sha+'/'+quote(p))
    else:
        root=args.blog.resolve()
        def get(p):
            q=(root/p).resolve();require(q.is_relative_to(root),'path escapes root');return q.read_bytes()
    manifest=json.loads(get('automation/published.json'))
    require(manifest['schema']==1 and isinstance(manifest['articles'],list),'manifest schema')
    ids=set();paths=set();titles=set();notes=[];assets={}
    def item(entry):
        p=entry['path'];q=check_path(p)
        require(p not in paths,'duplicate path '+p);paths.add(p)
        raw=get(p);require(len(raw)<=2_000_000,'file too large '+p)
        require(hashlib.sha256(raw).hexdigest()==entry['sha256'],'checksum mismatch '+p)
        s=raw.decode('utf-8');require(not SECRET.search(s),'sensitive pattern in '+p)
        return q,s,raw
    for entry in manifest['articles']:
        id=entry['id'];require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',id) and id not in ids,'duplicate/invalid topic ID');ids.add(id)
        q,body,_=item(entry);require(len(q.parts)==2 and q.suffix=='.md','article path')
        front=re.match(r'^---\n(.*?)\n---\n',body,re.S);require(front,'missing frontmatter')
        fields=dict(line.split(':',1) for line in front[1].splitlines())
        def v(k):return fields[k].strip().strip('"')
        require(v('topic_id')==id and v('publish')=='true' and v('status')=='published','not approved '+id)
        require(v('category')==CATS[q.parts[0]] and v('title') not in titles,'category/title mismatch '+id);titles.add(v('title'))
        require(date.fromisoformat(v('date'))<=date.fromisoformat(v('updated')),'invalid dates')
        tags=json.loads(fields['tags']);require(isinstance(tags,list) and tags and all(isinstance(t,str) and t for t in tags),'invalid tags')
        require('# '+v('title') in body and '## 参考资料' in body and re.search(r'https://',body.split('## 参考资料')[-1]),'missing title or references')
        require(len(re.findall(r'^## ',body,re.M))>=4,'incomplete article')
        require(body.count('```')%2==0,'unclosed code fence')
        known={}
        for a in entry['assets']:
            aq,s,raw=item(a);require(aq.parent==q.parent/'assets' and aq.suffix=='.svg','invalid SVG path')
            require(not re.search(r'<!DOCTYPE|<!ENTITY|<\?xml-stylesheet',s,re.I),'unsafe XML')
            tree=ET.fromstring(s);require(tree.tag==SVG_NS+'svg' and tree.get('viewBox'),'missing SVG viewBox')
            for e in tree.iter():
                require(e.tag in {SVG_NS+t for t in SVG_TAGS},'unsafe SVG element '+e.tag)
                for k,val in e.attrib.items():
                    require(not k.lower().startswith('on') and 'href' not in k.lower() and k not in ('style',) and not re.search(r'url\((?!#)|javascript:|data:|https?:',val,re.I),'unsafe SVG attribute')
            rel='assets/'+aq.name;known[rel]='/knowledge/blog-assets/'+id+'/'+aq.name;assets[id+'/'+aq.name]=raw
        links=re.findall(r'!\[[^\]]*\]\(([^)]+)\)',body)
        require(set(links)==set(known) and len(links)>0,'image missing or unapproved')
        for old,new in known.items():body=body.replace(']('+old+')',']('+new+')')
        notes.append(dict(id='blog-'+id,title=v('title'),category=v('category'),tags=tags,date=v('date'),updated=v('updated'),status='published',body=body,source_url='https://github.com/kongbowoo/blog/blob/master/'+quote(q.as_posix())))
    if args.site:
        dest=args.site/'knowledge';require(dest.is_dir(),'invalid site')
        # Preserve previous snapshot until the complete manifest and assets validate.
        assets_root=dest/'blog-assets'
        for p,raw in assets.items():
            target=assets_root/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        if assets_root.exists():
            for p in assets_root.rglob('*.svg'):
                if p.relative_to(assets_root).as_posix() not in assets:p.unlink()
        (dest/'blog-snapshot.json').write_text(json.dumps(notes,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Validated {len(notes)} articles and {len(assets)} SVG assets')
if __name__=='__main__':main()
