"""Simulated business documents for one disposable desktop at a time."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
import random
import sys
from zipfile import ZipFile
import xml.etree.ElementTree as xml

sys.path.insert(0,str(Path(__file__).resolve().parent))
import fixtures, grade, generate, catalog

def inventory(path, items):
    """Write an ODS workbook with numeric inputs, per-row costs and a sum."""
    with ZipFile(path) as z:
        parts={name:z.read(name) for name in z.namelist()}
    table=[]
    for i,row in enumerate(grade.expected_sheet(items),1):
        table.append('<table:table-row>')
        for j,val in enumerate(row):
            if not val:
                table.append('<table:table-cell/>')
                continue
            attrs=' office:value-type="string"'
            if val.isdecimal():
                attrs=f' office:value-type="float" office:value="{val}"'
                if j==3:
                    f=f'[.B{i}]*[.C{i}]' if i<=len(items)+1 else f'SUM([.D2:.D{len(items)+1}])'
                    attrs+=' table:formula="of:='+f+'"'
            table.append('<table:table-cell'+attrs+'><text:p>'+val+'</text:p></table:table-cell>')
        table.append('</table:table-row>')
    raw=parts['content.xml'].decode().replace('xmlns:office=', 'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2" xmlns:office=')
    parts['content.xml']=raw.replace('<table:table-column/><table:table-row><table:table-cell/></table:table-row>',
        '<table:table-column table:number-columns-repeated="4"/>'+''.join(table)).encode()
    with ZipFile(path,'w') as z:
        for name,blob in parts.items():z.writestr(name,blob)
    grade.cells(grade.sheet(path),items)

def ledger(root,kind,seed):
    path,_,_,items,*_=generate.inputs('office',seed+200 if kind=='audit' else seed,root)
    pdf=path.with_suffix('.pdf')
    if kind=='audit':
        a,b=random.Random(f'audit-{seed}').sample(range(len(items)),2)
        original=items.copy()
        kit,q,r=items[a];original[a]=(kit,q+2,r)
        kit,q,r=items[b];original[b]=(kit,q,r+5)
        inventory(path,original)
        brief=f'In LibreOffice Calc open {path}. Correct two shipment entries. Change only the qty for {items[a][0]} to {items[a][1]} and the rate for {items[b][0]} to {items[b][2]}. Preserve all other cells and formulas. Verify the costs recalculate and save the original ODS file.'
    else:
        data='\n'.join(' '.join(map(str,row)) for row in items)
        brief=f'Open the blank workbook {path} in LibreOffice Calc. Make a table in A1:D10 with the four lowercase headers item, qty, rate, cost. Enter the rows below in order. Put the formula =B2*C2 in D2 and fill it down through D9. In A10 enter total, leave B10 and C10 blank, and put =SUM(D2:D9) in D10. Save the workbook in place.\n\n'+data
    brief+=f'\nAlso export the updated table as a single readable page to {pdf}. Leave the default file names unchanged. No extra title, labels or data.'
    return path,items,brief

def check(root,kind,seed,service):
    url,records=service
    if kind=='orders':
        lane=random.Random(f'orders-{seed}').randint(1,36)
        start=seed%11
        orders=[catalog.order(lane,start+i) for i in range(2)]
        path=root/'dispatch.txt'
        path.touch(exist_ok=False)
        lines='\n'.join(f'{i}. {q["sku"]}, quantity {q["units"]}, memo “{q["memo"]}”' for i,q in enumerate(orders,1))
        brief=f'Open the simulated warehouse at {url}/ in Chrome. Place these two authorized orders exactly once each in the given order. Omit the quote marks.\n\n{lines}\n\nAfter each order the site displays a confirmation string containing the SKU, multiplication sign, quantity and memo. In Mousepad, save the two exact confirmations to {path}, one per line in order. No additional text.'
    else:
        path,items,brief=ledger(root,kind,seed)
    print(json.dumps(brief),flush=True)
    assert sys.stdin.readline().strip()=='GRADE'
    result=dict(grade='pass',submits=len(records),workbook=None,rendered=None,receipt=None)
    if kind=='orders':
        result['receipt']=False
        try:
            grade.note(path,'\n'.join(catalog.receipt(o) for o in orders))
            result['receipt']=True
        except (grade.Wrong,ValueError,OSError):result['grade']='file'
        if records!=orders:result['grade']='orders'
    else:
        for name,judge in [('workbook',lambda:grade.cells(grade.sheet(path),items)),('rendered',lambda:grade.pdf(path.with_suffix('.pdf'),items))]:
            result[name]=False
            try:judge();result[name]=True
            except (grade.Wrong,ValueError,OSError,xml.ParseError):
                if result['grade']=='pass':result['grade']=name
    print(json.dumps(result),flush=True)

if __name__=='__main__':
    kind,raw,revision=sys.argv[1:]
    assert kind in ('ledger','audit','orders') and 72500<=int(raw)<99000
    assert revision in ('preflight','o1','o2','o3')
    home=Path.home()
    assert os.getuid() and home in [Path('/home/labbox'),Path('/home/labt3')]
    root=home/('Shipment-'+revision+'-'+kind+'-'+raw)
    root.mkdir(mode=0o700)
    with catalog.shop() if kind=='orders' else nullcontext(('',[])) as service:
        check(root,kind,int(raw),service)
