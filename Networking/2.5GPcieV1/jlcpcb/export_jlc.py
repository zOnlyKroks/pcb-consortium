"""Rebuild the JLCPCB files (gerbers, drill, BOM, CPL). Stops if DRC reports any error or open connection.
Run: "C:/Program Files/KiCad/10.0/bin/python.exe" jlcpcb/export_jlc.py   (--draft = export even with DRC findings)"""
import csv,json,os,shutil,subprocess,sys,tempfile,zipfile,re
import pcbnew
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); N='2.5GPcieV1'
PCB=os.path.join(ROOT,N+'.kicad_pcb'); CLI=os.path.join(os.path.dirname(sys.executable),'kicad-cli.exe')
run=lambda *a:subprocess.run([CLI,*a],check=True,stdout=subprocess.DEVNULL)
tmp=tempfile.mkdtemp(); rep=os.path.join(tmp,'drc.json')
run('pcb','drc','--format','json','--severity-error','-o',rep,PCB); d=json.load(open(rep,encoding='utf8'))
print('DRC errors:',len(d['violations']),' open connections:',len(d['unconnected_items']))
if d['violations'] or d['unconnected_items']:
    if '--draft' not in sys.argv: sys.exit('NOT exported: fix these first.')
    print('DRAFT export, do not order.')
L={'F.Cu':'CuTop','In1.Cu':'CuIn1','In2.Cu':'CuIn2','B.Cu':'CuBottom','F.Mask':'MaskTop','B.Mask':'MaskBottom','F.Paste':'PasteTop','B.Paste':'PasteBottom','F.SilkS':'SilkTop','B.SilkS':'SilkBottom','Edge.Cuts':'EdgeCuts'}
G=os.path.join(HERE,'gerber'); O=os.path.join(HERE,'production_files'); os.makedirs(G,exist_ok=True); os.makedirs(O,exist_ok=True); files=[]
files=[f'{N}-{n}.gbr' for n in L.values()]
run('pcb','export','gerbers','--no-protel-ext','--subtract-soldermask','-l',','.join(L),'-o',tmp,PCB)
for l,n in L.items():
    c=[x for x in os.listdir(tmp) if x.endswith('.gbr') and re.search('-'+{'F.SilkS':'F_Silkscreen','B.SilkS':'B_Silkscreen'}.get(l,l.replace('.','_'))+r'\.gbr$',x)]; assert len(c)==1,(l,c)
    shutil.copy(os.path.join(tmp,c[0]),os.path.join(G,f'{N}-{n}.gbr'))
run('pcb','export','drill','--excellon-units','mm','--excellon-separate-th','-o',tmp+os.sep,PCB)
for t in('PTH','NPTH'): shutil.copy(os.path.join(tmp,f'{N}-{t}.drl'),os.path.join(G,f'{N}-{t}.drl')); files.append(f'{N}-{t}.drl')
with zipfile.ZipFile(os.path.join(O,f'GERBER-{N}.zip'),'w',zipfile.ZIP_DEFLATED) as z:
    for f in files: z.write(os.path.join(G,f),f)
b=pcbnew.LoadBoard(PCB); ox,oy=b.GetDesignSettings().GetAuxOrigin(); mm=pcbnew.ToMM; bom={}; cpl=[]
key=lambda r:(re.match(r'\D+',r)[0],int(re.search(r'\d+',r)[0]))
for f in b.GetFootprints():
    c=next((x.GetText() for x in f.GetFields() if x.GetName().startswith('LCSC') and x.GetText()),'')
    if not c or f.IsDNP(): 
        if f.GetReference()!='J1': print('no LCSC number / DNP:',f.GetReference())
        continue
    q=[p.GetBoundingBox() for p in f.Pads()]; x=(min(p.GetLeft() for p in q)+max(p.GetRight() for p in q))/2; y=(min(p.GetTop() for p in q)+max(p.GetBottom() for p in q))/2
    fpn=f.GetFPIDAsString().split(':')[-1]; bom.setdefault(c,[f.GetValue(),[],fpn])[1].append(f.GetReference())
    cpl.append((f.GetReference(),f.GetValue(),fpn,round(mm(int(x))-mm(ox),4),round(mm(oy)-mm(int(y)),4),f.GetOrientationDegrees(),'bottom' if f.IsFlipped() else 'top'))
with open(os.path.join(O,f'BOM-{N}.csv'),'w',newline='',encoding='utf-8') as h:
    w=csv.writer(h); w.writerow(['Comment','Designator','Footprint','LCSC','Quantity'])
    for c,(v,r,p) in sorted(bom.items(),key=lambda i:key(min(i[1][1],key=key))): w.writerow([v,','.join(sorted(r,key=key)),p,c,len(r)])
with open(os.path.join(O,f'CPL-{N}.csv'),'w',newline='',encoding='utf-8') as h:
    w=csv.writer(h); w.writerow(['Designator','Val','Package','Mid X','Mid Y','Rotation','Layer']); w.writerows(sorted(cpl,key=lambda r:key(r[0])))
print('exported',len(cpl),'parts,',len(bom),'BOM lines, bottom side:',sum(r[-1]=='bottom' for r in cpl))
