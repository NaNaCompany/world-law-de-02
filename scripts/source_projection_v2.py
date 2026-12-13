"""Explicitly reviewed source-position exclusions; v1 remains untouched for archived HTML."""
from collections import Counter
from source_projection import EXCLUDE,INLINE,Projection,escape,sha,js,xml_tree
VERSION='de-xml-text-structure-v2'
def bind_review(source,review):
    assert review['sourceTreeSha256']==sha(js(source))
    positions={};eligible=set()
    def walk(value,path,xpath,blocked=False):
        if isinstance(value,str):return
        positions[path]=(value,xpath)
        if value['tag']=='pre' and not blocked:eligible.add(path)
        siblings=Counter()
        for i,child in enumerate(value['children']):
            if isinstance(child,str):continue
            siblings[child['tag']]+=1;walk(child,path+'/children/'+str(i),xpath+'/'+child['tag']+'['+str(siblings[child['tag']])+']',blocked or value['tag'] in EXCLUDE)
    walk(source,'/dokumente','/dokumente');selected={};reviewed=set()
    for row in review['decisions']:
        value,xpath=positions[row['sourcePosition']];assert value['tag']=='pre' and sha(js(value))==row['subtreeSha256'] and row['sourceXPath']==xpath
        assert row['sourceSha256']==review['sourceSha256'] and row['id']==review['id']
        assert row['sourcePosition'] not in reviewed;reviewed.add(row['sourcePosition'])
        def text(n):return n if isinstance(n,str) else ''.join(text(c) for c in n['children'])
        assert sha(text(value))==row['preTextSha256'] and row['sourceTreeSha256']==review['sourceTreeSha256']
        assert row['decision'] in ['retain','omit-table','omit-formula','omit-figure'] and row['reason']
        if row['decision']!='retain':
            assert row['sourcePosition'] not in selected;selected[row['sourcePosition']]=row
    assert reviewed==eligible,'Every retained-source pre must have exactly one explicit review verdict'
    return selected
def render(source,official,review):
    selected=bind_review(source,review);nodes=[];leaves=[];node_paths={};leaf_paths={};counts=Counter()
    def enumerate_tree(value,path):
        if isinstance(value,str):leaf_paths[path]=len(leaves);leaves.append(value);return
        assert set(value)<= {'tag','attr','children'};node_paths[path]=len(nodes);nodes.append(value);counts[value['tag']]+=1
        for i,child in enumerate(value['children']):enumerate_tree(child,path+'/children/'+str(i))
    enumerate_tree(source,'/dokumente');retained=[];omissions=[];seen=set()
    def make(value,path):
        if isinstance(value,str):
            index=leaf_paths[path];retained.append(index);return '<span data-dl="'+str(index)+'">'+escape(value)+'</span>'
        index=node_paths[path];tag=value['tag'];attributes=value['attr'];semantic=selected.get(path)
        if tag in EXCLUDE or semantic:
            kind=semantic['decision'].removeprefix('omit-') if semantic else EXCLUDE[tag]
            detail=semantic['reason'] if semantic else 'Entire official '+tag+' subtree, including descendants. Adjacent titles and remarks outside the subtree remain.'
            omission={'type':kind,'position':path,'scope':detail,'notice':'Portal omission, not statutory wording: '+('preformatted '+kind if semantic else tag)+' omitted at this source position.','officialUrl':official,'sourceNode':index,'subtreeSha256':sha(js(value))}
            if semantic:
                seen.add(path);omission.update(semanticReview=True,sourceXPath=semantic['sourceXPath'],preTextSha256=semantic['preTextSha256'])
            omissions.append(omission)
            return '<aside class="de-omission" data-omitted-node="'+str(index)+'"><strong>Portal omission — '+escape('preformatted '+kind if semantic else tag)+'</strong><span class="de-source-path">'+escape(path)+'</span><span>'+escape(detail)+' This notice is not statutory text. </span><a href="'+escape(official,quote=True)+'">Official source</a></aside>'
        html_tag=INLINE.get(tag,'div');content=''.join(make(c,path+'/children/'+str(i)) for i,c in enumerate(value['children']));note=''
        if attributes:
            note='<small class="de-source-annotation"><span class="de-annotation-label">Source attributes (not statutory wording): </span>'+escape(js(attributes))+'</small>'
            if html_tag in ('span','ruby','rt','sup','sub'):note='<span class="de-source-annotation">Source attributes: '+escape(js(attributes))+'</span>'
        return '<'+html_tag+' data-dn="'+tag+':'+str(index)+'" data-da="'+escape(js(attributes),quote=True)+'">'+note+content+'</'+html_tag+'>'
    html='<div class="de-structured-source" data-de-renderer="'+VERSION+'">'+make(source,'/dokumente')+'</div>';assert seen==set(selected),'A reviewed semantic omission was hidden by a broader exclusion'
    text=''.join(leaves[i] for i in retained)
    structured={'renderer':VERSION,'htmlSha256':sha(html),'sourceLeafSequenceSha256':sha(js(leaves)),'retainedLeafSequenceSha256':sha(js([leaves[i] for i in retained])),'sourceTreeSha256':sha(js(source)),'textSha256':sha(text),'characters':len(text),'sourceLeafCount':len(leaves),'retainedLeafCount':len(retained),'sourceNodeCount':len(nodes),'structureCounts':dict(counts),'semanticOmittedNodes':len(selected)}
    return html,text,structured,omissions
def verify_projection(source,html,review):
    selected=bind_review(source,review);expected_nodes=[];expected_leaves=[];expected_omitted=[];ni=0;li=0
    def project(value,path,parent=None,excluded=False):
        nonlocal ni,li
        if isinstance(value,str):
            if not excluded:expected_leaves.append((li,parent,value))
            li+=1;return
        index=ni;ni+=1;this=value['tag']+':'+str(index);omit=value['tag'] in EXCLUDE or path in selected
        if omit and not excluded:expected_omitted.append(index)
        if not excluded and not omit:expected_nodes.append((this,parent,value['attr']))
        for i,child in enumerate(value['children']):project(child,path+'/children/'+str(i),this,excluded or omit)
    project(source,'/dokumente');p=Projection();p.feed(html);p.close()
    assert not p.stack and p.capture is None
    assert p.nodes==expected_nodes,'Node order/parents/attributes differ'
    assert p.leaves==expected_leaves,'Retained source leaves/order/parents differ'
    assert p.omitted==expected_omitted,'Source-position omission partition differs'
    return {'retainedLeaves':len(expected_leaves),'retainedNodes':len(expected_nodes),'outermostOmissions':len(expected_omitted),'sourceLeaves':li,'sourceNodes':ni,'semanticOmittedNodes':len(selected)}
