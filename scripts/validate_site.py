"""Validate every generated route and independently reproject the private official XML."""
from pathlib import Path
from urllib.parse import urljoin,urlsplit,unquote
from html.parser import HTMLParser
from collections import Counter
import hashlib,json,re,sys,xml.etree.ElementTree as ET
from source_projection import render,verify_projection,xml_tree
from source_projection_v2 import render as render_v2,verify_projection as verify_v2
ROOT=Path(__file__).resolve().parents[1];BASE='https://nanalab.kr/world-law-de-02/'
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(b):return hashlib.sha256(b).hexdigest()
documents=load(ROOT/'content/documents.json')['documents'];assert documents
assert load(ROOT/'additions-catalog.json')['documents']==load(ROOT/'document-manifest.json')['documents']==documents
initial=load(ROOT/'catalog-shards/de02-20261213-batch6.json');assert initial['totalDocuments']==500 and initial['documents']==documents[:500] and len(documents)==2500
assert sha((ROOT/'catalog-shards/de02-20261213-batch6.json').read_bytes())=='4fa25048a0ef45e1f4892259e95a977853df3dfb5d118cc345c4003d06825151'
assert sha((ROOT/'content/semantic-layout-review-batch6.json').read_bytes())=='0ea23866146ce034f3016d1b0cb8dd103a08407fefb47e44695087a96db2c2b5'
nextpart=load(ROOT/'catalog-shards/de02-20261213-batch7.json');assert nextpart['totalDocuments']==500 and nextpart['documents']==documents[500:1000] and len(documents)==2500
assert sha((ROOT/'catalog-shards/de02-20261213-batch7.json').read_bytes())=='b7874f2809307512a4ca795f5eb51946199edb04380ce728a06d3fad6ee741b4'
assert sha((ROOT/'content/semantic-layout-review-batch7.json').read_bytes())=='ac6412971c8708e13224407e6e3e46e30fe2c57bdf7a35ce2dedd79924ee802a'
batch8part=load(ROOT/'catalog-shards/de02-20261213-batch8.json');assert batch8part['totalDocuments']==500 and batch8part['documents']==documents[1000:1500] and len(documents)==2500
assert sha((ROOT/'catalog-shards/de02-20261213-batch8.json').read_bytes())=='86fc076530fc9ce2b002d496420c08eb8c3c4466e1171171d4d0a4a2415220a4'
assert sha((ROOT/'content/semantic-layout-review-batch8.json').read_bytes())=='95496faaa38aca2c8afb37a93c8edc1765a75e233c1aed8afbb08a9812d52e01'
batch9part=load(ROOT/'catalog-shards/de02-20261213-batch9.json');assert batch9part['totalDocuments']==500 and batch9part['documents']==documents[1500:2000] and len(documents)==2500
assert sha((ROOT/'catalog-shards/de02-20261213-batch9.json').read_bytes())=='efdf25da8c6c49ef617bc58dc55ff7ea1cba2a2cf2b257ae667c95c2f03ff5ac'
assert sha((ROOT/'content/semantic-layout-review-batch9.json').read_bytes())=='93199657a477f0b9e00afcfda4b43726deedf6e393fef85bb180edf0b1f5b419'
batch10part=load(ROOT/'catalog-shards/de02-20261213-batch10.json');assert batch10part['totalDocuments']==500 and batch10part['documents']==documents[2000:2500] and len(documents)==2500
assert sha((ROOT/'catalog-shards/de02-20261213-batch10.json').read_bytes())=='b7c35e7fea33e7beef781965e131f3ab7db3e4f841b6ab3fcd7e1463fd76361a'
assert sha((ROOT/'content/semantic-layout-review-batch10.json').read_bytes())=='d594484c58234cdd235fb0535ae34a2b7a3c5e6b9d1c6f821282bccfa7d6863c'
pages=list(ROOT.rglob('*.html'));assert len(pages)==len(documents)+5
ids=set();versions=set();texts=set();canonical=set();links=0
landing_html=[(ROOT/(prefix+'index.html')).read_text(encoding='utf-8') for prefix in ['','en/','zh/','es/','de/']]
manifest=load(ROOT/'site-manifest.json');assert len(manifest['pages'])==len(pages)
for page in pages:
    relative=page.relative_to(ROOT).as_posix();raw=page.read_bytes();html=raw.decode('utf-8');assert sha(raw)==manifest['pages'][relative]
    expected=BASE+(relative.removesuffix('index.html') if relative.endswith('index.html') else relative)
    assert re.findall(r'<link\b[^>]*rel="canonical"[^>]*href="([^"]+)"',html)==[expected]
    assert expected not in canonical;canonical.add(expected)
    for tag in ['adsense','gtm','ga4-loader','ga4-config','gtm-noscript','cloudflare-fallback']:
        assert html.count('data-nana-publisher="'+tag+'"')==1,(relative,tag)
    for token in ['GTM-NV2WWQXB','G-2ZYSF0173P','ca-pub-9767176956440077','9f3423bb0d034d91bbe1a12afeff2429','https://nanalab.kr/src_cdn/banner/astra.js','https://nanalab.kr/apps/']:
        assert token in html,(relative,token)
    guard=html.index('data-nana-local-guard');assert guard<html.index('https://nanalab.kr/src_cdn/banner/astra.js') and guard<html.index('data-nana-publisher="adsense"')
    assert all(value in html[:html.index('data-nana-publisher="adsense"')] for value in ['localhost','127','file:','Content-Security-Policy','connect-src'])
    assert not re.search(r'<(?:img|svg|picture|table|math|object|embed|video|audio|canvas)\b',html,re.I)
    assert not re.search(r'<meta[^>]+name="(?:robots|googlebot)"[^>]+content="[^"]*noindex',html,re.I)
    assert '\ufffd' not in html
    for article in re.findall(r'<article\b[^>]*>(.*?)</article>',html,re.S):
        assert not re.search(r'<script\b|\son[a-z]+\s*=|(?:href|src)="(?:javascript|data):',article,re.I)
    for href in re.findall(r'(?:href|src)="([^"]+)"',html):
        u=urlsplit(urljoin(expected,href.replace('&amp;','&')))
        if u.netloc=='nanalab.kr' and u.path.startswith('/world-law-de-02/'):
            path=unquote(u.path[len('/world-law-de-02/'):]);path+='index.html' if not path or path.endswith('/') else ''
            assert (ROOT/path).is_file(),(relative,path);links+=1
assert links>=len(documents)*5,'All five directory-to-law link sets must be checked against the actual shard paths'
byid={d['id']:d for d in documents}
for d in documents:
    if d.get('renderingRevision'):
        previous=byid[d['renderingRevision']['previousDocumentId']]
        for field in ['lawIdentifier','sourceSlug','sourceSha256','archiveSha256','sourcePage','sourceData','retrievedAt','originalExecutionDate','sourceBuildDate','rights','rightsUrl']:assert d[field]==previous[field]
        assert d['editionIntent']=='rendering-correction' and not d['renderingRevision']['newLegalAmendment'] and d['originalSourceRevisionIdentifier']==previous['revisionIdentifier'] and d['renderingRevision']['reviewSha256']=='e135d1f72a5d5e3dc82a8a04919e23cd310c3763aa03155cd664cdb23d813ba8'
    assert d['id'] not in ids;ids.add(d['id'])
    version=(d['lawIdentifier'],d['revisionIdentifier']);assert version not in versions;versions.add(version)
    assert d['textSha256'] not in texts;texts.add(d['textSha256'])
    assert d['country']=='DE' and d['documentLanguage']=='de' and d['kind'] in ['act','ordinance','official-notice','official-decree','ordinance-annex','statutory-bylaw','official-procedural-rule','official-procedural-annex','official-source-heading','official-state-agreement','official-award-statute']
    assert d['canonicalUrl']==BASE+d['localPath'] and d['localPath']=='world-laws/'+d['id']+'.html'
    assert d['sourcePage']=='https://www.gesetze-im-internet.de/'+d['sourceSlug']+'/'
    assert d['sourceData']==d['sourcePage']+'xml.zip'
    assert d['effectiveDate'] is None and not d['authoritativePromulgatedOriginal'] and d['historicalEditionStatus']=='not-independently-resolved'
    assert d['sourceReuseReview']['sourceSha256']==d['sourceSha256']
    if d['kind']=='official-source-heading':
        assert d['sourceReuseReview']['policy']=='factual-bibliographic-data-only' and d['retainedStatutoryBodyNonWhitespaceCharacters']==0 and d['officialSourceExcerpt'] and d['underlyingFullTextPending']
        assert 'no normative body' in (ROOT/d['localPath']).read_text(encoding='utf-8')
    else:assert d['sourceReuseReview']['policy']=='UrhG-5-1'
    if d['kind'] in ['official-procedural-rule','official-procedural-annex']:assert d['sourceLawTypeReview']['evidence']
    if d['kind'] in ['ordinance-annex','statutory-bylaw','official-procedural-annex','official-award-statute','official-state-agreement']:
        assert d['sourceLawTypeReview']['evidence'] and d['parentSourceRelationship']['sourcePage'].startswith('https://www.gesetze-im-internet.de/')
        assert d['parentSourceRelationship']['notice'] in (ROOT/d['localPath']).read_text(encoding='utf-8')
    if d['kind']=='official-award-statute':assert len(d['sourceLawTypeReview']['evidence'])==3 and 'presidential' in d['sourceReuseReview']['basis']
    html=(ROOT/d['localPath']).read_text(encoding='utf-8');body=load(ROOT/'content/bodies'/(d['id']+'.json'))['html']
    assert html.count(body)==1 and html.count('<article ')==1 and sha(body.encode('utf-8'))==d['structuredRendering']['htmlSha256']
    for landing in landing_html:assert landing.count('href="'+d['canonicalUrl']+'"')==1
same_wording=[d for d in documents if d.get('relatedOfficialSourceRecords')]
assert len(same_wording)==2
for d in same_wording:
    assert d['retainedBodyDuplicateReview']['newLegalAmendment'] is False and d['retainedBodyDuplicateReview']['distinctNewWording'] is False
    peers=d['relatedOfficialSourceRecords'];assert len(peers)==1
    peer=byid[peers[0]['id']];assert peer['id']!=d['id'] and peer['lawIdentifier']!=d['lawIdentifier']
    assert peer['retainedStatutoryBodySha256']==d['retainedStatutoryBodySha256']==d['retainedBodyDuplicateReview']['sha256']
    assert peer['originalExecutionDate']==d['originalExecutionDate']=='1948-11-04'
    assert peers[0]['officialPublications']!=d['sourceLawTypeReview']['officialPromulgationReferences']
    html=(ROOT/d['localPath']).read_text(encoding='utf-8');assert 'class="related-official-publication"' in html and ('href="'+peer['canonicalUrl']+'"') in html and d['retainedBodyDuplicateReview']['notice'] in html
locations=[x.text for x in ET.parse(ROOT/'sitemap.xml').findall('{*}url/{*}loc')]
assert len(locations)==len(set(locations))<=50000 and set(locations)==canonical
assert 'User-agent: *\nAllow: /' in (ROOT/'robots.txt').read_text(encoding='utf-8')
private=0;leaves=0;omissions=0
if len(sys.argv) in [2,3]:
    task=Path(sys.argv[1]).resolve();receipts=load(task/'source-receipts.json');review=load(task/'source-review.json')
    assert review['passed'] and review['allReviewedCandidateMaterialReuseApproved'] and len(review['documents'])==500 and len(documents)==2500
    originals={r['slug']:r for r in receipts['documents']}
    reviewed={d['id']:{k:v for k,v in d.items() if k!='fragmentFile'} for d in review['documents']}
    selected=[d for d in documents if d['id'] in reviewed]
    assert len(selected)==len(originals)==len(reviewed)==500 and all(d==reviewed[d['id']] for d in selected),'Every new public record must exactly match the reviewed source plan'
    for d in selected:
        r=originals[d['sourceSlug']];raw=(task/'sources'/d['sourceSlug']/r['xml']['file']).read_bytes();assert sha(raw)==d['sourceSha256']==r['xml']['sha256']
        assert d['retrievedAt']==r['retrievedAt'] and sha((task/'sources'/d['sourceSlug']/r['zip']['file']).read_bytes())==d['archiveSha256']
        source=ET.fromstring(raw);tree=xml_tree(source);body=load(ROOT/'content/bodies'/(d['id']+'.json'))['html']
        if d.get('semanticLayoutReview'):generated,text,structure,excluded=render_v2(tree,d['sourcePage'],d['semanticLayoutReview']);proof=verify_v2(tree,body,d['semanticLayoutReview'])
        else:generated,text,structure,excluded=render(tree,d['sourcePage']);proof=verify_projection(tree,body)
        assert generated==body and structure==d['structuredRendering'] and excluded==d['omissions'] and proof==d['projection']
        assert d['title']==''.join(source.find('norm/metadaten/langue').itertext()) and d['sourceBuildDate']==source.attrib['builddate']
        assert (d.get('originalExecutionDateRaw') or d['originalExecutionDate'])==source.findtext('norm/metadaten/ausfertigung-datum')
        leaves+=proof['retainedLeaves'];omissions+=proof['outermostOmissions'];private+=1
    # A text mutation and source-attribute mutation must each fail independent projection.
    d=next(x for x in selected if x.get('semanticLayoutReview'));raw=(task/'sources'/d['sourceSlug']/'source.xml').read_bytes();tree=xml_tree(ET.fromstring(raw));fragment=load(ROOT/'content/bodies'/(d['id']+'.json'))['html']
    mutated,n=re.subn(r'(<span data-dl="\d+">)',r'\1CORRUPTED',fragment,count=1);assert n==1
    try:verify_v2(tree,mutated,d['semanticLayoutReview'])
    except AssertionError:pass
    else:raise AssertionError('Corrupt statutory text accepted')
    mutated=fragment.replace('data-da="','data-da="CORRUPTED',1)
    try:verify_v2(tree,mutated,d['semanticLayoutReview'])
    except (AssertionError,json.JSONDecodeError):pass
    else:raise AssertionError('Corrupt source attributes accepted')
result={'passed':True,'documents':len(documents),'htmlPages':len(pages),'sitemapUrls':len(locations),'internalLinksChecked':links,'privateSourcesRechecked':private,'retainedLeaves':leaves,'omittedSubtrees':omissions,'allFourPublisherTagsAndNoscript':True,'localGuardBeforeNetworkScripts':True,'corruptTextAndAttributesRejected':bool(private),'nationalCompletenessCertified':False,'legalForceCertified':False}
if len(sys.argv) in [2,3]:
    evidence=Path(sys.argv[2]).resolve() if len(sys.argv)==3 else Path(sys.argv[1]).resolve()
    assert not evidence.is_relative_to(ROOT) and '.tools' in evidence.parts,'Keep private validation evidence outside the public repository'
    (evidence/'source-check.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
print(json.dumps(result))
