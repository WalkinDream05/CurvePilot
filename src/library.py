"""Steam libraries, local map cache and version detection."""
from pathlib import Path
import os,winreg,re,hashlib,json,shutil,tempfile,contextlib,io,uuid
import roads,junctions
BIN=Path('bin/win_x64')
GAME='Euro Truck Simulator 2'
def reg(key,field):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as k:return winreg.QueryValueEx(k,field)[0]
    except OSError:return ''
def steam():
    return Path(reg(r'Software\Valve\Steam','SteamPath') or os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)')+r'\Steam')
def documents():
    import ctypes as ct
    buf=ct.create_unicode_buffer(32768)
    if not ct.windll.shell32.SHGetFolderPathW(None,5,None,0,buf):return Path(buf.value)
    return Path.home()/'Documents'
def field(text,key):
    return [s.replace('\\\\','\\') for s in re.findall(r'"'+key+r'"\s*"([^"]+)"',text,re.I)]
def filetext(file):
    try:return file.read_text(encoding='utf-8-sig',errors='replace')
    except OSError:return ''
def valid(root):
    return bool(root) and all((Path(root)/n).is_file() for n in (BIN/'eurotrucks2.exe','base_map.scs','base.scs','def.scs'))
def discover(main=None):
    main=main or steam()
    for lib in dict.fromkeys([main]+[Path(x) for x in field(filetext(main/'steamapps/libraryfolders.vdf'),'path')]):
        path=lib/'steamapps'
        dirs=field(filetext(path/'appmanifest_227300.acf'),'installdir')
        for d in dirs+[GAME]:
            if Path(d).name!=d:continue
            root=path/'common'/d
            if valid(root):return root
def fingerprint(root):
    if not valid(root):raise ValueError('请选择包含 base_map.scs 和 bin 的欧卡 2 安装目录')
    files={}
    for name in [BIN/'eurotrucks2.exe']+[Path(p+'.scs') for p in ['def','base','base_share']+roads.PACKS]:
        p=root/name
        if p.is_file():
            st=p.stat()
            files[str(name)]=[st.st_size,st.st_mtime_ns]
    ident=json.dumps([3,str(root.resolve()),files],sort_keys=True)
    return hashlib.sha256(ident.encode()).hexdigest()[:24]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cache(root,data):
    key=fingerprint(root)
    parent=data/'maps'
    try:
        info=json.loads((parent/(key+'.json')).read_text(encoding='utf8'))
        if not re.fullmatch(key+r'-[0-9a-f]{8}',info['dir']):return None
        dst=parent/info['dir']
        if all(sha(dst/n)==info[n] for n in ('roads.bin','junctions.bin')):
            return dst,int(info['roads']),int(info['junctions'])
    except (OSError,ValueError,TypeError,KeyError):pass
def atomic(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(data)
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)
def save(path,obj):atomic(path,json.dumps(obj,ensure_ascii=False,indent=2).encode('utf8'))
def build(root,data,progress):
    key=fingerprint(root)
    parent=data/'maps'
    parent.mkdir(parents=True,exist_ok=True)
    dest=parent/(key+'-'+uuid.uuid4().hex[:8])
    packs=[n for n in roads.PACKS if (root/(n+'.scs')).exists()]
    def report(stage,offset):
        def update(name,count):
            i=packs.index(name)+1
            progress(offset+int(41*i/len(packs)),f'{stage}  {i}/{len(packs)}  ·  {name}  ·  {count:,}')
        return update
    with tempfile.TemporaryDirectory(dir=parent) as t:
        tmp=Path(t)
        progress(1,'读取本地道路数据')
        nr=roads.build(root,tmp,report('道路',1))
        progress(44,'解析路口模型与车道')
        assets=junctions.models(root)
        nj=junctions.bake(*junctions.placements(assets,root,report('路口',50)),assets,tmp)
        progress(96,'校验路网完整性')
        if key!=fingerprint(root):raise RuntimeError('检测到游戏文件变化，请在更新结束后重试')
        info={'dir':dest.name,'roads':nr,'junctions':nj,'packs':packs}
        for n in ('roads.bin','junctions.bin'):info[n]=sha(tmp/n)
        tmp.rename(dest)
        # Only publish after both files pass validation. Keep the last good cache on failures.
        save(parent/(key+'.json'),info)
    progress(100,'地图就绪')
    return dest,nr,nj

