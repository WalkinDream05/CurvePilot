"""Conservative deployment. Reuse matching files. No replacement of foreign files."""
from pathlib import Path
import coaches
import subprocess, os, json, tempfile, hashlib
from library import BIN,sha,save,valid,documents,GAME
ASSETS=Path(__file__).resolve().parent/'assets'
RUNTIME='3077d9683d2a567dc86c2d936d817b6e9cb7bdd31f060eb8223f6abd6addc75b'
MODEL=coaches.NAME
HASHES={
 MODEL:'21ff7f291dc21bae7ad9855213158def86951dc540a2ad6f96041375c11aa3c5',
 'CurvePilotGlass.addon64':'813e1594c90797f282631af98bd33c87bf0e9b7ce4ecfb42e5244abd36c541e8',
 'TsukiCurvePilot.dll':'3e8c7d7049471e72efc5aac26b69ba76cba615d7ccac865964a5b755994ff69f',
 'TsukiCurveSignals.dll':'1d300da550fdf0ec10931a91ded1a2a0a0bf99c540373253a85b42d769ceab0e'}
def stopped():
    tasks=subprocess.check_output([os.path.join(os.environ['SystemRoot'],'System32','tasklist.exe'),'/FO','CSV','/NH'],
        creationflags=subprocess.CREATE_NO_WINDOW,timeout=10).lower()
    if any(b'"'+p+b'.exe"' in tasks for p in (b'eurotrucks2',b'glasspublisher')):
        raise RuntimeError('请先退出欧卡 2 和旧版 HUD 再操作')
class Install:
    def __init__(self,root,data,docs=None):
        self.root=root
        self.bin=root/BIN
        mods=(docs or documents())/GAME/'mod'
        self.paths={n:mods/MODEL if n==MODEL else
            self.bin/('plugins' if n.endswith('.dll') else '')/n for n in HASHES}
        self.data=data/hashlib.sha256(str(root.resolve()).lower().encode()).hexdigest()[:16]
        self.receipt=self.data/'installed.json'
    def inspect(self):
        runtime=self.bin/'dxgi.dll'
        state={'ReShade 6.9  ·  完整插件版':('未安装' if not runtime.exists() else
            '匹配' if sha(runtime)==RUNTIME else '未验证'),
            'Coaches  ·  客车 DLC':'匹配' if (self.root/'dlc_bus.scs').is_file() else '未找到'}
        for name,label in zip(self.paths,['三车型玻璃模组','玻璃渲染插件','车辆遥测','转向灯遥测']):
            p=self.paths[name]
            state[label]='缺少' if not p.exists() else '匹配' if sha(p)==HASHES[name] else '文件冲突'
        if (self.bin/'d3d11.dll').exists():state['其他 D3D11 加载器']='请检查'
        return state
    def owned(self):
        if not self.receipt.exists():return []
        old=json.loads(self.receipt.read_text(encoding='utf8'))
        return [n for n,p in self.paths.items() if old.get(n)==str(p)]
    def record(self,names):
        save(self.receipt,{n:str(self.paths[n]) for n in names})
    def payload(self):
        data={n:coaches.build(self.root) if n==MODEL else (ASSETS/n).read_bytes() for n in HASHES}
        for name,digest in HASHES.items():
            if coaches.sha(data[name])!=digest:raise ValueError('生成结果或安装包校验失败')
        return data
    def apply(self,remove=False):
        stopped()
        if not valid(self.root):raise ValueError('无效的游戏目录')
        old=self.owned()
        if remove:
            # Move only unmodified files created by this installer to a fresh local backup.
            keep=old.copy()
            for n in old:
                path=self.paths[n]
                if not path.exists():keep.remove(n); continue
                if path.is_symlink() or sha(path)!=HASHES[n]:continue
                folder=Path(tempfile.mkdtemp(prefix='restore-',dir=self.data))
                dest=folder/path.name
                dest.write_bytes(path.read_bytes())
                if sha(dest)!=HASHES[n]:raise IOError('备份校验失败')
                path.unlink()
                keep.remove(n)
                self.record(keep)
            self.record(keep)
            return f'已移除 {len(old)-len(keep)} 项，保留 {len(keep)} 项已修改文件'
        state=self.inspect()
        if any(v not in ('缺少','匹配') for v in state.values()):
            raise ValueError('请先处理未验证的组件或冲突。不会覆盖原文件。')
        payload=self.payload()
        added=[]
        self.record(old)
        try:
            for n,p in self.paths.items():
                if p.exists():
                    if sha(p)!=HASHES[n]:raise FileExistsError(p)
                    continue
                p.parent.mkdir(parents=True,exist_ok=True)
                with p.open('xb') as f:
                    added.append(n)
                    f.write(payload[n])
                if sha(p)!=HASHES[n]:raise IOError(p)
            self.record(set(old+added))
        except Exception:
            for n in reversed(added):
                path=self.paths[n]
                if path.exists() and payload[n].startswith(path.read_bytes()):path.unlink()
            raise
        return f'新增 {len(added)} 项。请停用 MAN Glass，启用 CurvePilot - Coaches 0.7。'
