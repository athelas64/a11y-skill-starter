"""Accessibility-relevant PDF facts: tagging, language, title, structure, untagged content, form fields."""
import sys, re
import pikepdf

sys.stdout.reconfigure(encoding='utf-8')

def walk(node, depth, out, limit=60):
    if len(out) >= limit: return
    try:
        s = node.get('/S')
    except Exception:
        return
    if s is not None:
        alt = node.get('/Alt'); lang = node.get('/Lang')
        out.append('  ' * depth + str(s) + (f' Alt={alt!s}' if alt is not None else '') + (f' Lang={lang!s}' if lang is not None else ''))
    k = node.get('/K')
    if isinstance(k, pikepdf.Array):
        for c in k:
            if isinstance(c, pikepdf.Dictionary): walk(c, depth + 1, out, limit)
    elif isinstance(k, pikepdf.Dictionary):
        walk(k, depth + 1, out, limit)

for path in sys.argv[1:]:
    pdf = pikepdf.open(path)
    root = pdf.Root
    print(f'\n=== {path}')
    print('pages:', len(pdf.pages), '| PDF', pdf.pdf_version)
    print('MarkInfo/Marked:', root.get('/MarkInfo', {}).get('/Marked') if '/MarkInfo' in root else None)
    print('Lang:', root.get('/Lang'))
    print('StructTreeRoot:', '/StructTreeRoot' in root)
    vp = root.get('/ViewerPreferences')
    print('DisplayDocTitle:', vp.get('/DisplayDocTitle') if vp else None)
    info = pdf.docinfo
    print('Info/Title:', info.get('/Title'))
    try:
        meta = pdf.open_metadata(); print('XMP dc:title:', meta.get('dc:title'), '| pdfuaid:part:', meta.get('pdfuaid:part'))
    except Exception as e:
        print('XMP:', e)
    if '/StructTreeRoot' in root:
        out = []; walk(root.StructTreeRoot, 0, out); print('Structure (first nodes):'); print('\n'.join(out[:40]))
    for i, page in enumerate(pdf.pages):
        tabs = page.obj.get('/Tabs')
        content = b''
        try:
            content = page.obj.Contents.read_bytes() if not isinstance(page.obj.Contents, pikepdf.Array) else b''.join(c.read_bytes() for c in page.obj.Contents)
        except Exception:
            pass
        bdc = len(re.findall(rb'/(?:P|H1|H2|Span|Artifact|L|LI|LBody|Lbl|Figure|Form|Annot)\s*(?:<<|/)', content))
        mcid = len(re.findall(rb'/MCID', content))
        bt = len(re.findall(rb'\bBT\b', content)); do = len(re.findall(rb'\bDo\b', content))
        annots = page.obj.get('/Annots') or []
        print(f'page {i+1}: Tabs={tabs} MCIDs={mcid} BT(text objects)={bt} Do(XObjects)={do} annots={len(annots)}')
        for a in annots:
            st = a.get('/Subtype'); ft = a.get('/FT'); tu = a.get('/TU'); t = a.get('/T'); sp = a.get('/StructParent')
            print(f'   annot {st} FT={ft} T={t} TU={tu} StructParent={sp} Contents={a.get("/Contents")}')
    af = root.get('/AcroForm')
    if af: print('AcroForm fields:', len(af.get('/Fields', [])))
