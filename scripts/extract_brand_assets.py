"""Extract verified Canva artwork objects; never rasterize or crop a board preview.
Requires PyMuPDF for this offline build step only. Runtime assets have no dependencies.
"""
import base64
import copy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import pymupdf as fitz

SVG='http://www.w3.org/2000/svg'
XLINK='http://www.w3.org/1999/xlink'
# Pinned only after inspecting the supplied source and its original artwork objects.
APPROVED_SOURCE_SHA256='c96562284eb47dc515569eb74af03b0ac43d5e816b72ada24a9d226c5a6b0741'
ET.register_namespace('',SVG)
ET.register_namespace('xlink',XLINK)

def tag(name): return '{'+SVG+'}'+name

def extract(source, destination):
    if hashlib.sha256(source.read_bytes()).hexdigest()!=APPROVED_SOURCE_SHA256:
        raise ValueError('Source changed; inspect and approve its artwork before updating the pinned hash')
    document=fitz.open(source)
    if 'DAHdqwy3ht0' not in document.metadata.get('keywords','') or document.metadata.get('creator')!='Canva':
        raise ValueError('Expected the inspected approved Canva source export')
    destination.mkdir(parents=True,exist_ok=True)
    marks={}
    provenance={}
    for theme,page_number,xref in [('light',1,41),('dark',2,52)]:
        page=document[page_number]
        info=next(item for item in page.get_image_info(xrefs=True) if item['xref']==xref)
        image=next(item for item in page.get_images(full=True) if item[0]==xref)
        if not image[1]: raise ValueError('Expected the original transparent monogram mask')
        pix=fitz.Pixmap(fitz.Pixmap(document,xref),fitz.Pixmap(document,image[1]))
        png=pix.tobytes('png')
        marks[theme]=(png,pix.width,pix.height)
        original=ET.fromstring(page.get_svg_image(text_as_path=True))
        wordmark=next(g for g in original.iter() if len(g) and ''.join(c.get('data-text','') for c in g)=='Veltra')
        wordmark=copy.deepcopy(wordmark);wordmark.attrib.pop('clip-path',None)
        definitions={e.get('id'):e for e in original.iter() if e.get('id')}
        span=next(span for block in page.get_text('dict')['blocks'] for line in block.get('lines',[]) for span in line['spans'] if span['text']=='Veltra')
        box=fitz.Rect(info['bbox'])|fitz.Rect(span['bbox'])
        root=ET.Element(tag('svg'),{'viewBox':f'{box.x0} {box.y0} {box.width} {box.height}','width':str(box.width),'height':str(box.height),'role':'img','aria-label':'Veltra'})
        ET.SubElement(root,tag('title')).text='Veltra'
        defs=ET.SubElement(root,tag('defs'))
        for glyph in wordmark:
            ref=glyph.get('{'+XLINK+'}href')[1:]
            defs.append(copy.deepcopy(definitions[ref]))
        rect=info['bbox']
        ET.SubElement(root,tag('image'),{'x':str(rect[0]),'y':str(rect[1]),'width':str(rect[2]-rect[0]),'height':str(rect[3]-rect[1]),'preserveAspectRatio':'xMidYMid meet','{'+XLINK+'}href':'data:image/png;base64,'+base64.b64encode(png).decode()})
        root.append(wordmark)
        target=destination/f'logo-{theme}.svg';target.write_bytes(ET.tostring(root,encoding='utf-8',xml_declaration=True))
        provenance[theme]={'page':page_number+1,'image_object':xref,'mask_object':image[1],'original_pixels':[pix.width,pix.height],'font':span['font'],'monogram_sha256':hashlib.sha256(png).hexdigest()}
    icon=ET.Element(tag('svg'),{'viewBox':'0 0 260 260','width':'260','height':'260','role':'img','aria-label':'Veltra App Icon'})
    ET.SubElement(icon,tag('title')).text='Veltra'
    ET.SubElement(icon,tag('style')).text='.dark{display:none}@media(prefers-color-scheme:dark){.light{display:none}.dark{display:inline}}'
    for theme,(png,width,height) in marks.items():
        ET.SubElement(icon,tag('image'),{'class':theme,'x':'10','y':'10','width':'240','height':'240','preserveAspectRatio':'xMidYMid meet','{'+XLINK+'}href':'data:image/png;base64,'+base64.b64encode(png).decode()})
    (destination/'app-icon.svg').write_bytes(ET.tostring(icon,encoding='utf-8',xml_declaration=True))
    manifest={'source_file':source.name,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'canva_design':'DAHdqwy3ht0','title':document.metadata['title'],'method':'Original transparent image objects and original native glyph paths. No preview crop, tracing, replacement font, or image upscaling.','variants':provenance,'assets':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(destination.glob('*.svg'))}}
    (destination/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--output',type=Path,default=Path('backend/ui/brand'))
    args=parser.parse_args();extract(args.source,args.output)
