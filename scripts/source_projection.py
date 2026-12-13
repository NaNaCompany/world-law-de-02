from pathlib import Path
from html import escape as _escape
from html.parser import HTMLParser
from collections import Counter
import hashlib,json,re,xml.etree.ElementTree as ET
def escape(value,quote=True):
    return _escape(value,quote=quote).replace('\r','&#13;').replace('\n','&#10;').replace('\t','&#9;')
EXCLUDE={'table': 'table', 'IMG': 'figure', 'FILE': 'external-file', 'math': 'formula', 'ArithFormula': 'formula', 'fussnoten': 'editorial-note', 'Footnotes': 'editorial-note', 'Footnote': 'editorial-note', 'kommentar': 'editorial-note', 'noindex': 'source-annotation', 'FnR': 'note-reference', 'FnArea': 'note-reference', 'TOC': 'editorial-navigation', 'standangabe': 'editorial-version-note'}
INLINE={'B': 'span', 'I': 'span', 'U': 'span', 'F': 'span', 'SP': 'span', 'small': 'span', 'SUP': 'sup', 'SUB': 'sub', 'NB': 'span'}
def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode('utf-8')).hexdigest()
def js(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))

def comparable_title(value):
    """Compare title metadata only; never normalize the statutory source tree."""
    value=re.sub(r'<Rt>.*?</Rt>', '', value)
    return value.replace('<Ruby>','').replace('</Ruby>','').strip(' \t\r\n')
def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')

def render(source, official):
    """All source leaves are numbered before any omission is applied."""
    nodes=[];leaves=[];node_paths={};leaf_paths={};counts=Counter()
    def enumerate_tree(value, position):
        if isinstance(value,str):
            leaf_paths[position]=len(leaves);leaves.append(value);return
        assert isinstance(value,dict) and set(value)<= {'tag','attr','children'}, position
        assert isinstance(value.get('tag'),str) and isinstance(value.get('attr'),dict) and isinstance(value.get('children'),list), position
        node_paths[position]=len(nodes);nodes.append(value);counts[value['tag']]+=1
        for i,child in enumerate(value['children']):enumerate_tree(child,position+'/children/'+str(i))
    enumerate_tree(source,'/dokumente')
    retained=[];omissions=[]
    def make(value,position):
        if isinstance(value,str):
            index=leaf_paths[position];retained.append(index)
            return '<span data-dl="'+str(index)+'">'+escape(value)+'</span>'
        index=node_paths[position];tag=value['tag'];attributes=value['attr']
        if tag in EXCLUDE:
            omissions.append({'type':EXCLUDE[tag],'position':position,'scope':'Entire official '+tag+' subtree, including descendants. Adjacent titles and remarks outside the subtree remain.','notice':'Portal omission, not statutory wording: '+tag+' omitted at this source position.','officialUrl':official,'sourceNode':index,'subtreeSha256':sha(js(value))})
            return '<aside class="de-omission" data-omitted-node="'+str(index)+'"><strong>Portal omission — '+escape(tag)+'</strong><span class="de-source-path">'+escape(position)+'</span><span>Table, figure, formula, external file or source editorial annotation omitted. This notice is not statutory text. </span><a href="'+escape(official,quote=True)+'">Official source</a></aside>'
        html_tag=INLINE.get(tag,'div')
        content=''.join(make(child,position+'/children/'+str(i)) for i,child in enumerate(value['children']))
        note=''
        if attributes:
            note='<small class="de-source-annotation"><span class="de-annotation-label">Source attributes (not statutory wording): </span>'+escape(js(attributes))+'</small>'
            if html_tag in ('span','ruby','rt','sup','sub'):
                note='<span class="de-source-annotation">Source attributes: '+escape(js(attributes))+'</span>'
        return '<'+html_tag+' data-dn="'+tag+':'+str(index)+'" data-da="'+escape(js(attributes),quote=True)+'">'+note+content+'</'+html_tag+'>'
    html='<div class="de-structured-source" data-de-renderer="de-xml-text-structure-v1">'+make(source,'/dokumente')+'</div>'
    text=''.join(leaves[i] for i in retained)
    return html,text,{'renderer':'de-xml-text-structure-v1','htmlSha256':sha(html),'sourceLeafSequenceSha256':sha(js(leaves)),'retainedLeafSequenceSha256':sha(js([leaves[i] for i in retained])),'sourceTreeSha256':sha(js(source)),'textSha256':sha(text),'characters':len(text),'sourceLeafCount':len(leaves),'retainedLeafCount':len(retained),'sourceNodeCount':len(nodes),'structureCounts':dict(counts)},omissions

class Projection(HTMLParser):
    """Independently read rendered node parents, attributes, leaves and omissions."""
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.nodes=[];self.leaves=[];self.omitted=[];self.capture=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);parent=next((v for _,v in reversed(self.stack) if v is not None),None)
        node=a.get('data-dn')
        if node:self.nodes.append((node,parent,json.loads(a['data-da'])))
        if 'data-omitted-node' in a:self.omitted.append(int(a['data-omitted-node']))
        if 'data-dl' in a:
            assert self.capture is None
            self.capture=[int(a['data-dl']),parent,'']
        if tag not in ('br','meta','link','img','hr','input'):self.stack.append((tag,node))
    def handle_data(self,data):
        if self.capture is not None:self.capture[2]+=data
    def handle_endtag(self,tag):
        assert self.stack and self.stack[-1][0]==tag, ('Unbalanced markup',tag,self.stack[-3:])
        if self.capture is not None and tag=='span' and self.stack[-1][1] is None:
            self.leaves.append(tuple(self.capture));self.capture=None
        self.stack.pop()

def verify_projection(source,html):
    expected_nodes=[];expected_leaves=[];expected_omitted=[];ni=0;li=0
    def project(value,parent=None,excluded=False):
        nonlocal ni,li
        if isinstance(value,str):
            if not excluded:expected_leaves.append((li,parent,value))
            li+=1;return
        index=ni;ni+=1;this=value['tag']+':'+str(index)
        omit=value['tag'] in EXCLUDE
        if omit and not excluded:expected_omitted.append(index)
        if not excluded and not omit:expected_nodes.append((this,parent,value['attr']))
        for child in value['children']:project(child,this,excluded or omit)
    project(source)
    parsed=Projection();parsed.feed(html);parsed.close()
    assert not parsed.stack and parsed.capture is None
    assert parsed.nodes==expected_nodes,'Rendered node order/parent/source attributes differ'
    assert parsed.leaves==expected_leaves,'Retained legal text/leaf order/parent differ'
    assert parsed.omitted==expected_omitted,'Omission partition differs'
    return {'retainedLeaves':len(expected_leaves),'retainedNodes':len(expected_nodes),'outermostOmissions':len(expected_omitted),'sourceLeaves':li,'sourceNodes':ni}


def xml_tree(element):
    """Preserve every XML text/tail and node attribute; never resolve external entities."""
    children=[]
    if element.text is not None:children.append(element.text)
    for node in element:
        children.append(xml_tree(node))
        if node.tail is not None:children.append(node.tail)
    return {'tag':element.tag,'attr':dict(element.attrib),'children':children}
